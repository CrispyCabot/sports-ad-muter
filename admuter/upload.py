import json
import logging
import threading
from collections.abc import Callable
from pathlib import Path

log = logging.getLogger(__name__)

BUCKET = "sports-ad-muter-recordings"
PREFIX = "incoming/"
KEY_FILE = "upload-key.json"
RETRY_SECONDS = 15 * 60


def s3_client(key_path: Path):
    import boto3

    key = json.loads(key_path.read_text())
    return boto3.client("s3", aws_access_key_id=key["access_key_id"], aws_secret_access_key=key["secret_access_key"],
                        region_name=key["region"])


class Uploader:
    """Uploads finished recordings and the score bugs to S3 for the PC to pull, then deletes the local videos."""

    def __init__(self, data_dir: Path, recording_now: Callable[[], str | None], make_client=s3_client):
        self.data_dir = data_dir
        self.recordings_dir = data_dir / "recordings"
        self.key_path = data_dir / KEY_FILE
        self.recording_now = recording_now
        self.make_client = make_client
        self.uploading: str | None = None
        self.error: str | None = None
        self.wake = threading.Event()
        self.thread = threading.Thread(target=self._run, daemon=True)

    def start(self) -> None:
        self.thread.start()
        self.wake.set()

    def upload_soon(self) -> None:
        self.wake.set()

    def status(self) -> dict:
        return {"ready": self.key_path.exists(), "uploading": self.uploading, "error": self.error}

    def _run(self) -> None:
        while True:
            self.wake.wait(RETRY_SECONDS if self.error else None)
            self.wake.clear()
            if self.key_path.exists():
                self._upload_all()

    def _upload_all(self) -> None:
        from boto3.exceptions import S3UploadFailedError
        from boto3.s3.transfer import TransferConfig
        from botocore.exceptions import BotoCoreError, ClientError

        client = self.make_client(self.key_path)
        transfer = TransferConfig(max_concurrency=2)
        try:
            for video in sorted(self.recordings_dir.glob("*.mkv")):
                if video.stem == self.recording_now():
                    continue
                self.uploading = video.stem
                labels = video.with_suffix(".labels.csv")
                client.upload_file(str(video), BUCKET, PREFIX + video.name, Config=transfer)
                client.upload_file(str(labels), BUCKET, PREFIX + labels.name)
                labels.unlink()
                video.unlink()
                log.info("Uploaded recording %s", video.stem)
            for bug in sorted((self.data_dir / "scorebugs").rglob("*.*")):
                client.upload_file(str(bug), BUCKET, PREFIX + bug.relative_to(self.data_dir).as_posix())
            self.error = None
        except (BotoCoreError, ClientError, S3UploadFailedError) as error:
            self.error = f"Couldn't upload {self.uploading or 'the score bugs'}: {error}. It tries again in 15 minutes."
            log.error(self.error)
        finally:
            self.uploading = None
