import bisect
import csv
import hashlib
import inspect
import json
import logging
import shutil
import threading
from importlib import resources
from pathlib import Path

import av
import cv2
import numpy as np
from flask import Flask, Response, jsonify, request, send_file

from . import follow, screen
from .camera import video_frames
from .evaluate import TRAINING_FPS, TRAINING_REFIND_MINUTES, tv_frames
from .labels import (NETWORKS, CornerFix, is_verified, load_ad_breaks, load_corner_fixes, load_halftime, load_minor_game,
                     load_network, load_skipped, save_corner_fixes, save_labels)

PREVIEW_DIR = ".label-previews"
REPO = Path(__file__).resolve().parent.parent


def make_preview(video: Path, preview: Path) -> None:
    """Copies the H.264 video into an MP4 that browsers can play and seek, with time starting at 0 like OpenCV reads it."""
    preview.parent.mkdir(exist_ok=True)
    partial = preview.with_suffix(".partial.mp4")
    with av.open(str(video)) as source, av.open(str(partial), "w", container_options={"movflags": "faststart"}) as out:
        stream_in = source.streams.video[0]
        stream_out = out.add_stream_from_template(stream_in)
        first = None
        for packet in source.demux(stream_in):
            if packet.dts is None:
                continue
            first = packet.pts if first is None else first
            packet.pts -= first
            packet.dts -= first
            packet.stream = stream_out
            out.mux(packet)
    partial.replace(preview)


def preview_duration(preview: Path) -> float:
    with av.open(str(preview)) as container:
        stream = container.streams.video[0]
        return float(stream.duration * stream.time_base)


def forget_recording(repo: Path, name: str) -> None:
    """Takes a recording out of the repo's label backups and regression tests, and lists it for removal from S3."""
    for path in [*(repo / "data" / "labels").glob(f"{name}.labels*.csv"), *(repo / "data" / "labels").glob(f"{name}.corners.json")]:
        path.unlink()
    real = repo / "tests" / "real"
    (real / f"{name}.npy").unlink(missing_ok=True)

    baseline_path = real / "baseline.json"
    baseline = json.loads(baseline_path.read_text())
    kept = {key: value for key, value in baseline.items() if not key.startswith(f"{name} ")}
    baseline_path.write_text(json.dumps(kept, indent=1) + "\n")

    for by_name in (real / "learn-at.toml", real / "games.toml"):
        by_name.write_text("".join(line for line in by_name.read_text().splitlines(keepends=True) if not line.startswith(f"{name} =")))

    moments = real / "moments.toml"
    header, *blocks = moments.read_text().split("\n[[moment]]\n")
    kept_blocks = [block for block in blocks if f'recording = "{name}"' not in block]
    moments.write_text("\n[[moment]]\n".join([header, *kept_blocks]))

    with (repo / "data" / "deleted-recordings.txt").open("a") as handle:
        handle.write(f"{name}\n")


def read_track(path: Path) -> list[tuple[float, list[list[float]] | None]]:
    with path.open(newline="") as handle:
        return [(float(row[0]), [[float(row[i]), float(row[i + 1])] for i in range(1, 9, 2)] if row[1] else None)
                for row in csv.reader(handle)]


def write_track(path: Path, track: list[tuple[float, np.ndarray | None]]) -> None:
    rows = [[f"{t:.2f}", *([f"{v:.1f}" for v in corners.flatten()] if corners is not None else [""] * 8)] for t, corners in track]
    with path.open("w", newline="") as handle:
        csv.writer(handle).writerows(rows)


class Labeler:
    def __init__(self, folder: Path, repo: Path = REPO):
        self.folder = folder
        self.repo = repo
        self.tracking: dict[Path, float] = {}
        self.lock = threading.Lock()

    def videos(self) -> list[dict]:
        items = []
        for video in sorted(self.folder.glob("*.mkv")):
            labels = video.with_suffix(".labels.csv")
            breaks = sum(1 for line in labels.read_text().splitlines() if line.endswith(",ad_start")) if labels.exists() else 0
            verified = labels.exists() and is_verified(labels)
            items.append({"name": video.stem, "size_mb": round(video.stat().st_size / 1e6), "ad_breaks": breaks, "verified": verified,
                          "network": load_network(labels) if labels.exists() else None})
        return items

    def video(self, name: str) -> Path:
        path = self.folder / f"{name}.mkv"
        if path not in self.folder.glob("*.mkv"):
            raise ValueError(f"No recording named '{name}'")
        return path

    def preview(self, name: str) -> Path:
        video = self.video(name)
        preview = self.folder / PREVIEW_DIR / f"{name}.mp4"
        if not preview.exists() or preview.stat().st_mtime < video.stat().st_mtime:
            make_preview(video, preview)
        return preview

    def load(self, name: str) -> dict:
        duration = preview_duration(self.preview(name))
        labels = self.video(name).with_suffix(".labels.csv")
        loaders = (load_ad_breaks, load_minor_game, load_halftime, load_skipped)
        breaks, minor, halftime, skipped = ([load(labels, duration=duration) for load in loaders]
                                            if labels.exists() else ([], [], [], []))
        verified = labels.exists() and is_verified(labels)
        return {"name": name, "duration": duration, "breaks": breaks, "minor": minor, "halftime": halftime,
                "skipped": skipped, "fixes": self.corner_fixes(name), "verified": verified,
                "network": load_network(labels) if labels.exists() else None}

    def corner_fixes(self, name: str) -> list[CornerFix]:
        return load_corner_fixes(self.video(name).with_suffix(".corners.json"))

    def save_corner_fixes(self, name: str, fixes: list[CornerFix]) -> None:
        save_corner_fixes(self.video(name).with_suffix(".corners.json"), fixes)

    def _skipped(self, name: str) -> list[tuple[float, float]]:
        labels = self.video(name).with_suffix(".labels.csv")
        return load_skipped(labels) if labels.exists() else []

    def track_path(self, name: str) -> Path:
        """Where the TV was found in each sampled frame, the same way training and the regression tests find it."""
        video = self.video(name)
        digest = hashlib.sha256()
        for module in (screen, follow):
            digest.update(Path(module.__file__).read_bytes())
        for function in (video_frames, tv_frames):
            digest.update(inspect.getsource(function).encode())
        digest.update(f"{TRAINING_FPS} {TRAINING_REFIND_MINUTES} {video.stat().st_size}".encode())
        digest.update(str((self._skipped(name), self.corner_fixes(name))).encode())
        return self.folder / f"{name}.{digest.hexdigest()[:12]}.screen.csv"

    def screen_track(self, name: str) -> dict:
        path = self.track_path(name)
        if path.exists():
            return {"ready": True, "fps": TRAINING_FPS, "track": read_track(path)}
        with self.lock:
            if path not in self.tracking:
                self.tracking[path] = 0.0
                threading.Thread(target=self._find_screen, args=(name, path), daemon=True).start()
            return {"ready": False, "at": self.tracking[path]}

    def _find_screen(self, name: str, path: Path) -> None:
        track = []
        for t, corners, _ in tv_frames(self.video(name), TRAINING_FPS, TRAINING_REFIND_MINUTES,
                                       skipped=self._skipped(name), fixes=self.corner_fixes(name)):
            track.append((t, corners))
            self.tracking[path] = t
        write_track(path, track)
        with self.lock:
            del self.tracking[path]
            if path == self.track_path(name):
                for old in set(self.folder.glob(f"{name}.*.screen.csv")) - {path}:
                    old.unlink()

    def flat_view(self, name: str, t: float) -> bytes | None:
        """The TV picture at t flattened with the corners found there, as the detector sees it."""
        path = self.track_path(name)
        if not path.exists():
            return None
        track = read_track(path)
        i = bisect.bisect_right([at for at, _ in track], t) - 1
        if i < 0 or track[i][1] is None:
            return None
        frame = next(video_frames(self.video(name), 30, start=t, end=t + 2), None)
        if frame is None:
            return None
        flat = screen.warp(frame[1], np.array(track[i][1], dtype=np.float32))
        return cv2.imencode(".jpg", flat)[1].tobytes()

    def delete(self, name: str) -> None:
        self.video(name)
        for path in self.folder.glob(f"{name}.*"):
            path.unlink()
        (self.folder / PREVIEW_DIR / f"{name}.mp4").unlink(missing_ok=True)
        forget_recording(self.repo, name)

    def save(self, name: str, breaks: list[list[float]], minor: list[list[float]], halftime: list[list[float]],
             skipped: list[list[float]], verified: bool, network: str | None) -> None:
        labels = self.video(name).with_suffix(".labels.csv")
        original = labels.with_name(f"{name}.labels.orig.csv")
        if labels.exists() and not original.exists():
            shutil.copy(labels, original)
        save_labels(labels, breaks, minor, halftime, skipped, verified, network)


def create_labeler_app(labeler: Labeler) -> Flask:
    app = Flask(__name__)
    logging.getLogger("werkzeug").setLevel(logging.WARNING)
    page = resources.files("admuter").joinpath("static/labels.html").read_text(encoding="utf-8")

    @app.errorhandler(ValueError)
    def bad_request(error):
        return jsonify({"error": str(error)}), 400

    @app.get("/")
    def index():
        return Response(page, mimetype="text/html")

    @app.get("/api/videos")
    def videos():
        return jsonify(labeler.videos())

    @app.get("/api/networks")
    def networks():
        return jsonify([{"id": key, "name": name} for key, name in NETWORKS.items()])

    @app.get("/api/labels/<name>")
    def load(name):
        return jsonify(labeler.load(name))

    @app.put("/api/labels/<name>")
    def save(name):
        sent = request.get_json()
        labeler.save(name, sent["breaks"], sent["minor"], sent["halftime"], sent["skipped"], sent["verified"],
                     sent["network"])
        return jsonify(labeler.load(name))

    @app.get("/api/screen/<name>")
    def screen_track(name):
        return jsonify(labeler.screen_track(name))

    @app.put("/api/corners/<name>")
    def corners(name):
        labeler.save_corner_fixes(name, [(fix["at"], fix["corners"]) for fix in request.get_json()["fixes"]])
        return jsonify(labeler.corner_fixes(name))

    @app.get("/api/flat/<name>")
    def flat(name):
        picture = labeler.flat_view(name, float(request.args["t"]))
        if picture is None:
            return Response(status=404)
        return Response(picture, mimetype="image/jpeg")

    @app.delete("/api/recordings/<name>")
    def delete(name):
        labeler.delete(name)
        return jsonify(labeler.videos())

    @app.get("/video/<name>")
    def video(name):
        return send_file(labeler.preview(name), mimetype="video/mp4", conditional=True)

    return app
