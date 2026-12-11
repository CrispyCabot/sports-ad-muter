from dataclasses import dataclass

import cv2
import numpy as np

from .field import FieldModel, to_hsv
from .scorebug import BugLibrary, gradient
from .sports import SportProfile

LEARN_FIELD_BUG_SCORE = 0.6


@dataclass
class Signals:
    t: float
    bug_score: float
    bug_name: str
    field_share: float
    lines: int
    brightness: float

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
        if bug_score >= LEARN_FIELD_BUG_SCORE:
            self.field.observe(hsv)
        field_mask = self.field.mask(hsv)
        return Signals(
            t=t,
            bug_score=round(bug_score, 3),
            bug_name=bug_name,
            field_share=round(self.field.share(field_mask), 3),
            lines=self.field.lines(hsv, field_mask),
            brightness=round(brightness, 1),
        )
