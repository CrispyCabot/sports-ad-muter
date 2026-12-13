from collections import deque

import numpy as np

from .decider import PRESETS
from .scorebug import BugTemplate, directed_edges, in_corner, learn_overlays

WINDOW_SECONDS = 30.0
STEP_SECONDS = 10.0
LIMIT_SECONDS = 120.0


class OverlayLearner:
    """Learns the score bug and corner logos from many stretches of the game, skipping those where it isn't showing."""

    def __init__(self, name: str, window: float = WINDOW_SECONDS, limit: float = LIMIT_SECONDS):
        self.name = name
        self.window = window
        self.limit = limit
        self.overlays: list[BugTemplate] = []
        self.frames: deque[tuple[float, np.ndarray]] = deque()
        self.started: float | None = None
        self.next_look = 0.0

    def seconds_left(self, t: float) -> int:
        return max(0, round(self.limit - (t - self.started))) if self.started is not None else round(self.limit)

    def add(self, flat: np.ndarray, t: float) -> bool:
        """Takes one flattened frame; True once learning is over."""
        if self.started is None:
            self.started, self.next_look = t, t + self.window
        self.frames.append((t, flat))
        while t - self.frames[0][0] > self.window:
            self.frames.popleft()
        if t < self.next_look:
            return False
        self.next_look = t + STEP_SECONDS
        if not self.overlays or self._game_still_on(t):
            self._merge(learn_overlays([f for _, f in self.frames], self.name))
        done = not self.overlays or t - self.started >= self.limit
        if done:
            self.overlays = self.overlays[:1] + [o for o in self.overlays[1:] if in_corner(o.box)]
        return done

    def _game_still_on(self, t: float) -> bool:
        recent = [directed_edges(f) for at, f in self.frames if t - at <= STEP_SECONDS]
        threshold = PRESETS["balanced"].bug_threshold
        shown = [any(o.score(edges) >= threshold for o in self.overlays) for edges in recent]
        return sum(shown) >= len(shown) / 2

    def _merge(self, found: list[BugTemplate]) -> None:
        for overlay in found:
            same = [o for o in self.overlays if _overlap(o.box, overlay.box)]
            if all(_clarity(overlay) > _clarity(o) for o in same):
                self.overlays = [o for o in self.overlays if not any(o is s for s in same)] + [overlay]
        self.overlays.sort(key=lambda o: -o.support.sum())
        for i, overlay in enumerate(self.overlays):
            overlay.extra = i > 0
            overlay.name = f"{self.name}-logo" if i else self.name


def _clarity(overlay: BugTemplate) -> float:
    """Favors a full outline, but a dense one over one joined to some other straight edge."""
    _, _, w, h = overlay.box
    return float(overlay.support.sum()) ** 2 / (w * h)


def _overlap(a: tuple[int, int, int, int], b: tuple[int, int, int, int]) -> bool:
    return a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]
