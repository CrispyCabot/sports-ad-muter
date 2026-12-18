from fractions import Fraction

import av
import numpy as np

from admuter.labeler import Labeler, create_labeler_app
from admuter.labels import load_ad_breaks, load_minor_game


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

    saved = client.put("/api/labels/clip-a", json={"breaks": [[2.5, 3.0], [0.5, 1.5]], "minor": [[1.5, 2.0]], "verified": False}).get_json()
    assert saved["breaks"] == [[0.5, 1.5], [2.5, 3.0]] and saved["minor"] == [[1.5, 2.0]]
    assert load_minor_game(tmp_path / "clip-a.labels.csv") == [(1.5, 2.0)]
    assert load_ad_breaks(tmp_path / "clip-a.labels.orig.csv") == [(1.0, 2.0)]
    assert not client.get("/api/videos").get_json()[0]["verified"]
    verified = client.put("/api/labels/clip-a", json={"breaks": [[0.5, 1.5]], "minor": [], "verified": True}).get_json()
    assert verified["verified"] and verified["breaks"] == [[0.5, 1.5]]
    assert client.get("/api/videos").get_json()[0]["verified"]
    client.put("/api/labels/clip-a", json={"breaks": [], "minor": [], "verified": False})
    assert load_ad_breaks(tmp_path / "clip-a.labels.orig.csv") == [(1.0, 2.0)]

    response = client.get("/video/clip-a", headers={"Range": "bytes=0-99"})
    assert response.status_code == 206 and len(response.data) == 100
    assert client.get("/api/labels/nope").status_code == 400
