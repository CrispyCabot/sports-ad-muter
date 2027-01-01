import io
import time

from admuter import app, logos
from admuter.app import Actuator, Controller
from admuter.labels import load_network
from admuter.config import Config, StateStore
from admuter.decider import AD, GAME
from admuter.learner import OverlayLearner
from admuter.web import create_app
from synthetic import ad_screen, corner_logo, film, game_screen


class FakeCamera:
    recording_started = None
    upside_down = None

    def start(self, upside_down):
        self.upside_down = upside_down

    def turn_around(self, upside_down):
        self.upside_down = upside_down

    def start_recording(self, path):
        self.recording_started = time.monotonic()

    def stop(self):
        pass


def feed(controller, screen_fn, start, seconds, fps=3):
    for i in range(int(seconds * fps)):
        t = start + i / fps
        controller.step(film(screen_fn(t), seed=int(t * 10)), t)


def test_phone_page_flow(tmp_path):
    controller = Controller(Config(), tmp_path, FakeCamera())
    client = create_app(controller).test_client()
    assert b"Ad Muter" in client.get("/").data
    assert client.get("/api/status").json["version"].split()[0].isdigit()

    feed(controller, game_screen, 0, 6)
    assert client.get("/api/status").json["screen"] == "found"

    controller.learning = OverlayLearner("CBS", window=10, limit=10)
    feed(controller, game_screen, 6, 11)
    status = client.get("/api/status").json
    assert status["score_bugs"] == ["cbs"], status["message"]

    feed(controller, game_screen, 17, 3)
    assert client.get("/api/status").json["evidence"][1]["adds"] > 0
    feed(controller, game_screen, 20, 2)
    assert client.get("/api/status").json["score_bug_group"] == "cbs"
    feed(controller, ad_screen, 22, 6)
    assert client.get("/api/status").json["state"] == AD

    assert client.post("/api/override", json={"label": "game"}).json["state"] == "game"
    assert list((tmp_path / "examples" / "game").glob("*.jpg"))
    assert client.post("/api/preset", json={"preset": "aggressive"}).json["preset"] == "aggressive"
    assert client.post("/api/preset", json={"preset": "nope"}).status_code == 400
    assert client.post("/api/enabled", json={"enabled": False}).json["enabled"] is False
    corners = [[300, 150], [1010, 185], [990, 585], [310, 560]]
    assert client.post("/api/corners", json={"points": corners}).json["screen"] == "manual"
    assert client.post("/api/corners", json={"points": None}).json["screen"] == "not found"
    assert client.get("/camera.jpg").status_code == 200
    assert client.get("/field.jpg").status_code == 200
    assert client.get("/scorebug/cbs.png").status_code == 200
    assert client.post("/api/delete-bug", json={"name": "cbs"}).json["score_bugs"] == []
    assert client.post("/api/delete-bug", json={"name": "cbs"}).status_code == 400


def test_reset_forgets_the_field_and_group_but_keeps_the_score_bugs(tmp_path):
    controller = Controller(Config(), tmp_path, FakeCamera())
    client = create_app(controller).test_client()
    feed(controller, game_screen, 0, 6)
    controller.learning = OverlayLearner("CBS", window=10, limit=10)
    feed(controller, game_screen, 6, 21)
    before = client.get("/api/status").json
    assert before["score_bug_group"] == "cbs" and [o["name"] for o in before["group_overlays"]] == ["cbs"] and before["field_learned"]

    after = client.post("/api/reset", json={}).json
    assert after["score_bug_group"] is None and after["group_overlays"] == [] and not after["field_learned"]
    assert after["score_bugs"] == ["cbs"]
    feed(controller, game_screen, 27, 8)
    again = client.get("/api/status").json
    assert again["score_bug_group"] == "cbs" and again["field_learned"]


def test_cancel_learning_saves_nothing(tmp_path):
    controller = Controller(Config(), tmp_path, FakeCamera())
    client = create_app(controller).test_client()
    feed(controller, game_screen, 0, 6)
    assert client.post("/api/learn-bug", json={"name": "CBS"}).json["learning"] is not None
    feed(controller, game_screen, 6, 5)
    status = client.post("/api/cancel-learn-bug", json={}).json
    assert status["learning"] is None and status["score_bugs"] == []
    assert client.post("/api/cancel-learn-bug", json={}).status_code == 400


def recording_camera():
    camera = FakeCamera()
    camera.stop_recording = lambda: None
    return camera


def test_recordings_from_phone_page_are_marked_by_detection(tmp_path):
    controller = Controller(Config(), tmp_path, recording_camera())
    client = create_app(controller).test_client()
    name = client.post("/api/record/start", json={}).json["recording"]["name"]
    assert name.startswith("clip-")
    (tmp_path / "recordings" / f"{name}.mkv").write_bytes(b"v" * 20_000)
    assert client.post("/api/record/start", json={}).status_code == 400
    feed(controller, game_screen, 0, 6)
    feed(controller, ad_screen, 6, 6)
    feed(controller, game_screen, 12, 20)
    assert client.post("/api/record/delete", json={"name": name}).status_code == 400
    status = client.post("/api/record/stop", json={}).json
    assert status["recording"] is None and status["recordings"][0]["ad_breaks"] == 1, status["message"]
    lines = (tmp_path / "recordings" / f"{name}.labels.csv").read_text().splitlines()
    assert lines[0] == "time,event" and lines[1].endswith("ad_start") and lines[2].endswith("game_back")
    assert client.post("/api/record/delete", json={"name": name}).json["recordings"] == []
    assert not list((tmp_path / "recordings").iterdir())


def test_recording_is_marked_with_the_recognized_network(tmp_path):
    controller = Controller(Config(), tmp_path, recording_camera())
    controller.start_recording()
    name = controller.recording["name"]
    (tmp_path / "recordings" / f"{name}.mkv").write_bytes(b"v" * 20_000)
    controller.detector.groups.group = "altfox"
    controller.stop_recording()
    assert load_network(tmp_path / "recordings" / f"{name}.labels.csv") == "fox"


def test_recording_starts_once_the_game_is_on_and_keeps_going_when_ad_muting_is_off(tmp_path, monkeypatch):
    monkeypatch.setattr(app, "GAME_SEEN_WINDOW", 6.0)
    controller = Controller(Config(), tmp_path, recording_camera())
    client = create_app(controller).test_client()
    feed(controller, game_screen, 0, 6)
    controller.learning = OverlayLearner("CBS", window=10, limit=10)
    feed(controller, game_screen, 6, 11)
    assert controller.recording is None
    feed(controller, game_screen, 17, 8)
    status = client.get("/api/status").json
    assert status["recording"] and not status["auto_record_armed"]
    name = status["recording"]["name"]

    assert client.post("/api/enabled", json={"enabled": False}).json["recording"]["name"] == name
    feed(controller, ad_screen, 25, 8)
    client.post("/api/enabled", json={"enabled": True})
    feed(controller, game_screen, 33, 3)
    assert controller.recording["name"] == name and not controller.auto_record_armed
    client.post("/api/record/stop", json={})
    feed(controller, game_screen, 36, 8)
    assert controller.recording is None


def test_recording_keeps_going_without_the_game(tmp_path):
    controller = Controller(Config(), tmp_path, recording_camera())
    controller.start_recording()
    feed(controller, ad_screen, 0, 20)
    assert controller.recording is not None


def test_recording_stops_when_space_runs_low(tmp_path, monkeypatch):
    controller = Controller(Config(), tmp_path, recording_camera())
    controller.start_recording()
    monkeypatch.setattr(controller, "_free_gb", lambda: 0.5)
    feed(controller, game_screen, 0, 1)
    assert controller.recording is None and not controller.auto_record_armed
    assert "less than 1 GB" in controller.message


def test_auto_recording_can_be_turned_off(tmp_path):
    cfg = Config()
    cfg.recording.auto_start = False
    controller = Controller(cfg, tmp_path, recording_camera())
    assert not controller.auto_record_armed
    controller.set_enabled(False)
    controller.set_enabled(True)
    assert not controller.auto_record_armed


def test_muting_is_on_after_every_start(tmp_path):
    (tmp_path / "state.json").write_text('{"enabled": false, "preset": "aggressive"}')
    controller = Controller(Config(), tmp_path, FakeCamera())
    assert controller.enabled and controller.decider.preset_name == "aggressive"
    controller.set_enabled(False)
    assert Controller(Config(), tmp_path, FakeCamera()).enabled


def test_power_off_stops_controller(tmp_path):
    controller = Controller(Config(), tmp_path, FakeCamera())
    client = create_app(controller).test_client()
    assert client.post("/api/power-off").json == {"powering_off": True}
    assert controller.power_off_requested
    assert controller.stop_event.is_set()


def test_recording_without_video_is_reported(tmp_path):
    camera = FakeCamera()
    camera.stop_recording = lambda: None
    camera.recording_problem = lambda: "The video writer stopped (disk full)"
    controller = Controller(Config(), tmp_path, camera)
    client = create_app(controller).test_client()
    status = client.post("/api/record/start", json={}).json
    assert "disk full" in status["recording"]["problem"]
    status = client.post("/api/record/stop", json={}).json
    assert "didn't save" in status["message"] and "disk full" in status["message"]
    assert not list((tmp_path / "recordings").iterdir())


def test_turning_the_camera_around_moves_saved_corners_and_survives_restart(tmp_path):
    cfg = Config()
    camera = FakeCamera()
    controller = Controller(cfg, tmp_path, camera)
    client = create_app(controller).test_client()
    client.post("/api/corners", json={"points": [[100, 50], [1100, 60], [1110, 650], [90, 640]]})
    assert client.post("/api/upside-down", json={"upside_down": True}).json["upside_down"]
    controller._turn_around()
    assert camera.upside_down
    assert controller.store.state.manual_corners == [[170, 70], [1190, 80], [1180, 670], [180, 660]]
    assert controller.corners.tolist() == controller.store.state.manual_corners

    restarted = Controller(cfg, tmp_path, FakeCamera())
    assert restarted.store.state.upside_down
    assert restarted.corners.tolist() == [[170, 70], [1190, 80], [1180, 670], [180, 660]]

    client.post("/api/record/start", json={})
    assert client.post("/api/upside-down", json={"upside_down": False}).status_code == 400


class FlakyTv:
    def __init__(self, failures):
        self.failures = failures
        self.muted = False

    def mute(self):
        if self.failures:
            self.failures -= 1
            raise TimeoutError("The TV didn't change its mute")
        self.muted = True

    def unmute(self):
        self.muted = False


class FakeMusic:
    def __init__(self):
        self.starts = 0
        self.playing = False

    def ad_started(self):
        self.starts += 1
        self.playing = True

    def ad_ended(self):
        self.playing = False


def test_a_failed_mute_is_tried_again_while_the_ad_lasts(tmp_path):
    actuator = Actuator(Config(), tmp_path, StateStore(tmp_path), music := FakeMusic())
    actuator.muter = tv = FlakyTv(failures=2)
    actuator._apply(AD)
    assert not tv.muted and music.playing and actuator.mute_failing
    actuator._apply(AD)
    actuator._apply(AD)
    assert tv.muted and actuator.store.state.muted and not actuator.mute_failing
    assert music.starts == 1
    actuator._apply(GAME)
    actuator._apply(AD)
    actuator._apply(GAME)
    assert not tv.muted and not music.playing
    assert music.starts == 2


def test_the_tv_outline_is_checked_after_every_start(tmp_path):
    controller = Controller(Config(), tmp_path, FakeCamera())
    client = create_app(controller).test_client()
    assert client.get("/api/status").json["tv_check"] == {"confirmed": False, "finding": 0.0, "camera_ready": False, "looked": False}
    assert client.post("/api/tv-check/confirm", json={}).status_code == 400

    feed(controller, game_screen, 0, 6)
    check = client.get("/api/status").json["tv_check"]
    assert 0 < check["finding"] < 1 and check["camera_ready"] and check["looked"]
    assert client.post("/api/tv-check/confirm", json={}).status_code == 400

    feed(controller, game_screen, 6, 10)
    assert client.get("/api/status").json["tv_check"]["finding"] is None
    status = client.post("/api/tv-check/confirm", json={}).json
    assert status["tv_check"]["confirmed"] and status["screen"] == "manual"

    restarted = create_app(Controller(Config(), tmp_path, FakeCamera())).test_client()
    check = restarted.get("/api/status").json["tv_check"]
    assert not check["confirmed"] and check["finding"] is None

    assert client.post("/api/tv-check/open", json={}).json["tv_check"]["confirmed"] is False
    status = client.post("/api/corners", json={"points": None}).json
    assert status["tv_check"]["finding"] == 0.0 and status["screen"] == "not found"
    corners = [[300, 150], [1010, 185], [990, 585], [310, 560]]
    assert client.post("/api/corners", json={"points": corners}).json["tv_check"]["confirmed"] is True


def test_songs_are_added_and_ordered_from_the_phone_page(tmp_path):
    client = create_app(Controller(Config(), tmp_path, FakeCamera())).test_client()
    files = {"songs": [(io.BytesIO(b"x"), "Zombie Nation.mp3"), (io.BytesIO(b"x"), "Kernkraft.flac")]}
    assert client.post("/api/music/upload", data=files).json["music"]["songs"] == ["Kernkraft.flac", "Zombie Nation.mp3"]
    assert client.post("/api/music/play-next", json={"name": "Zombie Nation.mp3"}).json["music"]["songs"][0] == "Zombie Nation.mp3"
    bad = client.post("/api/music/upload", data={"songs": [(io.BytesIO(b"x"), "lineup.pdf")]})
    assert bad.status_code == 400 and "isn't a music file" in bad.json["error"]
    assert client.post("/api/music/rewind", json={}).status_code == 404


def test_a_learned_corner_logo_is_shown_and_can_be_deleted(tmp_path, monkeypatch):
    monkeypatch.setattr(logos, "LEARN_LOOKS", 5)
    controller = Controller(Config(), tmp_path, FakeCamera())
    client = create_app(controller).test_client()
    screen = lambda t: corner_logo(game_screen(t))
    feed(controller, screen, 0, 6)
    controller.learning = OverlayLearner("CBS", window=10, limit=10)
    feed(controller, screen, 6, 24)
    status = client.get("/api/status").json
    assert [o["name"] for o in status["group_overlays"]] == ["cbs", "cbs-logo"]
    assert (tmp_path / "scorebugs" / "football" / "logos" / "cbs.npz").exists()
    assert client.get("/scorebug/cbs-logo.png").status_code == 200
    after = client.post("/api/delete-bug", json={"name": "cbs-logo"}).json
    assert [b["name"] for b in after["score_bug_details"]] == ["cbs"]
