import numpy as np

CUT = 0.12
MAX_GAP = 1.0


class ShotTimer:
    """How long the picture has gone without a cut. Ads cut every few seconds, announcers can stay up much longer."""

    def __init__(self):
        self.features: np.ndarray | None = None
        self.seen_at = 0.0
        self.started = 0.0

    def look(self, features: np.ndarray, t: float) -> float:
        if self.features is None or t - self.seen_at > MAX_GAP or 1 - features @ self.features > CUT:
            self.started = t
        self.features, self.seen_at = features, t
        return t - self.started
