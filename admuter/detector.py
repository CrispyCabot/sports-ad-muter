from dataclasses import dataclass

import cv2
import numpy as np

from .field import FieldModel, brightness, to_hsv
from .groups import GroupPicker, group_of
from .logos import LogoWatcher
from .picture import PictureModel
from .scorebug import BugLibrary, BugTemplate, directed_edges
from .shots import ShotTimer
from .sports import SportProfile

LEARN_FIELD_BUG_SCORE = 0.55


@dataclass
class Signals:
    t: float
    bug_score: float
    bug_name: str
    field_share: float
    lines: int
    brightness: float
    field_learned: bool = True
    picture: float | None = None
    logo_score: float = 0.0
    shot_seconds: float = 0.0

    @property
    def dark(self) -> bool:
        return self.brightness < 25


class Detector:
    def __init__(self, sport: SportProfile, library: BugLibrary):
        self.sport = sport
        self.library = library
        self.picture = PictureModel(sport.picture) if sport.picture is not None else None
        self.logos = LogoWatcher(library.folder / "logos")
        self.last_scores: list[tuple[BugTemplate, float]] = []
        self.reset()

    def reset(self) -> None:
        """Forgets this game's field color and score bug group, as if just started; saved score bugs stay."""
        self.field = FieldModel(self.sport)
        self.groups = GroupPicker()
        self.logos.reset()
        self.shots = ShotTimer()

    def analyze(self, flat_bgr: np.ndarray, t: float) -> Signals:
        edges = directed_edges(flat_bgr)
        scores = [(template, template.score(edges)) for template in self.groups.choose(self.library.templates, t)]
        self.groups.observe(scores, t, self.logos.showing(edges) if self.groups.searching(t) else None)
        self.last_scores = scores
        bug_score, bug_name = max(((score, t.name) for t, score in scores), default=(0.0, ""))
        hsv, bright = to_hsv(flat_bgr), brightness(flat_bgr)
        if bug_score >= LEARN_FIELD_BUG_SCORE and not self._doubtful(bug_name):
            self.field.observe(hsv, bright)
        field_mask = self.field.mask(hsv, bright)
        field_share = self.field.share(field_mask)
        features = self.picture.features(flat_bgr) if self.picture else None
        return Signals(
            t=t,
            bug_score=round(bug_score, 3),
            bug_name=bug_name,
            field_share=round(field_share, 3),
            lines=self.field.lines(hsv, field_mask),
            brightness=round(float(cv2.cvtColor(flat_bgr, cv2.COLOR_BGR2GRAY).mean()), 1),
            field_learned=self.field.learned or not self.sport.field.learn,
            picture=round(self.picture.score(features), 2) if self.picture else None,
            logo_score=round(self.logos.look(edges, self.groups.group, bug_score, t), 3),
            shot_seconds=round(self.shots.look(features, t), 1) if self.picture else 0.0,
        )

    def group_scores(self) -> list[tuple[BugTemplate, float]]:
        """The last matches of the recognized group only, without the groups being tried."""
        return [(template, score) for template, score in self.last_scores if group_of(template.name) == self.groups.group]

    def _doubtful(self, bug_name: str) -> bool:
        return any(t.name == bug_name and t.doubtful for t in self.library.templates)

    def field_view(self, flat_bgr: np.ndarray) -> np.ndarray:
        """The flattened view with what counts as field tinted green and the found field lines in red."""
        hsv = to_hsv(flat_bgr)
        field_mask = self.field.mask(hsv, brightness(flat_bgr))
        view = flat_bgr.copy()
        view[field_mask > 0] = (view[field_mask > 0] * 0.4 + np.array([0, 255, 0]) * 0.6).astype(np.uint8)
        for x1, y1, x2, y2 in self.field.line_segments(hsv, field_mask):
            cv2.line(view, (int(x1), int(y1)), (int(x2), int(y2)), (0, 0, 255), 2)
        for template, _ in self.group_scores():
            x, y, w, h = template.box
            cv2.rectangle(view, (x, y), (x + w, y + h), (255, 200, 0), 1)
        return view
