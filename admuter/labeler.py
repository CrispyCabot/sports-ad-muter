import logging
import shutil
from importlib import resources
from pathlib import Path

import av
from flask import Flask, Response, jsonify, request, send_file

from .labels import is_verified, load_ad_breaks, load_minor_game, save_labels

PREVIEW_DIR = ".label-previews"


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


class Labeler:
    def __init__(self, folder: Path):
        self.folder = folder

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
        breaks, minor = ([load(labels, duration=duration) for load in (load_ad_breaks, load_minor_game)]
                         if labels.exists() else ([], []))
        verified = labels.exists() and is_verified(labels)
        return {"name": name, "duration": duration, "breaks": breaks, "minor": minor, "verified": verified}

    def save(self, name: str, breaks: list[list[float]], minor: list[list[float]], verified: bool) -> None:
        labels = self.video(name).with_suffix(".labels.csv")
        original = labels.with_name(f"{name}.labels.orig.csv")
        if labels.exists() and not original.exists():
            shutil.copy(labels, original)
        save_labels(labels, breaks, minor, verified)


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
        labeler.save(name, sent["breaks"], sent["minor"], sent["verified"])
        return jsonify(labeler.load(name))

    @app.get("/video/<name>")
    def video(name):
        return send_file(labeler.preview(name), mimetype="video/mp4", conditional=True)

    return app
