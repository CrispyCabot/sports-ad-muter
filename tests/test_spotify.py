import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from admuter import spotify
from admuter.config import MusicConfig
from admuter.spotify import SpotifyPlayer


class FakeLibrespot(BaseHTTPRequestHandler):
    track = None
    paused = True
    volumes: list[int] = []
    seeks: list[int] = []
    calls: list[str] = []

    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.track is None:
            self.send_response(204)
            self.end_headers()
            return
        body = json.dumps({"track": self.track, "paused": self.paused, "stopped": False}).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        data = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        FakeLibrespot.calls.append(self.path)
        if self.path == "/player/seek":
            FakeLibrespot.seeks.append(json.loads(data)["position"])
        if self.path == "/player/volume":
            FakeLibrespot.volumes.append(json.loads(data)["volume"])
        FakeLibrespot.paused = {"/player/pause": True, "/player/resume": False}.get(self.path, self.paused)
        self.send_response(200)
        self.end_headers()


@pytest.fixture
def player(tmp_path, monkeypatch):
    server = ThreadingHTTPServer(("localhost", 0), FakeLibrespot)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    binary = tmp_path / "go-librespot"
    binary.write_text("#!/bin/sh\nexec sleep 60\n")
    binary.chmod(0o755)
    monkeypatch.setattr(spotify, "PORT", server.server_address[1])
    monkeypatch.setattr(spotify, "BINARY", binary)
    FakeLibrespot.track, FakeLibrespot.paused, FakeLibrespot.volumes, FakeLibrespot.seeks, FakeLibrespot.calls = None, True, [], [], []
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    (data_dir / "config.toml").write_text("")
    player = SpotifyPlayer(MusicConfig(volume=60, fade_seconds=0), data_dir)
    yield player
    player.close()
    server.shutdown()


def test_waits_for_a_phone_to_pick_it_as_the_speaker(player):
    assert json.loads((player.folder / "config.yml").read_text())["initial_volume"] == 60
    assert player.status() == {"player": "spotify", "current": None, "playing": False, "position": None, "duration": None,
                               "volume": 60}
    with pytest.raises(ValueError):
        player.play()
    player.ad_started()
    assert FakeLibrespot.calls == []


def test_fades_in_for_ads_and_always_pauses_when_the_game_returns(player):
    FakeLibrespot.track = {"name": "Mr. Brightside", "artist_names": ["The Killers"], "position": 61500, "duration": 222000}
    status = player.status()
    assert (status["current"], status["position"], status["duration"]) == ("Mr. Brightside by The Killers", 61.5, 222)
    player.ad_started()
    assert player.status()["playing"]
    assert FakeLibrespot.volumes[0] == 0 and FakeLibrespot.volumes[-1] == 60
    player.ad_ended()
    assert not player.status()["playing"]
    assert FakeLibrespot.volumes[-1] == 60
    player.set_volume(30)
    player.next()
    player.seek(90.25)
    assert FakeLibrespot.calls[-3:] == ["/player/volume", "/player/next", "/player/seek"]
    assert FakeLibrespot.seeks == [90250]
    assert "volume = 30" in (player.data_dir / "config.toml").read_text()
