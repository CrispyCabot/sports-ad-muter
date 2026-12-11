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


def load_ad_breaks(path: Path, offset: float = 0.0, duration: float | None = None) -> list[tuple[float, float]]:
    """Reads ad breaks as start,end rows, or as time,event rows written by the record page."""
    rows = []
    with path.open(newline="") as handle:
        for row in csv.reader(line for line in handle if line.strip() and not line.lstrip().startswith("#")):
            rows.append([cell.strip() for cell in row])
    if rows and not _is_time(rows[0][0]):
        header, rows = [c.lower() for c in rows[0]], rows[1:]
    else:
        header = ["start", "end"]
    end_of_video = duration if duration is not None else float("inf")

    breaks: list[tuple[float, float]] = []
    if "event" in header:
        t_col, e_col = header.index("time"), header.index("event")
        start = None
        for row in rows:
            t, event = parse_time(row[t_col]), row[e_col].lower()
            if event == "ad_start" and start is None:
                start = t
            elif event == "game_back" and start is not None:
                breaks.append((start, t))
                start = None
        if start is not None:
            breaks.append((start, end_of_video + offset))
    else:
        s_col, e_col = header.index("start"), header.index("end")
        for row in rows:
            end = row[e_col] if len(row) > e_col else ""
            breaks.append((parse_time(row[s_col]), parse_time(end) if end else end_of_video + offset))

    shifted = [(s - offset, e - offset) for s, e in breaks]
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


class EventLog:
    def __init__(self, path: Path):
        self.path = path
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("time,event\n")

    def add(self, seconds: float, event: str) -> None:
        with self.path.open("a") as handle:
            m, s = divmod(max(0.0, seconds), 60)
            handle.write(f"{int(m)}:{s:04.1f},{event}\n")
