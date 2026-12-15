import base64
import json
import logging
import time
from pathlib import Path

from .config import MuteConfig

log = logging.getLogger(__name__)

CODE_NAMES = ("mute", "volume_down", "volume_up")


class NullMuter:
    def mute(self) -> None:
        log.info("Would mute the TV (mute backend is 'none')")

    def unmute(self) -> None:
        log.info("Would unmute the TV (mute backend is 'none')")


def connect(host: str = ""):
    import broadlink

    if host:
        device = broadlink.hello(host)
    else:
        found = broadlink.discover(timeout=5)
        if not found:
            raise RuntimeError("No BroadLink found on the network. Is it set up in the BroadLink app and on the same Wi-Fi?")
        device = found[0]
    device.auth()
    return device


def load_codes(path: Path) -> dict[str, str]:
    return json.loads(path.read_text()) if path.exists() else {}


def learn_code(device, name: str, path: Path, timeout: float = 30.0) -> None:
    from broadlink.exceptions import ReadError, StorageError

    device.enter_learning()
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        time.sleep(1)
        try:
            packet = device.check_data()
        except (ReadError, StorageError):
            continue
        codes = load_codes(path)
        codes[name] = base64.b64encode(packet).decode()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(codes, indent=2))
        return
    raise TimeoutError(
        "No remote button seen. Point the remote at the BroadLink from close up and try again. "
        "If the remote isn't infrared and the TV is a Google TV, mute it over Wi-Fi instead (setup step 11): admuter tv find"
    )


class BroadlinkMuter:
    def __init__(self, cfg: MuteConfig, codes_path: Path):
        self.cfg = cfg
        self.codes = load_codes(codes_path)
        needed = ["mute"] if cfg.mode == "toggle" else ["volume_down", "volume_up"]
        missing = [n for n in needed if n not in self.codes]
        if missing:
            raise RuntimeError(f"Missing learned remote code(s): {', '.join(missing)}. Run: admuter ir learn {missing[0]}")
        self.device = None

    def _send(self, name: str) -> None:
        packet = base64.b64decode(self.codes[name])
        for attempt in range(2):
            try:
                if self.device is None:
                    self.device = connect(self.cfg.host)
                self.device.send_data(packet)
                return
            except Exception:
                self.device = None
                if attempt:
                    raise
                time.sleep(0.5)

    def _press(self, name: str, times: int) -> None:
        for _ in range(times):
            self._send(name)
            time.sleep(0.2)

    def mute(self) -> None:
        if self.cfg.mode == "toggle":
            self._send("mute")
        else:
            self._press("volume_down", self.cfg.volume_steps)

    def unmute(self) -> None:
        if self.cfg.mode == "toggle":
            self._send("mute")
        else:
            self._press("volume_up", self.cfg.volume_steps)


def make_muter(cfg: MuteConfig, data_dir: Path):
    if cfg.backend == "none":
        return NullMuter()
    if cfg.backend == "broadlink":
        if cfg.mode not in ("toggle", "volume"):
            raise ValueError("mute.mode must be 'toggle' or 'volume'")
        return BroadlinkMuter(cfg, data_dir / "ir_codes.json")
    if cfg.backend == "googletv":
        from .googletv import GoogleTvMuter

        return GoogleTvMuter(cfg, data_dir)
    raise ValueError("mute.backend must be 'none', 'broadlink' or 'googletv'")
