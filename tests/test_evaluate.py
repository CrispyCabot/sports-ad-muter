from pathlib import Path

import cv2
import numpy as np

from admuter.cli import main
from admuter.decider import AD, GAME
from admuter.detector import Signals
from admuter.evaluate import learn_bug_from_video, score, tv_frames
from synthetic import TRUE_CORNERS, ad_screen, corner_logo, film, game_screen

FPS = 10


def make_video(path, breaks, seconds):
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), FPS, (640, 360))
    for i in range(seconds * FPS):
        t = i / FPS
        screen = ad_screen(t) if any(s <= t < e for s, e in breaks) else game_screen(t)
        writer.write(film(screen, size=(640, 360), corners=TRUE_CORNERS / 2, seed=i))
    writer.release()


def test_evaluate_end_to_end(tmp_path, capsys):
    video = tmp_path / "clip.avi"
    make_video(video, [(40, 65)], 90)
    (tmp_path / "clip.labels.csv").write_text("time,event\n0:40.0,ad_start\n1:05.0,game_back\n")
    main(["--data", str(tmp_path / "data"), "evaluate", str(video), "--learn-bug-at", "0:05", "--preset", "balanced"])
    out = capsys.readouterr().out
    assert "Ad breaks marked: 1" in out
    row = next(line for line in out.splitlines() if line.startswith("balanced"))
    assert "1/1" in row
    assert (tmp_path / "clip.timeline.png").exists()
    assert (tmp_path / "data" / "scorebugs" / "football").is_dir()


def test_learning_finishes_when_the_video_seek_lands_late(monkeypatch):
    def promo_game(t):
        screen = corner_logo(game_screen(t))
        screen[290:345, 90:290] = screen[200:255, 90:290]
        cv2.putText(screen, "SATURDAY", (250, 180), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 3)
        return screen

    def late_frames(video, sample_fps, start, end=float("inf")):
        for t in np.arange(start + 1.5, start + 130, 0.5):
            if t > end:
                return
            yield t, film(promo_game(t) if t < start + 40 else corner_logo(game_screen(t)))

    monkeypatch.setattr("admuter.evaluate.video_frames", late_frames)
    overlays = learn_bug_from_video(Path("clip.mkv"), 10, 30, "cbs", corners=TRUE_CORNERS)
    assert len(overlays) == 1
    assert overlays[0].box[1] > 270


def scored(switches, breaks, seconds=100, minor=(), skipped=()):
    """Scores a run that flips state at each of the given times, starting in the game."""
    times = [i / 4 for i in range(seconds * 4) if not any(s <= i / 4 < e for s, e in skipped)]
    signals = [Signals(t, 0, "", 0, 0, 100) for t in times]
    states = [AD if sum(s <= t for s in switches) % 2 else GAME for t in times]
    return score(signals, states, breaks, "balanced", [*minor, *skipped], skipped)


def test_score_counts_a_mute_well_before_the_break_as_wrong():
    assert scored([30, 62], [(40, 60)]).wrong_mutes == [30]
    assert scored([39.5, 62], [(40, 60)]).wrong_mutes == []


def test_score_counts_an_unmute_inside_the_break_as_wrong():
    report = scored([42, 50, 52, 61], [(40, 60)])
    assert report.wrong_unmutes == [50]
    assert report.mute_delays == [2] and report.unmute_delays == [1]


def test_score_leaves_out_minor_game():
    report = scored([10, 20, 41, 60], [(40, 60)], minor=[(5, 25)])
    assert report.wrong_mutes == [] and report.false_mute_seconds == 0


def test_unmute_delay_counts_from_the_end_of_minor_game_after_a_break():
    assert scored([41, 66], [(40, 60)], minor=[(60, 65)]).unmute_delays == [1]
    assert scored([41, 63], [(40, 60)], minor=[(60, 65)]).unmute_delays == [0]


def test_skipped_footage_counts_no_time():
    report = scored([10, 20, 41, 60], [(40, 60)], skipped=[(10, 30), (45, 50)])
    assert report.wrong_mutes == [] and report.false_mute_seconds == 0
    assert report.ad_seconds == 15 and report.ad_muted_seconds == 14


def test_skipped_frames_never_reach_the_screen_tracker(monkeypatch):
    seen = []

    class Tracker:
        def __init__(self, refind_seconds):
            pass

        def update(self, frame, t):
            seen.append(t)

    monkeypatch.setattr("admuter.evaluate.video_frames", lambda video, fps: ((t, None) for t in range(10)))
    monkeypatch.setattr("admuter.evaluate.ScreenTracker", Tracker)
    kept = [t for t, _, _ in tv_frames(Path("clip.mkv"), 1, 5, skipped=[(2, 5), (8, 20)])]
    assert kept == seen == [0, 1, 5, 6, 7]


def test_corner_fixes_pin_the_tracker_and_hand_back_to_finding(monkeypatch):
    calls = []

    class Tracker:
        def __init__(self, refind_seconds):
            pass

        def pin(self, corners):
            calls.append(("pin", corners.tolist()))

        def reset(self):
            calls.append(("reset",))

        def update(self, frame, t):
            return None

    monkeypatch.setattr("admuter.evaluate.video_frames", lambda video, fps: ((t, None) for t in range(10)))
    monkeypatch.setattr("admuter.evaluate.ScreenTracker", Tracker)
    corners = [[1, 2], [3, 4], [5, 6], [7, 8]]
    list(tv_frames(Path("clip.mkv"), 1, 5, fixes=[(2.5, corners), (6, None)]))
    assert calls == [("pin", corners), ("reset",)]
