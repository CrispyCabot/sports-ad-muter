import json
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

from .config import MusicConfig
from .settings import set_setting

PORT = 3678
BINARY = Path.home() / ".local" / "bin" / "go-librespot"
FADE_STEPS = 20


class SpotifyPlayer:
    """Makes the Pi a Spotify Connect speaker named Ad Muter. Needs Spotify Premium."""

    def __init__(self, cfg: MusicConfig, data_dir: Path):
        self.cfg = cfg
        self.data_dir = data_dir
        self.folder = data_dir / "spotify"
        self.process = self._launch()

    def _launch(self) -> subprocess.Popen:
        self.folder.mkdir(parents=True, exist_ok=True)
        (self.folder / "config.yml").write_text(json.dumps({
            "device_name": "Ad Muter",
            "device_type": "speaker",
            "audio_backend": "pulseaudio",
            "zeroconf_enabled": True,
            "credentials": {"type": "zeroconf", "zeroconf": {"persist_credentials": True}},
            "server": {"enabled": True, "address": "localhost", "port": PORT},
            "volume_steps": 100,
            "initial_volume": self.cfg.volume,
        }))
        process = subprocess.Popen([str(BINARY), "-config_dir", str(self.folder)], stdin=subprocess.DEVNULL)
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            try:
                self._call("GET", "/status")
                break
            except urllib.error.URLError:
                time.sleep(0.1)
        return process

    def _call(self, method: str, path: str, body: dict | None = None) -> dict | None:
        data = json.dumps(body).encode() if body is not None else None
        request = urllib.request.Request(f"http://localhost:{PORT}{path}", data=data, method=method,
                                         headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=3) as response:
            text = response.read()
        return json.loads(text) if response.status == 200 and text else None

    def _state(self) -> dict | None:
        state = self._call("GET", "/status")
        return state if state and state["track"] else None

    def status(self) -> dict:
        state = self._state()
        current = f"{state['track']['name']} by {', '.join(state['track']['artist_names'])}" if state else None
        playing = state is not None and not state["paused"] and not state["stopped"]
        return {"player": "spotify", "current": current, "playing": playing,
                "position": state["track"]["position"] / 1000 if state else None,
                "duration": state["track"]["duration"] / 1000 if state else None, "volume": self.cfg.volume}

    def _volume(self, volume: float) -> None:
        self._call("POST", "/player/volume", {"volume": round(volume)})

    def _fade(self, start: float, end: float) -> None:
        for i in range(1, FADE_STEPS + 1):
            self._volume(start + (end - start) * i / FADE_STEPS)
            time.sleep(self.cfg.fade_seconds / FADE_STEPS)

    def play(self) -> None:
        if self._state() is None:
            raise ValueError("Pick Ad Muter as the speaker in the Spotify app and start something first.")
        self._volume(self.cfg.volume)
        self._call("POST", "/player/resume")

    def pause(self) -> None:
        self._call("POST", "/player/pause")

    def seek(self, seconds: float) -> None:
        self._call("POST", "/player/seek", {"position": round(seconds * 1000)})

    def next(self) -> None:
        self._call("POST", "/player/next", {})

    def previous(self) -> None:
        self._call("POST", "/player/prev", {})

    def set_volume(self, volume: int) -> None:
        set_setting(self.data_dir, "music.volume", str(volume))
        self.cfg.volume = volume
        self._volume(volume)

    def ad_started(self) -> None:
        if self._state() is None or self.status()["playing"]:
            return
        self._volume(0)
        self._call("POST", "/player/resume")
        self._fade(0, self.cfg.volume)

    def ad_ended(self) -> None:
        if not self.status()["playing"]:
            return
        self._fade(self.cfg.volume, 0)
        self._call("POST", "/player/pause")
        self._volume(self.cfg.volume)

    def close(self) -> None:
        self.process.terminate()
