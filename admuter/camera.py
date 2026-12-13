import time
from collections.abc import Iterator
from pathlib import Path

import cv2
import numpy as np

from .config import CameraConfig


class PiCamera:
    def __init__(self, cfg: CameraConfig):
        from picamera2 import Picamera2

        self.cfg = cfg
        self.picam2 = Picamera2()
        self.recording_started: float | None = None
        self.output = None
        self.recording_error: str | None = None

    def start(self, upside_down: bool) -> None:
        from libcamera import Transform

        config = self.picam2.create_video_configuration(
            main={"size": (self.cfg.width, self.cfg.height), "format": "RGB888"},
            controls={"FrameRate": float(self.cfg.record_fps)},
            transform=Transform(hflip=upside_down, vflip=upside_down),
        )
        self.picam2.configure(config)
        self.picam2.start()
        try:
            self.picam2.set_controls({"AfMode": 2})
        except Exception:
            pass

    def turn_around(self, upside_down: bool) -> None:
        self.picam2.stop()
        self.start(upside_down)

    def capture(self) -> np.ndarray:
        # Picamera2's RGB888 arrives in BGR byte order, which is what OpenCV expects.
        return self.picam2.capture_array("main")

    def start_recording(self, path: Path) -> None:
        from picamera2.encoders import H264Encoder
        from picamera2.outputs import PyavOutput

        path.parent.mkdir(parents=True, exist_ok=True)
        self.recording_error = None
        self.output = PyavOutput(str(path), format="matroska")
        self.output.error_callback = lambda e: setattr(self, "recording_error", f"The video writer stopped ({e})")
        self.picam2.start_encoder(H264Encoder(bitrate=self.cfg.record_bitrate), self.output)
        self.recording_started = time.monotonic()

    def recording_problem(self) -> str | None:
        if self.recording_error:
            return self.recording_error
        return None

    def stop_recording(self) -> None:
        if self.recording_started is not None:
            self.picam2.stop_encoder()
            self.recording_started = None
            self.output = None

    def stop(self) -> None:
        self.stop_recording()
        self.picam2.stop()
        self.picam2.close()


def video_frames(path: Path, sample_fps: float, start: float = 0.0, end: float | None = None) -> Iterator[tuple[float, np.ndarray]]:
    capture = cv2.VideoCapture(str(path))
    if not capture.isOpened():
        raise FileNotFoundError(f"Could not open video {path}")
    fps = capture.get(cv2.CAP_PROP_FPS) or 30.0
    if start > 0:
        capture.set(cv2.CAP_PROP_POS_MSEC, start * 1000)
    index = 0
    next_t = start
    try:
        while capture.grab():
            # Recordings use wall-clock timestamps, so the container's time beats frame counting.
            msec = capture.get(cv2.CAP_PROP_POS_MSEC)
            t = msec / 1000 if msec > 0 else start + index / fps
            index += 1
            if end is not None and t > end:
                break
            if t + 1e-6 < next_t:
                continue
            ok, frame = capture.retrieve()
            if ok:
                yield t, frame
            next_t = max(next_t + 1.0 / sample_fps, t)
    finally:
        capture.release()


def video_duration(path: Path) -> float:
    capture = cv2.VideoCapture(str(path))
    fps = capture.get(cv2.CAP_PROP_FPS) or 30.0
    frames = capture.get(cv2.CAP_PROP_FRAME_COUNT)
    capture.release()
    return frames / fps if frames > 0 else 0.0
