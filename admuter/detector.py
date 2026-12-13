from dataclasses import dataclass

import cv2
import numpy as np

from .field import FieldModel, to_hsv
from .scorebug import BugLibrary, gradient
from .sports import SportProfile

LEARN_FIELD_BUG_SCORE = 0.55
DOUBTFUL_BUG_AD_MATCHES = 2


@dataclass
class Signals:
    t: float
    bug_score: float
    bug_name: str
    field_share: float
    lines: int
    brightness: float
    field_learned: bool = True

    @property
    def dark(self) -> bool:
        return self.brightness < 25


class Detector:
    def __init__(self, sport: SportProfile, library: BugLibrary):
        self.sport = sport
        self.library = library
        self.field = FieldModel(sport)

    def analyze(self, flat_bgr: np.ndarray, t: float) -> Signals:
        bug_score, bug_name = self.library.best(gradient(flat_bgr))
        brightness = float(cv2.cvtColor(flat_bgr, cv2.COLOR_BGR2GRAY).mean())
        hsv = to_hsv(flat_bgr)
        if bug_score >= LEARN_FIELD_BUG_SCORE and not self._doubtful(bug_name):
            self.field.observe(hsv)
        field_mask = self.field.mask(hsv)
        return Signals(
            t=t,
            bug_score=round(bug_score, 3),
            bug_name=bug_name,
            field_share=round(self.field.share(field_mask), 3),
            lines=self.field.lines(hsv, field_mask),
            brightness=round(brightness, 1),
            field_learned=self.field.learned or not self.sport.field.learn,
        )

    def _doubtful(self, bug_name: str) -> bool:
        return any(t.name == bug_name and t.ad_matches >= DOUBTFUL_BUG_AD_MATCHES for t in self.library.templates)

    def field_view(self, flat_bgr: np.ndarray) -> np.ndarray:
        """The flattened view with what counts as field tinted green and the found field lines in red."""
        hsv = to_hsv(flat_bgr)
        field_mask = self.field.mask(hsv)
        view = flat_bgr.copy()
        view[field_mask > 0] = (view[field_mask > 0] * 0.4 + np.array([0, 255, 0]) * 0.6).astype(np.uint8)
        for x1, y1, x2, y2 in self.field.line_segments(hsv, field_mask):
            cv2.line(view, (int(x1), int(y1)), (int(x2), int(y2)), (0, 0, 255), 2)
        for template in self.library.templates:
            x, y, w, h = template.box
            cv2.rectangle(view, (x, y), (x + w, y + h), (255, 200, 0), 1)
        return view
