from pathlib import Path

import cv2
import numpy as np

from admuter.cli import main
from admuter.decider import AD, GAME
from admuter.detector import Signals
from admuter.evaluate import learn_bug_from_video, score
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


def test_export_parts_evaluate_with_their_offset(tmp_path, capsys):
    video = tmp_path / "clip.avi"
    make_video(video, [(40, 65)], 90)
    (tmp_path / "clip.labels.csv").write_text("time,event\n0:40.0,ad_start\n1:05.0,game_back\n")
    main(["--data", str(tmp_path / "data"), "export", str(video), "--part-mb", "1"])
    folder = tmp_path / "clip-tv"
    parts = sorted(folder.glob("clip-tv-*.mkv"))
    assert len(parts) > 1 and all(p.stat().st_size < 1_000_000 for p in parts)
    assert (folder / "clip.labels.csv").exists() and (folder / "clip-camera.jpg").exists()
    second = parts[1]
    main(["--data", str(tmp_path / "data"), "evaluate", str(second), "--learn-bug-at", "0:01", "--preset", "balanced"])
    out = capsys.readouterr().out
    assert "TV-only export" in out and "Ad breaks marked: 1" in out, out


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
    assert len(overlays) == 2
    assert all(o.box[1] < 60 or o.box[1] > 270 for o in overlays)


def scored(switches, breaks, seconds=100, minor=()):
    """Scores a run that flips state at each of the given times, starting in the game."""
    times = [i / 4 for i in range(seconds * 4)]
    signals = [Signals(t, 0, "", 0, 0, 100) for t in times]
    states = [AD if sum(s <= t for s in switches) % 2 else GAME for t in times]
    return score(signals, states, breaks, "balanced", minor)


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
