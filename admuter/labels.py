import csv
import json
from pathlib import Path


def parse_time(text: str) -> float:
    text = text.strip()
    if not text:
        raise ValueError("empty time")
    parts = text.split(":")
    if len(parts) > 3:
        raise ValueError(f"Bad time '{text}', use seconds, m:ss or h:mm:ss")
    seconds = 0.0
    for part in parts:
        seconds = seconds * 60 + float(part)
    return seconds


def format_time(seconds: float) -> str:
    seconds = max(0, int(round(seconds)))
    h, rest = divmod(seconds, 3600)
    m, s = divmod(rest, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


AD_EVENTS = ("ad_start", "game_back")
MINOR_EVENTS = ("minor_start", "minor_end")
HALFTIME_EVENTS = ("halftime_start", "halftime_end")
SKIPPED_EVENTS = ("skip_start", "skip_end")
VERIFIED_EVENT = "verified"
NETWORK_EVENT = "network:"
NETWORKS = {"cbs": "CBS", "espn": "ESPN", "fox": "Fox", "nbc": "NBC", "abc": "ABC", "nflnetwork": "NFL Network", "prime": "Prime Video"}

CornerFix = tuple[float, list[list[float]] | None]


def load_ad_breaks(path: Path, duration: float | None = None) -> list[tuple[float, float]]:
    """Reads the time,event rows written by the record page and the label editor."""
    return _load_stretches(path, AD_EVENTS, duration)


def load_minor_game(path: Path, duration: float | None = None) -> list[tuple[float, float]]:
    """Game of low importance, where either decision is fine."""
    return _load_stretches(path, MINOR_EVENTS, duration)


def load_halftime(path: Path, duration: float | None = None) -> list[tuple[float, float]]:
    """The halftime show, marked to try handling it later; for now nothing trains or scores on it."""
    return _load_stretches(path, HALFTIME_EVENTS, duration)


def load_skipped(path: Path, duration: float | None = None) -> list[tuple[float, float]]:
    """Footage that isn't the usual feed, like a channel change or fast forwarding; its frames are never read."""
    return _load_stretches(path, SKIPPED_EVENTS, duration)


def load_ignored(path: Path, duration: float | None = None) -> list[tuple[float, float]]:
    """Stretches that neither training nor scoring use: low-importance game, the halftime show and skipped footage."""
    return sorted(load_minor_game(path, duration) + load_halftime(path, duration) + load_skipped(path, duration))


def _load_stretches(path: Path, events: tuple[str, str], duration: float | None) -> list[tuple[float, float]]:
    end_of_video = duration if duration is not None else float("inf")
    stretches: list[tuple[float, float]] = []
    start = None
    with path.open(newline="") as handle:
        for row in csv.DictReader(handle):
            t = parse_time(row["time"])
            if row["event"] == events[0] and start is None:
                start = t
            elif row["event"] == events[1] and start is not None:
                stretches.append((start, t))
                start = None
    if start is not None:
        stretches.append((start, end_of_video))
    return sorted((s, min(end_of_video, e)) for s, e in stretches if s < end_of_video)


def is_verified(path: Path) -> bool:
    """Whether Chris has checked every mark in the label editor; a verified row at 0:00.0 says so."""
    with path.open(newline="") as handle:
        return any(row["event"] == VERIFIED_EVENT for row in csv.DictReader(handle))


def load_network(path: Path) -> str | None:
    """The network a recording is marked as, a key of NETWORKS."""
    with path.open(newline="") as handle:
        return next((row["event"].removeprefix(NETWORK_EVENT) for row in csv.DictReader(handle)
                     if row["event"].startswith(NETWORK_EVENT)), None)


def network_of(group: str) -> str | None:
    """The network in a score bug group's name: "fox" for "altfox"."""
    return next((network for network in NETWORKS if network in group), None)


def load_corner_fixes(path: Path) -> list[CornerFix]:
    """TV corners set by hand from each time on; None there goes back to finding the TV automatically."""
    if not path.exists():
        return []
    return sorted(((fix["at"], fix["corners"]) for fix in json.loads(path.read_text())), key=lambda fix: fix[0])


def save_corner_fixes(path: Path, fixes: list[CornerFix]) -> None:
    if not fixes:
        path.unlink(missing_ok=True)
        return
    ordered = sorted(fixes, key=lambda fix: fix[0])
    rows = [json.dumps({"at": round(at, 1), "corners": corners}) for at, corners in ordered]
    path.write_text("[\n" + ",\n".join(rows) + "\n]\n")


def in_break(t: float, breaks: list[tuple[float, float]]) -> bool:
    return any(s <= t < e for s, e in breaks)


def clock(seconds: float) -> str:
    m, s = divmod(max(0.0, seconds), 60)
    return f"{int(m)}:{s:04.1f}"


def save_labels(path: Path, breaks: list[tuple[float, float]], minor: list[tuple[float, float]],
                halftime: list[tuple[float, float]], skipped: list[tuple[float, float]], verified: bool,
                network: str | None) -> None:
    """Writes time,event rows like the record page."""
    kinds = ((breaks, AD_EVENTS), (minor, MINOR_EVENTS), (halftime, HALFTIME_EVENTS), (skipped, SKIPPED_EVENTS))
    rows = [(t, event) for stretches, events in kinds
            for stretch in stretches for t, event in zip(stretch, events)]
    rows.sort(key=lambda row: row[0])
    if network:
        rows.insert(0, (0.0, f"{NETWORK_EVENT}{network}"))
    if verified:
        rows.insert(0, (0.0, VERIFIED_EVENT))
    path.write_text("".join(f"{line}\n" for line in ["time,event", *(f"{clock(t)},{event}" for t, event in rows)]))


class EventLog:
    def __init__(self, path: Path):
        self.path = path
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("time,event\n")

    def add(self, seconds: float, event: str) -> None:
        with self.path.open("a") as handle:
            handle.write(f"{clock(seconds)},{event}\n")
