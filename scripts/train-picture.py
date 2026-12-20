"""Trains the picture model's football weights from the labeled recordings.

Also trains one set per recording that leaves that recording out, for tests/test_recordings.py.
Each recording's picture features are saved next to it, so only a change to how pictures are read, or to a
recording's skipped footage or hand-set TV corners, reads the videos again.
"""
import hashlib
import inspect
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))

import recordings  # noqa: E402
import admuter  # noqa: E402
from admuter.camera import video_frames  # noqa: E402
from admuter.evaluate import tv_frames  # noqa: E402
from admuter.labels import in_break  # noqa: E402
from admuter.picture import INPUT_SIZE, NETWORK, PictureModel  # noqa: E402
from admuter.screen import warp  # noqa: E402
from admuter.training import fit  # noqa: E402

ALTERED_COPIES = 2
# Training on these made held-out results on other recordings worse; the numbers are in CLAUDE.md.
LEFT_OUT = {"clip-20261218-2141", "clip-20261219-2032"}


def altered(flat: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """The same picture as another TV, camera exposure or slightly wrong corners would show it."""
    h, w = flat.shape[:2]
    top, bottom, left, right = rng.uniform(0, 0.06, 4)
    cropped = flat[int(top * h):h - int(bottom * h), int(left * w):w - int(right * w)]
    hsv = cv2.cvtColor(cv2.resize(cropped, (INPUT_SIZE, INPUT_SIZE), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2HSV).astype(np.float32)
    hsv[:, :, 0] = (hsv[:, :, 0] + rng.uniform(-9, 9)) % 180
    hsv[:, :, 1] = np.clip(hsv[:, :, 1] * rng.uniform(0.45, 1.1), 0, 255)
    bgr = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR).astype(np.float32) / 255
    bgr = np.clip(bgr * rng.uniform(0.75, 1.15, 3) * rng.uniform(0.7, 1.2), 0, 1) ** rng.uniform(0.65, 1.6)
    return (bgr * 255).astype(np.uint8)


def features_path(recording: str) -> Path:
    package = Path(admuter.__file__).parent
    digest = hashlib.sha256(NETWORK.read_bytes())
    for file in ["picture.py", "screen.py", "follow.py"]:
        digest.update((package / file).read_bytes())
    for function in [video_frames, tv_frames, altered]:
        digest.update(inspect.getsource(function).encode())
    digest.update(f"{ALTERED_COPIES} {recordings.SAMPLE_FPS} {recordings.REFIND_MINUTES}".encode())
    digest.update(str((recordings.RECORDINGS / f"{recording}.mkv").stat().st_size).encode())
    digest.update(str((recordings.skipped(recording), recordings.corner_fixes(recording))).encode())
    return recordings.RECORDINGS / f"{recording}.{digest.hexdigest()[:12]}.features.npz"


def read_features(recording: str) -> None:
    """Picture features of every frame where the TV was found and of its altered copies, with each one's time."""
    model, rng = PictureModel(), np.random.default_rng(0)
    times, features = [], []
    video = recordings.RECORDINGS / f"{recording}.mkv"
    for t, corners, frame in tv_frames(video, recordings.SAMPLE_FPS, recordings.REFIND_MINUTES,
                                       skipped=recordings.skipped(recording), fixes=recordings.corner_fixes(recording)):
        if corners is None:
            continue
        flat = warp(frame, corners)
        for picture in [flat, *(altered(flat, rng) for _ in range(ALTERED_COPIES))]:
            times.append(t)
            features.append(model.features(picture))
    for old in recordings.RECORDINGS.glob(f"{recording}.*.features.npz"):
        old.unlink()
    np.savez(features_path(recording), times=np.array(times), features=np.array(features))
    print(f"{recording}: read {len(times)} pictures", flush=True)


def examples(recording: str) -> tuple[np.ndarray, np.ndarray]:
    """The saved features without the ignored stretches, and whether each is game."""
    saved = np.load(features_path(recording))
    breaks, ignored = recordings.breaks(recording), recordings.ignored(recording)
    keep = np.array([not in_break(t, ignored) for t in saved["times"]])
    game = np.array([not in_break(t, breaks) for t in saved["times"]])
    return saved["features"][keep], game[keep]


def train(sets: list[tuple[np.ndarray, np.ndarray]]) -> np.ndarray:
    return fit(np.concatenate([f for f, _ in sets]), np.concatenate([g for _, g in sets]))


def main() -> None:
    names = [name for name in recordings.labeled_recordings() if name not in LEFT_OUT]
    unread = [name for name in recordings.labeled_recordings() if not features_path(name).exists()]
    with ProcessPoolExecutor(max_workers=4) as pool:
        list(pool.map(read_features, unread))
    by_name = {name: examples(name) for name in names}
    for name in names:
        np.save(recordings.held_out_weights(name), train([by_name[n] for n in names if n != name]))
        print(f"Trained without {name}", flush=True)
    np.save(ROOT / "admuter" / "sports" / "football.npy", train(list(by_name.values())))
    print("Trained the football weights on all of these")


if __name__ == "__main__":
    main()
