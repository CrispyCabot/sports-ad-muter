import json
import os
import random
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

from .config import MusicConfig
from .settings import set_setting

FADE_STEPS = 20
AUDIO_TYPES = {".mp3", ".m4a", ".aac", ".flac", ".ogg", ".opus", ".wav"}
YT_DLP = [sys.executable, "-m", "yt_dlp"]
TRIM_SILENCE = ("silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.2,areverse,"
                "silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.2,areverse")


class MusicPlayer:
    """The song list on the phone page, played through mpv. Fades in at each ad break and pauses when the game returns."""

    def __init__(self, cfg: MusicConfig, data_dir: Path):
        self.cfg = cfg
        self.data_dir = data_dir
        self.folder = data_dir / "music"
        self.order_path = data_dir / "music-order.json"
        self.socket_path = os.path.join(tempfile.gettempdir(), f"admuter-mpv-{os.getpid()}.sock")
        self.process: subprocess.Popen | None = None
        self.lock = threading.RLock()
        self.next_id = 0
        self.adding = 0
        self.add_error = ""

    def songs(self) -> list[str]:
        on_disk = sorted(p.name for p in self.folder.glob("*") if p.suffix.lower() in AUDIO_TYPES)
        saved = json.loads(self.order_path.read_text()) if self.order_path.exists() else []
        kept = [name for name in saved if name in on_disk]
        return kept + [name for name in on_disk if name not in kept]

    def _save_order(self, order: list[str]) -> None:
        self.order_path.write_text(json.dumps(order))

    @property
    def running(self) -> bool:
        return self.process is not None and self.process.poll() is None

    def _launch(self) -> None:
        if self.running:
            return
        Path(self.socket_path).unlink(missing_ok=True)
        args = [
            "mpv", "--no-video", "--idle=yes", "--pause", f"--volume={self.cfg.volume}", "--really-quiet",
            f"--input-ipc-server={self.socket_path}", "--loop-playlist=inf",
        ]
        if self.cfg.audio_device:
            args.append(f"--audio-device={self.cfg.audio_device}")
        self.process = subprocess.Popen(args, stdin=subprocess.DEVNULL)
        deadline = time.monotonic() + 5
        while not os.path.exists(self.socket_path) and time.monotonic() < deadline:
            time.sleep(0.05)

    def _request(self, *command):
        reply = self._send(*command)
        if reply["error"] != "success":
            raise RuntimeError(f"The music player refused {command[0]}: {reply['error']}")
        return reply.get("data")

    def _loaded_property(self, name: str) -> float | None:
        """None while mpv is still opening the song, when it doesn't know the position or length yet."""
        reply = self._send("get_property", name)
        if reply["error"] == "property unavailable":
            return None
        if reply["error"] != "success":
            raise RuntimeError(f"The music player refused get_property {name}: {reply['error']}")
        return reply["data"]

    def _send(self, *command) -> dict:
        with self.lock:
            self.next_id += 1
            request_id = self.next_id
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
                sock.settimeout(2)
                sock.connect(self.socket_path)
                sock.sendall((json.dumps({"command": list(command), "request_id": request_id}) + "\n").encode())
                for line in sock.makefile():
                    reply = json.loads(line)
                    if reply.get("request_id") == request_id:
                        return reply

    def _playlist(self) -> list[dict]:
        return self._request("get_property", "playlist")

    def _sync(self) -> list[str]:
        """Makes mpv's playlist match the song list, keeping the current song playing."""
        order = self.songs()
        self._launch()
        playing = [Path(entry["filename"]).name for entry in self._playlist()]
        for index in reversed(range(len(playing))):
            if playing[index] not in order:
                self._request("playlist-remove", index)
                del playing[index]
        for name in order:
            if name not in playing:
                self._request("loadfile", str(self.folder / name), "append")
                playing.append(name)
        for index, name in enumerate(order):
            moved_from = playing.index(name)
            if moved_from != index:
                self._request("playlist-move", moved_from, index)
                playing.insert(index, playing.pop(moved_from))
        return order

    def _current(self) -> str | None:
        if not self.running:
            return None
        return next((Path(e["filename"]).name for e in self._playlist() if e.get("current")), None)

    def _is_playing(self) -> bool:
        return self._current() is not None and not self._request("get_property", "pause")

    def status(self) -> dict:
        with self.lock:
            current = self._current()
            return {"player": "songs", "songs": self.songs(), "current": current, "playing": self._is_playing(),
                    "position": self._loaded_property("time-pos") if current else None,
                    "duration": self._loaded_property("duration") if current else None,
                    "volume": self.cfg.volume, "adding": self.adding, "add_error": self.add_error}

    def seek(self, seconds: float) -> None:
        with self.lock:
            self._request("set_property", "time-pos", seconds)

    def add_link(self, url: str) -> None:
        if not url.startswith("https://"):
            raise ValueError("Paste a YouTube link that starts with https://")
        with self.lock:
            self.adding += 1
        threading.Thread(target=self._download, args=(url,), daemon=True).start()

    def _download(self, url: str) -> None:
        with tempfile.TemporaryDirectory(dir=self.data_dir) as folder:
            result = subprocess.run(
                [*YT_DLP, "--no-playlist", "-x", "--audio-format", "mp3", "--audio-quality", "0", "--embed-metadata",
                 "--ppa", f"ExtractAudio:-af {TRIM_SILENCE}", "-o", f"{folder}/%(title)s.%(ext)s",
                 "--print", "after_move:filepath", url],
                capture_output=True, text=True)
            if result.returncode == 0:
                song = Path(result.stdout.strip().splitlines()[-1])
                self.upload(song.name, lambda path: shutil.move(song, path))
            with self.lock:
                self.add_error = "" if result.returncode == 0 else result.stderr.strip().splitlines()[-1]
                self.adding -= 1

    def upload(self, filename: str, save) -> None:
        name = Path(filename).name
        if Path(name).suffix.lower() not in AUDIO_TYPES:
            raise ValueError(f"'{name}' isn't a music file. Use mp3, m4a, aac, flac, ogg, opus or wav.")
        self.folder.mkdir(parents=True, exist_ok=True)
        save(self.folder / name)
        with self.lock:
            if self.running:
                self._sync()

    def remove(self, name: str) -> None:
        with self.lock:
            (self.folder / self._known(name)).unlink()
            if self.running:
                self._sync()

    def move(self, name: str, to: int) -> None:
        with self.lock:
            order = self.songs()
            order.remove(self._known(name))
            order.insert(max(0, min(to, len(order))), name)
            self._save_order(order)
            if self.running:
                self._sync()

    def play_next(self, name: str) -> None:
        with self.lock:
            order = [song for song in self.songs() if song != self._known(name)]
            current = self._current()
            self.move(name, order.index(current) + 1 if current in order else 0)

    def shuffle(self) -> None:
        with self.lock:
            order = self.songs()
            random.shuffle(order)
            self._save_order(order)
            if self.running:
                self._sync()

    def play(self, name: str | None = None) -> None:
        with self.lock:
            order = self._sync()
            if not order:
                raise ValueError("Add some songs first.")
            if name is not None:
                self._request("set_property", "playlist-pos", order.index(self._known(name)))
            elif self._current() is None:
                self._request("set_property", "playlist-pos", 0)
            self._request("set_property", "volume", self.cfg.volume)
            self._request("set_property", "pause", False)

    def pause(self) -> None:
        with self.lock:
            if self.running:
                self._request("set_property", "pause", True)

    def next(self) -> None:
        with self.lock:
            self._sync()
            self._request("playlist-next", "force")

    def previous(self) -> None:
        with self.lock:
            self._sync()
            self._request("playlist-prev", "force")

    def set_volume(self, volume: int) -> None:
        set_setting(self.data_dir, "music.volume", str(volume))
        with self.lock:
            self.cfg.volume = volume
            if self.running:
                self._request("set_property", "volume", volume)

    def _known(self, name: str) -> str:
        if name not in self.songs():
            raise ValueError(f"No song named '{name}'")
        return name

    def _fade(self, start: float, end: float) -> None:
        for i in range(1, FADE_STEPS + 1):
            self._request("set_property", "volume", start + (end - start) * i / FADE_STEPS)
            time.sleep(self.cfg.fade_seconds / FADE_STEPS)

    def ad_started(self) -> None:
        with self.lock:
            if not self.songs() or self._is_playing():
                return
            self._sync()
            if self._current() is None:
                self._request("set_property", "playlist-pos", 0)
            self._request("set_property", "volume", 0)
            self._request("set_property", "pause", False)
        self._fade(0, self.cfg.volume)

    def ad_ended(self) -> None:
        if not self._is_playing():
            return
        self._fade(self.cfg.volume, 0)
        with self.lock:
            self._request("set_property", "pause", True)
            self._request("set_property", "volume", self.cfg.volume)

    def close(self) -> None:
        if self.running:
            self.process.terminate()
