import json
from pathlib import Path

from botocore.exceptions import EndpointConnectionError

from admuter.upload import BUCKET, Uploader


class FakeS3:
    def __init__(self, fail=False):
        self.fail = fail
        self.keys = []

    def upload_file(self, filename, bucket, key, Config=None, Callback=None):
        if self.fail:
            raise EndpointConnectionError(endpoint_url="https://s3.amazonaws.com")
        assert bucket == BUCKET
        self.keys.append(key)
        if Callback:
            Callback(Path(filename).stat().st_size)


def make_data(tmp_path):
    recordings = tmp_path / "recordings"
    recordings.mkdir()
    for name in ("clip-a", "clip-b"):
        (recordings / f"{name}.mkv").write_bytes(b"v")
        (recordings / f"{name}.labels.csv").write_text("time,event\n")
    bugs = tmp_path / "scorebugs" / "football"
    bugs.mkdir(parents=True)
    (bugs / "cbs.png").write_bytes(b"p")
    (tmp_path / "upload-key.json").write_text(json.dumps({"access_key_id": "a", "secret_access_key": "b", "region": "us-east-1"}))


def test_finished_recordings_and_score_bugs_upload_and_leave_the_pi(tmp_path):
    make_data(tmp_path)
    s3 = FakeS3()
    uploader = Uploader(tmp_path, lambda: "clip-b", make_client=lambda key: s3)
    uploader.upload_now()
    assert s3.keys == ["incoming/clip-a.mkv", "incoming/clip-a.labels.csv", "incoming/scorebugs/football/cbs.png"]
    assert uploader.sent_bytes == uploader.size_bytes == 1
    assert sorted(p.name for p in (tmp_path / "recordings").iterdir()) == ["clip-b.labels.csv", "clip-b.mkv"]
    assert uploader.status() == {"ready": True, "uploading": None, "progress": None, "error": None}


def test_a_failed_upload_keeps_the_recording_for_next_time(tmp_path):
    make_data(tmp_path)
    uploader = Uploader(tmp_path, lambda: None, make_client=lambda key: FakeS3(fail=True))
    uploader._upload_all()
    assert len(list((tmp_path / "recordings").iterdir())) == 4
    assert "clip-a" in uploader.status()["error"]


def test_nothing_uploads_without_a_key(tmp_path):
    uploader = Uploader(tmp_path, lambda: None, make_client=lambda key: FakeS3())
    assert not uploader.status()["ready"]


def test_upload_now_does_nothing_without_a_key(tmp_path):
    s3 = FakeS3()
    uploader = Uploader(tmp_path, lambda: None, make_client=lambda key: s3)
    uploader.upload_now()
    assert s3.keys == []
