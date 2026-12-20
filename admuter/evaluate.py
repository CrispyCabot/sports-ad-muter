import csv
from collections.abc import Iterator, Sequence
from dataclasses import asdict, dataclass, fields
from pathlib import Path

import cv2
import numpy as np

from .camera import video_frames
from .decider import AD, PICTURE_CAP, Decider
from .detector import Detector, Signals
from .labels import CornerFix, format_time, in_break
from .learner import OverlayLearner
from .scorebug import SHOWS, BugLibrary, BugTemplate
from .screen import FIND_FRAMES, SETTLE_LOOKS, ScreenTracker, warp
from .sports import SportProfile

LABEL_SLACK = 1.0
TRAINING_FPS = 3.0
TRAINING_REFIND_MINUTES = 5.0


def find_corners_in_video(video: Path, at: float, sample_fps: float) -> np.ndarray | None:
    tracker = ScreenTracker(refind_seconds=float("inf"))
    seconds = (SETTLE_LOOKS + 1) * FIND_FRAMES / sample_fps
    for t, frame in video_frames(video, sample_fps, start=at, end=at + seconds):
        tracker.update(frame, t)
    return tracker.corners


def learn_bug_from_video(video: Path, start: float, seconds: float, name: str, sample_fps: float = 2.0,
                         corners: np.ndarray | None = None) -> list[BugTemplate]:
    corners = corners if corners is not None else find_corners_in_video(video, start, sample_fps)
    if corners is None:
        raise RuntimeError(f"Could not find the TV in {video.name} at {format_time(start)}")
    learner = OverlayLearner(name, window=seconds)
    for t, frame in video_frames(video, sample_fps, start=start):
        if learner.add(warp(frame, corners), t):
            break
    return learner.overlays


def tv_frames(video: Path, sample_fps: float, refind_minutes: float, corners: np.ndarray | None = None,
              skipped: Sequence[tuple[float, float]] = (),
              fixes: Sequence[CornerFix] = ()) -> Iterator[tuple[float, np.ndarray | None, np.ndarray]]:
    """Frames in the skipped stretches never reach the screen tracker, as if they had never been recorded.
    From each corner fix on, the tracker follows the hand-set corners, or finds the TV again when there are none."""
    tracker = ScreenTracker(refind_minutes * 60)
    pending = list(fixes)
    for t, frame in video_frames(video, sample_fps):
        if in_break(t, skipped):
            continue
        while pending and pending[0][0] <= t:
            _, fixed = pending.pop(0)
            if fixed is None:
                tracker.reset()
            else:
                tracker.pin(np.array(fixed, dtype=np.float32))
        yield t, corners if corners is not None else tracker.update(frame, t), frame


def compute_signals(video: Path, sport: SportProfile, library: BugLibrary, sample_fps: float,
                    refind_minutes: float, corners: np.ndarray | None = None, progress=None,
                    skipped: Sequence[tuple[float, float]] = (), fixes: Sequence[CornerFix] = ()) -> list[Signals]:
    detector = Detector(sport, library)
    signals = []
    for t, found, frame in tv_frames(video, sample_fps, refind_minutes, corners, skipped, fixes):
        if found is None:
            continue
        signals.append(detector.analyze(warp(frame, found), t))
        if progress and len(signals) % 300 == 0:
            progress(t)
    return signals


def save_signals(path: Path, signals: list[Signals]) -> None:
    names = [f.name for f in fields(Signals)]
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=names)
        writer.writeheader()
        for s in signals:
            writer.writerow(asdict(s))


def load_signals(path: Path) -> list[Signals]:
    with path.open(newline="") as handle:
        return [
            Signals(t=float(r["t"]), bug_score=float(r["bug_score"]), bug_name=r["bug_name"],
                    field_share=float(r["field_share"]), lines=int(r["lines"]), brightness=float(r["brightness"]),
                    field_learned=r["field_learned"] == "True",
                    picture=float(r["picture"]) if r["picture"] else None,
                    logo_score=float(r["logo_score"]), shot_seconds=float(r["shot_seconds"]))
            for r in csv.DictReader(handle)
        ]


def decide(signals: list[Signals], sport: SportProfile, preset: str) -> list[str]:
    decider = Decider(sport, preset)
    return [decider.update(s) for s in signals]


@dataclass
class Report:
    preset: str
    ad_seconds: float
    ad_muted_seconds: float
    false_mute_seconds: float
    wrong_mutes: list[float]
    wrong_unmutes: list[float]
    mute_delays: list[float | None]
    unmute_delays: list[float | None]

    @property
    def ad_muted_share(self) -> float:
        return 100 * self.ad_muted_seconds / self.ad_seconds

    def row(self) -> list[str]:
        caught = [d for d in self.mute_delays if d is not None]
        return [
            self.preset, f"{self.ad_muted_share:.0f}%", format_time(self.false_mute_seconds),
            str(len(self.wrong_mutes)), str(len(self.wrong_unmutes)), f"{len(caught)}/{len(self.mute_delays)}",
            _average(self.mute_delays), _average(self.unmute_delays),
        ]


def _average(delays: list[float | None]) -> str:
    known = [d for d in delays if d is not None]
    return f"{sum(known) / len(known):.1f}s" if known else "-"


HEADERS = ["preset", "ad time muted", "game time muted", "wrong mutes", "wrong unmutes", "breaks caught",
           "mute delay", "unmute delay"]


def score(signals: list[Signals], states: list[str], breaks: list[tuple[float, float]], preset: str,
          minor: Sequence[tuple[float, float]] = (), skipped: Sequence[tuple[float, float]] = ()) -> Report:
    """Muting during the ignored stretches (low-importance game, the halftime show, skipped footage) counts neither
    for nor against it. Skipped footage has no signals, so the time up to the next signal stops where it starts."""
    times = [s.t for s in signals]
    ad_seconds = ad_muted = false_mute = 0.0
    for t, after, state in zip(times, times[1:], states):
        dt = min([after, *(start for start, _ in skipped if t < start < after)]) - t
        if in_break(t, breaks):
            ad_seconds += dt
            ad_muted += dt if state == AD else 0
        elif state == AD and not in_break(t, minor):
            false_mute += dt

    switches = [(t, state) for t, before, state in zip(times[1:], states, states[1:]) if state != before]
    # A switch just before the mark is the mark being a little late, not a mistake.
    mute_ok = [*((start - LABEL_SLACK, end) for start, end in breaks), *minor]
    unmute_wrong = [(start, end - LABEL_SLACK) for start, end in breaks]
    wrong_mutes = [t for t, state in switches if state == AD and not in_break(t, mute_ok)]
    wrong_unmutes = [t for t, state in switches if state != AD and in_break(t, unmute_wrong)]

    mute_delays, unmute_delays = [], []
    for start, end in breaks:
        muted_at = next((t for t, state in zip(times, states) if start <= t < end and state == AD), None)
        back_at = next((t for t, state in zip(times, states) if t >= end and state != AD), None)
        back_due = next((e for s, e in minor if s - LABEL_SLACK <= end < e), end)
        mute_delays.append(None if muted_at is None else muted_at - start)
        unmute_delays.append(None if muted_at is None or back_at is None else max(0.0, back_at - back_due))
    return Report(preset, ad_seconds, ad_muted, false_mute, wrong_mutes, wrong_unmutes, mute_delays, unmute_delays)


def write_timeline_csv(path: Path, signals: list[Signals], results: dict[str, list[str]], breaks) -> None:
    with path.open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["time", "truth"] + [f.name for f in fields(Signals)] + list(results))
        for i, s in enumerate(signals):
            truth = "ad" if in_break(s.t, breaks) else "game" if breaks else ""
            writer.writerow([format_time(s.t), truth] + list(asdict(s).values()) + [results[p][i] for p in results])


def draw_timeline(path: Path, signals: list[Signals], results: dict[str, list[str]], breaks, sport: SportProfile) -> None:
    width, row_h, chart_h, pad = 1600, 26, 90, 150
    rows = (["truth"] if breaks else []) + list(results)
    height = pad // 3 + row_h * len(rows) + 3 * (chart_h + 20) + 40
    img = np.full((height, width + pad, 3), 255, np.uint8)
    end = signals[-1].t if signals else 1.0
    x_of = lambda t: pad + int(t / max(end, 1e-6) * (width - 10))
    font = cv2.FONT_HERSHEY_SIMPLEX
    y = pad // 3
    for name in rows:
        cv2.putText(img, name, (8, y + 18), font, 0.55, (0, 0, 0), 1)
        cv2.rectangle(img, (pad, y), (pad + width - 10, y + row_h - 6), (200, 230, 200), -1)
        if name == "truth":
            spans = breaks
        else:
            spans, start = [], None
            for s, st in zip(signals, results[name]):
                if st == AD and start is None:
                    start = s.t
                elif st != AD and start is not None:
                    spans.append((start, s.t))
                    start = None
            if start is not None:
                spans.append((start, end))
        for a, b in spans:
            cv2.rectangle(img, (x_of(a), y), (max(x_of(b), x_of(a) + 1), y + row_h - 6), (60, 60, 220), -1)
        y += row_h
    for label, values, line in (
        ("score bug", [s.bug_score for s in signals], SHOWS),
        ("picture", [0.5 + (s.picture or 0) / (2 * PICTURE_CAP) for s in signals], 0.5),
        ("field share", [s.field_share for s in signals], sport.field.min_share),
    ):
        y += 20
        cv2.putText(img, label, (8, y + chart_h // 2), font, 0.55, (0, 0, 0), 1)
        cv2.rectangle(img, (pad, y), (pad + width - 10, y + chart_h), (235, 235, 235), -1)
        ly = y + chart_h - int(line * chart_h)
        cv2.line(img, (pad, ly), (pad + width - 10, ly), (0, 150, 255), 1)
        pts = np.array([[x_of(s.t), y + chart_h - int(min(1, max(0, v)) * chart_h)] for s, v in zip(signals, values)], np.int32)
        if len(pts) > 1:
            cv2.polylines(img, [pts.reshape(-1, 1, 2)], False, (90, 40, 0), 1)
        y += chart_h
    for minute in range(0, int(end // 60) + 1, max(1, int(end // 60) // 12)):
        x = x_of(minute * 60)
        cv2.putText(img, format_time(minute * 60), (x - 15, height - 12), font, 0.45, (80, 80, 80), 1)
    cv2.imwrite(str(path), img)
