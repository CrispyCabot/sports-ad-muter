import json
import logging
import shutil
from importlib import resources
from pathlib import Path

import av
from flask import Flask, Response, jsonify, request, send_file

from .labels import is_verified, load_ad_breaks, load_halftime, load_minor_game, load_skipped, save_labels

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
    for path in (repo / "data" / "labels").glob(f"{name}.labels*.csv"):
        path.unlink()
    real = repo / "tests" / "real"
    (real / f"{name}.npy").unlink(missing_ok=True)

    baseline_path = real / "baseline.json"
    baseline = json.loads(baseline_path.read_text())
    kept = {key: value for key, value in baseline.items() if not key.startswith(f"{name} ")}
    baseline_path.write_text(json.dumps(kept, indent=1) + "\n")

    learn_at = real / "learn-at.toml"
    learn_at.write_text("".join(line for line in learn_at.read_text().splitlines(keepends=True) if not line.startswith(f"{name} =")))

    moments = real / "moments.toml"
    header, *blocks = moments.read_text().split("\n[[moment]]\n")
    kept_blocks = [block for block in blocks if f'recording = "{name}"' not in block]
    moments.write_text("\n[[moment]]\n".join([header, *kept_blocks]))

    with (repo / "data" / "deleted-recordings.txt").open("a") as handle:
        handle.write(f"{name}\n")


class Labeler:
    def __init__(self, folder: Path, repo: Path = REPO):
        self.folder = folder
        self.repo = repo

    def videos(self) -> list[dict]:
        items = []
        for video in sorted(self.folder.glob("*.mkv")):
            labels = video.with_suffix(".labels.csv")
            breaks = sum(1 for line in labels.read_text().splitlines() if line.endswith(",ad_start")) if labels.exists() else 0
            verified = labels.exists() and is_verified(labels)
            items.append({"name": video.stem, "size_mb": round(video.stat().st_size / 1e6), "ad_breaks": breaks, "verified": verified})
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
                "skipped": skipped, "verified": verified}

    def delete(self, name: str) -> None:
        self.video(name)
        for path in self.folder.glob(f"{name}.*"):
            path.unlink()
        (self.folder / PREVIEW_DIR / f"{name}.mp4").unlink(missing_ok=True)
        forget_recording(self.repo, name)

    def save(self, name: str, breaks: list[list[float]], minor: list[list[float]], halftime: list[list[float]],
             skipped: list[list[float]], verified: bool) -> None:
        labels = self.video(name).with_suffix(".labels.csv")
        original = labels.with_name(f"{name}.labels.orig.csv")
        if labels.exists() and not original.exists():
            shutil.copy(labels, original)
        save_labels(labels, breaks, minor, halftime, skipped, verified)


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

    @app.get("/api/labels/<name>")
    def load(name):
        return jsonify(labeler.load(name))

    @app.put("/api/labels/<name>")
    def save(name):
        sent = request.get_json()
        labeler.save(name, sent["breaks"], sent["minor"], sent["halftime"], sent["skipped"], sent["verified"])
        return jsonify(labeler.load(name))

    @app.delete("/api/recordings/<name>")
    def delete(name):
        labeler.delete(name)
        return jsonify(labeler.videos())

    @app.get("/video/<name>")
    def video(name):
        return send_file(labeler.preview(name), mimetype="video/mp4", conditional=True)

    return app
