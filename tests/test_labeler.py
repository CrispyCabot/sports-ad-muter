import json
import time
import tomllib
from fractions import Fraction

import av
import numpy as np

from admuter.labeler import Labeler, create_labeler_app
from admuter.labels import load_ad_breaks, load_ignored, load_minor_game, load_skipped


def write_recording(path, seconds=4, fps=10, first_ms=5000):
    with av.open(str(path), "w") as out:
        stream = out.add_stream("libx264", rate=fps, options={"bf": "0"})
        stream.codec_context.width, stream.codec_context.height, stream.codec_context.pix_fmt = 160, 96, "yuv420p"
        stream.codec_context.time_base = Fraction(1, 1000)
        for i in range(seconds * fps):
            frame = av.VideoFrame.from_ndarray(np.full((96, 160, 3), i * 3 % 255, np.uint8), format="rgb24")
            frame.pts, frame.time_base = first_ms + i * 1000 // fps, Fraction(1, 1000)
            out.mux(stream.encode(frame))
        out.mux(stream.encode(None))


def test_preview_starts_at_zero_and_labels_round_trip(tmp_path):
    write_recording(tmp_path / "clip-a.mkv")
    (tmp_path / "clip-a.labels.csv").write_text("time,event\n0:01.0,ad_start\n0:02.0,game_back\n")
    write_recording(tmp_path / "clip-b.mkv")
    client = create_labeler_app(Labeler(tmp_path)).test_client()

    videos = client.get("/api/videos").get_json()
    assert [(v["name"], v["ad_breaks"], v["verified"]) for v in videos] == [("clip-a", 1, False), ("clip-b", 0, False)]

    loaded = client.get("/api/labels/clip-a").get_json()
    assert loaded["breaks"] == [[1.0, 2.0]]
    assert 3.8 <= loaded["duration"] <= 4.1
    with av.open(str(tmp_path / ".label-previews" / "clip-a.mp4")) as preview:
        assert next(preview.demux(preview.streams.video[0])).pts == 0

    saved = client.put("/api/labels/clip-a", json={"breaks": [[2.5, 3.0], [0.5, 1.5]], "minor": [[1.5, 2.0]], "halftime": [[3.0, 3.5]], "skipped": [[3.5, 3.8]], "verified": False, "network": "cbs"}).get_json()
    assert saved["breaks"] == [[0.5, 1.5], [2.5, 3.0]] and saved["minor"] == [[1.5, 2.0]] and saved["halftime"] == [[3.0, 3.5]]
    assert saved["skipped"] == [[3.5, 3.8]]
    assert loaded["network"] is None and saved["network"] == "cbs"
    assert load_ignored(tmp_path / "clip-a.labels.csv") == [(1.5, 2.0), (3.0, 3.5), (3.5, 3.8)]
    assert load_skipped(tmp_path / "clip-a.labels.csv") == [(3.5, 3.8)]
    assert load_minor_game(tmp_path / "clip-a.labels.csv") == [(1.5, 2.0)]
    assert load_ad_breaks(tmp_path / "clip-a.labels.orig.csv") == [(1.0, 2.0)]
    assert not client.get("/api/videos").get_json()[0]["verified"]
    verified = client.put("/api/labels/clip-a", json={"breaks": [[0.5, 1.5]], "minor": [], "halftime": [], "skipped": [], "verified": True, "network": "fox"}).get_json()
    assert verified["network"] == "fox" and client.get("/api/videos").get_json()[0]["network"] == "fox"
    assert verified["verified"] and verified["breaks"] == [[0.5, 1.5]]
    assert client.get("/api/videos").get_json()[0]["verified"]
    client.put("/api/labels/clip-a", json={"breaks": [], "minor": [], "halftime": [], "skipped": [], "verified": False, "network": None})
    assert load_ad_breaks(tmp_path / "clip-a.labels.orig.csv") == [(1.0, 2.0)]

    response = client.get("/video/clip-a", headers={"Range": "bytes=0-99"})
    assert response.status_code == 206 and len(response.data) == 100
    assert client.get("/api/labels/nope").status_code == 400


def test_deleting_a_recording_takes_it_out_of_the_tests_and_backups(tmp_path):
    folder, repo = tmp_path / "recordings", tmp_path / "repo"
    folder.mkdir()
    for name in ("clip-a", "clip-b"):
        write_recording(folder / f"{name}.mkv")
        (folder / f"{name}.labels.csv").write_text("time,event\n")
    (folder / "clip-a.abc123.features.npz").write_bytes(b"f")
    labels, real = repo / "data" / "labels", repo / "tests" / "real"
    labels.mkdir(parents=True)
    real.mkdir(parents=True)
    (labels / "clip-a.labels.csv").write_text("time,event\n")
    (labels / "clip-a.labels.orig.csv").write_text("time,event\n")
    (labels / "clip-b.labels.csv").write_text("time,event\n")
    (real / "clip-a.npy").write_bytes(b"w")
    (real / "baseline.json").write_text('{"clip-a pi balanced": {}, "clip-b pi balanced": {}}')
    (real / "learn-at.toml").write_text('# when\nclip-a = "1:00"\nclip-b = "2:00"\n')
    (real / "games.toml").write_text('clip-a = "game"\nclip-b = "game"\n')
    (real / "moments.toml").write_text('# moments\n\n[[moment]]\nrecording = "clip-a"\n\n[[moment]]\nrecording = "clip-b"\n')
    client = create_labeler_app(Labeler(folder, repo)).test_client()

    assert [v["name"] for v in client.delete("/api/recordings/clip-a").get_json()] == ["clip-b"]
    assert sorted(p.name for p in folder.iterdir()) == ["clip-b.labels.csv", "clip-b.mkv"]
    assert [p.name for p in labels.iterdir()] == ["clip-b.labels.csv"]
    assert not (real / "clip-a.npy").exists()
    assert list(json.loads((real / "baseline.json").read_text())) == ["clip-b pi balanced"]
    assert tomllib.loads((real / "learn-at.toml").read_text()) == {"clip-b": "2:00"}
    assert tomllib.loads((real / "games.toml").read_text()) == {"clip-b": "game"}
    assert [m["recording"] for m in tomllib.loads((real / "moments.toml").read_text())["moment"]] == ["clip-b"]
    assert (repo / "data" / "deleted-recordings.txt").read_text() == "clip-a\n"
    assert client.delete("/api/recordings/clip-a").status_code == 400


def test_screen_track_and_corner_fixes(tmp_path):
    write_recording(tmp_path / "clip-a.mkv")
    client = create_labeler_app(Labeler(tmp_path)).test_client()
    corners = [[10.0, 10.0], [150.0, 10.0], [150.0, 86.0], [10.0, 86.0]]

    saved = client.put("/api/corners/clip-a", json={"fixes": [{"at": 2.0, "corners": None}, {"at": 0.0, "corners": corners}]}).get_json()
    assert saved == [[0.0, corners], [2.0, None]]
    assert client.get("/api/labels/clip-a").get_json()["fixes"] == saved

    answer = client.get("/api/screen/clip-a").get_json()
    deadline = time.time() + 30
    while not answer["ready"] and time.time() < deadline:
        time.sleep(0.2)
        answer = client.get("/api/screen/clip-a").get_json()
    track = answer["track"]
    assert track and all(c is not None for t, c in track if t < 2.0)
    assert client.get("/api/flat/clip-a?t=1.0").mimetype == "image/jpeg"

    client.put("/api/corners/clip-a", json={"fixes": []})
    assert not (tmp_path / "clip-a.corners.json").exists()
