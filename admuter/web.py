import logging
from importlib import resources

from flask import Flask, Response, jsonify, request


def create_app(controller) -> Flask:
    app = Flask(__name__)
    logging.getLogger("werkzeug").setLevel(logging.WARNING)
    page = resources.files("admuter").joinpath("static/index.html").read_text()

    def body() -> dict:
        return request.get_json(silent=True) or {}

    def ok():
        return jsonify(controller.status())

    @app.errorhandler(ValueError)
    @app.errorhandler(RuntimeError)
    def bad_request(error):
        return jsonify({"error": str(error)}), 400

    @app.get("/")
    def index():
        return Response(page, mimetype="text/html")

    @app.get("/api/status")
    def status():
        return ok()

    @app.post("/api/enabled")
    def enabled():
        controller.set_enabled(bool(body().get("enabled")))
        return ok()

    @app.post("/api/upside-down")
    def upside_down():
        controller.set_upside_down(bool(body().get("upside_down")))
        return ok()

    @app.post("/api/override")
    def override():
        controller.override(str(body().get("label")))
        return ok()

    @app.post("/api/preset")
    def preset():
        controller.set_preset(str(body().get("preset")))
        return ok()

    @app.post("/api/sport")
    def sport():
        controller.set_sport(str(body().get("sport")))
        return ok()

    @app.post("/api/corners")
    def corners():
        points = body().get("points")
        if points is not None and (len(points) != 4 or any(len(p) != 2 for p in points)):
            raise ValueError("Send four [x, y] points")
        controller.set_corners(points)
        return ok()

    @app.post("/api/tv-check/confirm")
    def tv_check_confirm():
        controller.confirm_corners()
        return ok()

    @app.post("/api/tv-check/open")
    def tv_check_open():
        controller.check_tv()
        return ok()

    @app.post("/api/learn-bug")
    def learn_bug():
        controller.start_learning(str(body().get("name", "")).strip())
        return ok()

    @app.post("/api/cancel-learn-bug")
    def cancel_learn_bug():
        controller.cancel_learning()
        return ok()

    @app.post("/api/reset")
    def reset():
        controller.reset_detection()
        return ok()

    @app.post("/api/delete-bug")
    def delete_bug():
        controller.delete_bug(str(body().get("name", "")))
        return ok()

    @app.get("/scorebug/<name>.png")
    def bug_preview(name: str):
        data = controller.bug_preview(name)
        if data is None:
            return Response(status=404)
        return Response(data, mimetype="image/png", headers={"Cache-Control": "no-store"})

    @app.post("/api/record/start")
    def record_start():
        controller.start_recording()
        return ok()

    @app.post("/api/record/stop")
    def record_stop():
        controller.stop_recording()
        return ok()

    @app.post("/api/record/delete")
    def record_delete():
        controller.delete_recording(str(body().get("name", "")))
        return ok()

    @app.post("/api/music/upload")
    def music_upload():
        for song in request.files.getlist("songs"):
            controller.music.upload(song.filename, song.save)
        return ok()

    @app.post("/api/music/<action>")
    def music(action: str):
        player, data = controller.music, body()
        actions = {
            "play": lambda: player.play(str(data["name"])) if "name" in data else player.play(),
            "pause": player.pause,
            "next": player.next,
            "previous": player.previous,
            "shuffle": player.shuffle,
            "play-next": lambda: player.play_next(str(data["name"])),
            "move": lambda: player.move(str(data["name"]), int(data["to"])),
            "remove": lambda: player.remove(str(data["name"])),
            "seek": lambda: player.seek(float(data["seconds"])),
            "add-link": lambda: player.add_link(str(data["url"]).strip()),
            "volume": lambda: player.set_volume(int(data["volume"])),
        }
        if action not in actions:
            return Response(status=404)
        actions[action]()
        return ok()

    @app.post("/api/stop")
    def stop():
        controller.stop()
        return jsonify({"stopped": True})

    @app.post("/api/power-off")
    def power_off():
        controller.power_off()
        return jsonify({"powering_off": True})

    @app.get("/<which>.jpg")
    def image(which: str):
        data = controller.jpeg(which) if which in ("camera", "flat", "field") else None
        if data is None:
            return Response(status=404)
        return Response(data, mimetype="image/jpeg", headers={"Cache-Control": "no-store"})

    return app
