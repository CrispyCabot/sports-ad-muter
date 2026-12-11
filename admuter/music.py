import json
import logging
import os
import random
import shutil
import socket
import subprocess
import tempfile
import time
from pathlib import Path

from .config import MusicConfig

log = logging.getLogger(__name__)
FADE_STEPS = 20
AUDIO_TYPES = {".mp3", ".m4a", ".aac", ".flac", ".ogg", ".opus", ".wav"}


class NullMusic:
    def start(self) -> None:
        pass

    def stop(self) -> None:
        pass

    def close(self) -> None:
        pass


class MpvMusic:
    """Plays a folder of songs or a stream URL through mpv, paused between ad breaks."""

    def __init__(self, cfg: MusicConfig):
        if shutil.which("mpv") is None:
            raise RuntimeError("mpv is not installed (sudo apt install mpv)")
        self.cfg = cfg
        self.is_stream = cfg.source.startswith(("http://", "https://"))
        if not self.is_stream and not Path(cfg.source).expanduser().exists():
            raise FileNotFoundError(f"Music source not found: {cfg.source}")
        self.socket_path = os.path.join(tempfile.gettempdir(), f"admuter-mpv-{os.getpid()}.sock")
        self.process: subprocess.Popen | None = None
        self.loaded = False

    def _launch(self) -> None:
        if self.process and self.process.poll() is None:
            return
        args = [
            "mpv", "--no-video", "--idle=yes", "--pause", "--volume=0", "--really-quiet",
            f"--input-ipc-server={self.socket_path}", "--loop-playlist=inf",
        ]
        if self.cfg.audio_device:
            args.append(f"--audio-device={self.cfg.audio_device}")
        self.process = subprocess.Popen(args, stdin=subprocess.DEVNULL)
        self.loaded = False
        deadline = time.monotonic() + 5
        while not os.path.exists(self.socket_path) and time.monotonic() < deadline:
            time.sleep(0.1)

    def _write_playlist(self) -> Path:
        source = Path(self.cfg.source).expanduser()
        songs = [source] if source.is_file() else [p for p in source.rglob("*") if p.suffix.lower() in AUDIO_TYPES]
        if not songs:
            raise FileNotFoundError(f"No songs found in {source}")
        random.shuffle(songs)
        playlist = Path(tempfile.gettempdir()) / f"admuter-playlist-{os.getpid()}.m3u"
        playlist.write_text("\n".join(str(p) for p in songs) + "\n")
        return playlist

    def _command(self, *command) -> None:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
            sock.settimeout(2)
            sock.connect(self.socket_path)
            sock.sendall((json.dumps({"command": list(command)}) + "\n").encode())

    def _fade(self, start: float, end: float) -> None:
        for i in range(1, FADE_STEPS + 1):
            self._command("set_property", "volume", start + (end - start) * i / FADE_STEPS)
            time.sleep(self.cfg.fade_seconds / FADE_STEPS)

    def start(self) -> None:
        try:
            self._launch()
            if self.is_stream:
                self._command("loadfile", self.cfg.source)
            elif not self.loaded:
                self._command("loadlist", str(self._write_playlist()))
                self.loaded = True
            self._command("set_property", "volume", 0)
            self._command("set_property", "pause", False)
            self._fade(0, self.cfg.volume)
        except OSError:
            log.exception("Could not start music")

    def stop(self) -> None:
        try:
            self._fade(self.cfg.volume, 0)
            self._command("set_property", "pause", True)
            if self.is_stream:
                self._command("stop")
                self.loaded = False
        except OSError:
            log.exception("Could not stop music")

    def close(self) -> None:
        if self.process and self.process.poll() is None:
            self.process.terminate()


def make_music(cfg: MusicConfig):
    return MpvMusic(cfg) if cfg.source else NullMusic()
