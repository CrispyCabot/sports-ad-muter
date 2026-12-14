import csv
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


def load_ad_breaks(path: Path, offset: float = 0.0, duration: float | None = None) -> list[tuple[float, float]]:
    """Reads ad breaks as start,end rows, or as time,event rows written by the record page."""
    return _load_stretches(path, AD_EVENTS, offset, duration)


def load_minor_game(path: Path, offset: float = 0.0, duration: float | None = None) -> list[tuple[float, float]]:
    """Game of low importance, where either decision is fine. Only time,event rows can hold it."""
    return _load_stretches(path, MINOR_EVENTS, offset, duration)


def _load_stretches(path: Path, events: tuple[str, str], offset: float, duration: float | None) -> list[tuple[float, float]]:
    rows = []
    with path.open(newline="") as handle:
        for row in csv.reader(line for line in handle if line.strip() and not line.lstrip().startswith("#")):
            rows.append([cell.strip() for cell in row])
    if rows and not _is_time(rows[0][0]):
        header, rows = [c.lower() for c in rows[0]], rows[1:]
    else:
        header = ["start", "end"]
    end_of_video = duration if duration is not None else float("inf")

    stretches: list[tuple[float, float]] = []
    if "event" in header:
        t_col, e_col = header.index("time"), header.index("event")
        start = None
        for row in rows:
            t, event = parse_time(row[t_col]), row[e_col].lower()
            if event == events[0] and start is None:
                start = t
            elif event == events[1] and start is not None:
                stretches.append((start, t))
                start = None
        if start is not None:
            stretches.append((start, end_of_video + offset))
    elif events == AD_EVENTS:
        s_col, e_col = header.index("start"), header.index("end")
        for row in rows:
            end = row[e_col] if len(row) > e_col else ""
            stretches.append((parse_time(row[s_col]), parse_time(end) if end else end_of_video + offset))

    shifted = [(s - offset, e - offset) for s, e in stretches]
    clipped = [(max(0.0, s), min(end_of_video, e)) for s, e in shifted if e > 0 and s < end_of_video]
    return sorted(clipped)


def _is_time(text: str) -> bool:
    try:
        parse_time(text)
        return True
    except ValueError:
        return False


def in_break(t: float, breaks: list[tuple[float, float]]) -> bool:
    return any(s <= t < e for s, e in breaks)


def clock(seconds: float) -> str:
    m, s = divmod(max(0.0, seconds), 60)
    return f"{int(m)}:{s:04.1f}"


def save_labels(path: Path, breaks: list[tuple[float, float]], minor: list[tuple[float, float]]) -> None:
    """Writes time,event rows like the record page."""
    rows = [(t, event) for stretches, events in ((breaks, AD_EVENTS), (minor, MINOR_EVENTS))
            for stretch in stretches for t, event in zip(stretch, events)]
    rows.sort(key=lambda row: row[0])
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
