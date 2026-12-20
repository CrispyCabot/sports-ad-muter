import hashlib
import shutil
import tempfile
import tomllib
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from functools import cache
from pathlib import Path

import numpy as np

import admuter
from admuter.detector import Signals
from admuter.evaluate import (TRAINING_FPS, TRAINING_REFIND_MINUTES, compute_signals, learn_bug_from_video, load_signals,
                              save_signals)
from admuter.groups import group_of
from admuter.labels import CornerFix, load_ad_breaks, load_corner_fixes, load_ignored, load_skipped, parse_time
from admuter.scorebug import BugLibrary
from admuter.sports import SportProfile, load_sport

DATA = Path.home() / "admuter-data"
RECORDINGS = DATA / "recordings"
REAL = Path(__file__).parent / "real"
PI_BUGS = REAL / "scorebugs" / "football"
PI = "pi"
OTHER_GAMES = "other-games"
LEARNED_FROM = tomllib.loads((REAL / "learned-from.toml").read_text())
LEARN_AT = tomllib.loads((REAL / "learn-at.toml").read_text())
SAMPLE_FPS = TRAINING_FPS
REFIND_MINUTES = TRAINING_REFIND_MINUTES
DETECTION_CODE = ["camera", "detector", "evaluate", "field", "follow", "groups", "learner", "logos", "picture", "scorebug", "screen", "shots"]


def labeled_recordings() -> list[str]:
    return sorted(v.stem for v in RECORDINGS.glob("*.mkv") if v.with_suffix(".labels.csv").exists())


def cases() -> list[tuple[str, str]]:
    """Each recording with the Pi's score bugs, with only the score bugs and logos of other games (as on a new game),
    and with a score bug learned from the recording itself."""
    names = labeled_recordings()
    return [(n, bugs) for bugs in (PI, OTHER_GAMES) for n in names] + [(n, LEARN_AT[n]) for n in names if n in LEARN_AT]


def breaks(recording: str) -> list[tuple[float, float]]:
    return load_ad_breaks(RECORDINGS / f"{recording}.labels.csv")


def ignored(recording: str) -> list[tuple[float, float]]:
    return load_ignored(RECORDINGS / f"{recording}.labels.csv")


def skipped(recording: str) -> list[tuple[float, float]]:
    return load_skipped(RECORDINGS / f"{recording}.labels.csv")


def corner_fixes(recording: str) -> list[CornerFix]:
    return load_corner_fixes(RECORDINGS / f"{recording}.corners.json")


def moments(recording: str) -> list[dict]:
    rows = tomllib.loads((REAL / "moments.toml").read_text())["moment"]
    return [row | {"start": parse_time(row["start"]), "end": parse_time(row["end"])}
            for row in rows if row["recording"] == recording]


def held_out_weights(recording: str) -> Path:
    return REAL / f"{recording}.npy"


def sport_for(recording: str) -> SportProfile:
    """Football with picture weights that were trained without this recording."""
    sport, weights = load_sport("football"), held_out_weights(recording)
    return replace(sport, picture=np.load(weights)) if weights.exists() else sport


def _saved_overlays(recording: str, bugs: str) -> dict[str, Path]:
    """The saved files that a case starts with, by their place in the score bug folder."""
    if bugs not in (PI, OTHER_GAMES):
        return {}
    overlays = {file.name: file for file in sorted(PI_BUGS.iterdir()) if file.suffix in (".json", ".npz")}
    if bugs == PI:
        return overlays
    own = {name for name, games in LEARNED_FROM.items() if recording in games}
    logos = {f"logos/{group_of(file.stem)}.npz": file for file in sorted(PI_BUGS.glob("logos/*.npz")) if file.stem not in own}
    return {place: file for place, file in overlays.items() if file.stem not in own} | logos


def _cache_path(recording: str, bugs: str) -> Path:
    package = Path(admuter.__file__).parent
    files = [package / f"{name}.py" for name in DETECTION_CODE] + [package / "sports" / "football.toml"]
    files += _saved_overlays(recording, bugs).values()
    digest = hashlib.sha256(sport_for(recording).picture.tobytes())
    for file in files:
        digest.update(file.read_bytes())
    digest.update(str((RECORDINGS / f"{recording}.mkv").stat().st_size).encode())
    digest.update(str((skipped(recording), corner_fixes(recording))).encode())
    return RECORDINGS / f"{recording}.{bugs.replace(':', '')}.{digest.hexdigest()[:12]}.signals.csv"


def _analyze(recording: str, bugs: str) -> None:
    video = RECORDINGS / f"{recording}.mkv"
    with tempfile.TemporaryDirectory() as folder:
        (Path(folder) / "logos").mkdir()
        for place, file in _saved_overlays(recording, bugs).items():
            shutil.copy(file, Path(folder) / place)
        library = BugLibrary(Path(folder))
        if bugs not in (PI, OTHER_GAMES):
            for overlay in learn_bug_from_video(video, parse_time(bugs), 30, "learned"):
                library.add(overlay)
        signals = compute_signals(video, sport_for(recording), library, SAMPLE_FPS, REFIND_MINUTES,
                                  skipped=skipped(recording), fixes=corner_fixes(recording))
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
