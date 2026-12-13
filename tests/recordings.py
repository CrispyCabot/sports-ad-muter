import hashlib
import tempfile
import tomllib
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from functools import cache
from pathlib import Path

import numpy as np

import admuter
from admuter.detector import Signals
from admuter.evaluate import compute_signals, learn_bug_from_video, load_signals, save_signals
from admuter.labels import load_ad_breaks, parse_time
from admuter.scorebug import BugLibrary
from admuter.sports import SportProfile, load_sport

DATA = Path.home() / "admuter-data"
RECORDINGS = DATA / "recordings"
PI_BUGS = DATA / "scorebugs-20261213-cbs" / "football"
REAL = Path(__file__).parent / "real"
PI = "pi"
LEARN_AT = {"clip-20261212-1952": "8:10", "clip-20261213-1337": "8:00", "clip-20261213-1451": "5:00",
            "clip-20261213-1634": "10:00"}
SAMPLE_FPS = 3.0
REFIND_MINUTES = 5.0
DETECTION_CODE = ["camera", "detector", "evaluate", "field", "follow", "learner", "picture", "scorebug", "screen"]


def labeled_recordings() -> list[str]:
    return sorted(v.stem for v in RECORDINGS.glob("*.mkv") if v.with_suffix(".labels.csv").exists())


def cases() -> list[tuple[str, str]]:
    """Each recording with the Pi's score bugs, and with one learned from the recording itself."""
    names = labeled_recordings()
    return [(n, PI) for n in names if PI_BUGS.is_dir()] + [(n, LEARN_AT[n]) for n in names if n in LEARN_AT]


def breaks(recording: str) -> list[tuple[float, float]]:
    return load_ad_breaks(RECORDINGS / f"{recording}.labels.csv")


def _stretches(kind: str, recording: str) -> list[dict]:
    rows = tomllib.loads((REAL / "moments.toml").read_text())[kind]
    return [row | {"start": parse_time(row["start"]), "end": parse_time(row["end"])}
            for row in rows if row["recording"] == recording]


def moments(recording: str) -> list[dict]:
    return _stretches("moment", recording)


def ignored(recording: str) -> list[tuple[float, float]]:
    return [(row["start"], row["end"]) for row in _stretches("ignore", recording)]


def held_out_weights(recording: str) -> Path:
    return REAL / f"{recording}.npy"


def sport_for(recording: str) -> SportProfile:
    """Football with picture weights that were trained without this recording."""
    sport, weights = load_sport("football"), held_out_weights(recording)
    return replace(sport, picture=np.load(weights)) if weights.exists() else sport


def _cache_path(recording: str, bugs: str) -> Path:
    package = Path(admuter.__file__).parent
    files = [package / f"{name}.py" for name in DETECTION_CODE] + [package / "sports" / "football.toml"]
    if bugs == PI:
        files += sorted(PI_BUGS.glob("*.json")) + sorted(PI_BUGS.glob("*.npz"))
    digest = hashlib.sha256(sport_for(recording).picture.tobytes())
    for file in files:
        digest.update(file.read_bytes())
    digest.update(str((RECORDINGS / f"{recording}.mkv").stat().st_size).encode())
    return RECORDINGS / f"{recording}.{bugs.replace(':', '')}.{digest.hexdigest()[:12]}.signals.csv"


def _analyze(recording: str, bugs: str) -> None:
    video = RECORDINGS / f"{recording}.mkv"
    with tempfile.TemporaryDirectory() as folder:
        library = BugLibrary(PI_BUGS if bugs == PI else Path(folder))
        if bugs != PI:
            for overlay in learn_bug_from_video(video, parse_time(bugs), 30, "learned"):
                library.add(overlay)
        signals = compute_signals(video, sport_for(recording), library, SAMPLE_FPS, REFIND_MINUTES)
    path = _cache_path(recording, bugs)
    for old in RECORDINGS.glob(f"{recording}.{bugs.replace(':', '')}.*.signals.csv"):
        old.unlink()
    save_signals(path, signals)


@cache
def analyze_changed() -> None:
    """Analyzes every recording whose cached signals came from other detection code."""
    stale = [case for case in cases() if not _cache_path(*case).exists()]
    if stale:
        with ProcessPoolExecutor() as pool:
            list(pool.map(_analyze, *zip(*stale)))


@cache
def signals(recording: str, bugs: str) -> list[Signals]:
    analyze_changed()
    return load_signals(_cache_path(recording, bugs))
