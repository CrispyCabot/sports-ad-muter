"""Trains the picture model's football weights from the labeled recordings.

Also trains one set per recording that leaves that recording out, for tests/test_recordings.py.
"""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))

import recordings  # noqa: E402
from admuter.evaluate import tv_frames  # noqa: E402
from admuter.labels import in_break  # noqa: E402
from admuter.picture import INPUT_SIZE, PictureModel, fit  # noqa: E402
from admuter.screen import warp  # noqa: E402

ALTERED_COPIES = 2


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


def examples(recording: str) -> tuple[np.ndarray, np.ndarray]:
    """Picture features of every frame and its altered copies, and whether each is game."""
    model, rng = PictureModel(), np.random.default_rng(0)
    breaks, ignored = recordings.breaks(recording), recordings.ignored(recording)
    video = recordings.RECORDINGS / f"{recording}.mkv"
    features, game = [], []
    for t, corners, frame in tv_frames(video, recordings.SAMPLE_FPS, recordings.REFIND_MINUTES):
        if corners is None or in_break(t, ignored):
            continue
        flat = warp(frame, corners)
        for picture in [flat, *(altered(flat, rng) for _ in range(ALTERED_COPIES))]:
            features.append(model.features(picture))
            game.append(not in_break(t, breaks))
    print(f"{recording}: {len(game)} pictures", flush=True)
    return np.array(features), np.array(game)


def train(sets: list[tuple[np.ndarray, np.ndarray]]) -> np.ndarray:
    return fit(np.concatenate([f for f, _ in sets]), np.concatenate([g for _, g in sets]))


def main() -> None:
    names = recordings.labeled_recordings()
    with ProcessPoolExecutor(max_workers=4) as pool:
        by_name = dict(zip(names, pool.map(examples, names)))
    for name in names:
        np.save(recordings.held_out_weights(name), train([by_name[n] for n in names if n != name]))
        print(f"Trained without {name}", flush=True)
    np.save(ROOT / "admuter" / "sports" / "football.npy", train(list(by_name.values())))
    print("Trained the football weights on all of them")


if __name__ == "__main__":
    main()
