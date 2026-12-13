import cv2

from admuter.cli import main
from synthetic import TRUE_CORNERS, ad_screen, film, game_screen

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
