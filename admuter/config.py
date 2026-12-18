import json
import tomllib
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

DEFAULT_DATA_DIR = Path.home() / "admuter-data"


@dataclass
class CameraConfig:
    width: int = 1280
    height: int = 720
    process_fps: float = 3.0
    record_fps: int = 15
    record_bitrate: int = 4_000_000


@dataclass
class ScreenConfig:
    refind_minutes: float = 5.0


@dataclass
class DetectorConfig:
    sport: str = "football"
    preset: str = "balanced"


@dataclass
class MuteConfig:
    backend: str = "none"
    host: str = ""
    mode: str = "toggle"
    volume_steps: int = 10


@dataclass
class MusicConfig:
    player: str = "songs"
    volume: int = 70
    fade_seconds: float = 3.0
    audio_device: str = ""


@dataclass
class RecordingConfig:
    auto_start: bool = True


@dataclass
class WebConfig:
    port: int = 8080


@dataclass
class Config:
    camera: CameraConfig = field(default_factory=CameraConfig)
    screen: ScreenConfig = field(default_factory=ScreenConfig)
    detector: DetectorConfig = field(default_factory=DetectorConfig)
    mute: MuteConfig = field(default_factory=MuteConfig)
    music: MusicConfig = field(default_factory=MusicConfig)
    recording: RecordingConfig = field(default_factory=RecordingConfig)
    web: WebConfig = field(default_factory=WebConfig)


def load_config(data_dir: Path) -> Config:
    config = Config()
    path = data_dir / "config.toml"
    if not path.exists():
        return config
    raw = tomllib.loads(path.read_text())
    for section in fields(Config):
        values = raw.get(section.name, {})
        target = getattr(config, section.name)
        known = {f.name for f in fields(target)}
        unknown = set(values) - known
        if unknown:
            raise ValueError(f"Unknown setting(s) in [{section.name}]: {', '.join(sorted(unknown))}")
        for key, value in values.items():
            setattr(target, key, value)
    return config


@dataclass
class RuntimeState:
    enabled: bool = True
    sport: str = ""
    preset: str = ""
    manual_corners: list | None = None
    muted: bool = False
    upside_down: bool = False


class StateStore:
    def __init__(self, data_dir: Path):
        self.path = data_dir / "state.json"
        self.state = RuntimeState()
        if self.path.exists():
            raw = json.loads(self.path.read_text())
            known = {f.name for f in fields(RuntimeState)}
            self.state = RuntimeState(**{k: v for k, v in raw.items() if k in known})

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(asdict(self.state), indent=2))
        tmp.replace(self.path)
