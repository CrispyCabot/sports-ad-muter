from pathlib import Path

import cv2
import numpy as np

NETWORK = Path(__file__).parent / "models" / "mobilenetv2-features.onnx"
FEATURES = 1280
INPUT_SIZE = 160
IMAGENET_MEAN = np.array([0.485, 0.456, 0.406], np.float32)
IMAGENET_STD = np.array([0.229, 0.224, 0.225], np.float32)


class PictureModel:
    """Judges from the whole picture whether it looks like the game (above 0) or an ad (below 0), as log-odds."""

    def __init__(self, weights: np.ndarray | None = None):
        self.weights = weights
        self.net = cv2.dnn.readNetFromONNX(str(NETWORK))

    def features(self, flat_bgr: np.ndarray) -> np.ndarray:
        small = cv2.resize(flat_bgr, (INPUT_SIZE, INPUT_SIZE), interpolation=cv2.INTER_AREA)
        rgb = cv2.cvtColor(small, cv2.COLOR_BGR2RGB).astype(np.float32) / 255
        self.net.setInput(((rgb - IMAGENET_MEAN) / IMAGENET_STD).transpose(2, 0, 1)[None])
        features = self.net.forward().ravel()
        return features / np.linalg.norm(features)

    def score(self, flat_bgr: np.ndarray) -> float:
        return float(self.features(flat_bgr) @ self.weights[:-1] + self.weights[-1])
