import tomllib
from dataclasses import dataclass
from importlib import resources
from pathlib import Path

import numpy as np


@dataclass(frozen=True)
class FieldProfile:
    hue: tuple[int, int]
    sat_min: int
    learn: bool
    min_share: float
    strong_share: float


@dataclass(frozen=True)
class LinesProfile:
    enabled: bool
    min_length: float
    min_count: int


@dataclass(frozen=True)
class SportProfile:
    key: str
    name: str
    field: FieldProfile
    lines: LinesProfile
    picture: np.ndarray | None = None

    @property
    def corner_logos(self) -> bool:
        """The picture model knows the game without a score bug, and corner logos beside it only added mistakes."""
        return self.picture is None


def _parse(key: str, text: str, picture: np.ndarray | None = None) -> SportProfile:
    raw = tomllib.loads(text)
    f = raw["field"]
    lines = raw.get("lines", {})
    return SportProfile(
        key=key,
        name=raw.get("name", key.title()),
        field=FieldProfile(
            hue=(int(f["hue"][0]), int(f["hue"][1])),
            sat_min=int(f.get("sat_min", 50)),
            learn=bool(f.get("learn", True)),
            min_share=float(f.get("min_share", 0.3)),
            strong_share=float(f.get("strong_share", 0.5)),
        ),
        lines=LinesProfile(
            enabled=bool(lines.get("enabled", False)),
            min_length=float(lines.get("min_length", 0.12)),
            min_count=int(lines.get("min_count", 2)),
        ),
        picture=picture,
    )


def available_sports(data_dir: Path | None = None) -> dict[str, SportProfile]:
    sports = {}
    for entry in resources.files(__package__).iterdir():
        if entry.name.endswith(".toml"):
            key = entry.name.removesuffix(".toml")
            weights = Path(__file__).with_name(f"{key}.npy")
            sports[key] = _parse(key, entry.read_text(), np.load(weights) if weights.exists() else None)
    if data_dir and (data_dir / "sports").is_dir():
        for path in sorted((data_dir / "sports").glob("*.toml")):
            sports[path.stem] = _parse(path.stem, path.read_text())
    return sports


def load_sport(key: str, data_dir: Path | None = None) -> SportProfile:
    sports = available_sports(data_dir)
    if key not in sports:
        raise ValueError(f"Unknown sport '{key}'. Available: {', '.join(sorted(sports))}")
    return sports[key]
