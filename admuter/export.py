import re
import shutil
from fractions import Fraction
from pathlib import Path

import cv2
import numpy as np

from .evaluate import tv_frames
from .screen import FLAT_H, FLAT_W, draw_corners, warp

PART_NAME = "{stem}-tv-{start:05d}.mkv"
PART_FILL = 0.85
PART_PATTERN = re.compile(r"^(?P<stem>.+)-tv-(?P<start>\d{5})$")


class PartWriter:
    def __init__(self, folder: Path, stem: str, fps: float, bitrate: int, part_bytes: int):
        self.folder, self.stem, self.fps, self.bitrate = folder, stem, fps, bitrate
        self.part_bytes = part_bytes
        self.container = None
        self.part_start = 0
        self.paths: list[Path] = []

    def _open(self, start: int) -> None:
        import av

        self.close()
        self.part_start = start
        path = self.folder / PART_NAME.format(stem=self.stem, start=start)
        self.container = av.open(str(path), "w", format="matroska")
        codec = "libx264" if "libx264" in av.codecs_available else "mpeg4"
        self.stream = self.container.add_stream(codec, rate=Fraction(self.fps).limit_denominator(1000))
        context = self.stream.codec_context
        context.width, context.height, context.pix_fmt = FLAT_W, FLAT_H, "yuv420p"
        context.bit_rate = self.bitrate
        context.time_base = Fraction(1, 1000)
        if codec == "libx264":
            context.options = {"preset": "veryfast", "rc-lookahead": "6"}
        self.paths.append(path)
        self.bytes = 0

    def write(self, t: float, flat: np.ndarray) -> None:
        import av

        if self.container is None or (int(t) > self.part_start and self.bytes > PART_FILL * self.part_bytes):
            self._open(int(t))
        frame = av.VideoFrame.from_ndarray(flat, format="bgr24")
        frame.pts = int(round((t - self.part_start) * 1000))
        frame.time_base = Fraction(1, 1000)
        for packet in self.stream.encode(frame):
            self.bytes += packet.size
            self.container.mux(packet)

    def close(self) -> None:
        if self.container is not None:
            for packet in self.stream.encode():
                self.container.mux(packet)
            self.container.close()
            self.container = None


def export_tv(video: Path, out_dir: Path, fps: float, refind_minutes: float, corners=None,
              part_mb: float = 9.0, bitrate: int = 250_000, progress=None) -> list[Path]:
    folder = out_dir / f"{video.stem}-tv"
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir(parents=True)
    writer = PartWriter(folder, video.stem, fps, bitrate, int(part_mb * 1e6))
    camera_saved = False
    black = np.zeros((FLAT_H, FLAT_W, 3), np.uint8)
    reported = -1
    for t, found, frame in tv_frames(video, fps, refind_minutes, corners):
        if found is not None and not camera_saved:
            small = cv2.resize(draw_corners(frame, found), None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
            cv2.imwrite(str(folder / f"{video.stem}-camera.jpg"), small, [cv2.IMWRITE_JPEG_QUALITY, 80])
            camera_saved = True
        writer.write(t, warp(frame, found) if found is not None else black)
        if progress and int(t // 60) > reported:
            reported = int(t // 60)
            progress(t)
    writer.close()
    labels = video.with_suffix(".labels.csv")
    if labels.exists():
        shutil.copy(labels, folder / labels.name)
    return writer.paths


def part_info(video: Path) -> tuple[str, int] | None:
    match = PART_PATTERN.match(video.stem)
    return (match["stem"], int(match["start"])) if match else None


def full_frame_corners(video: Path) -> np.ndarray:
    capture = cv2.VideoCapture(str(video))
    w, h = capture.get(cv2.CAP_PROP_FRAME_WIDTH), capture.get(cv2.CAP_PROP_FRAME_HEIGHT)
    capture.release()
    return np.array([[0, 0], [w - 1, 0], [w - 1, h - 1], [0, h - 1]], np.float32)
