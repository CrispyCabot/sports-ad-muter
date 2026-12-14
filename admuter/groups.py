import logging
import re
from collections import Counter

from .scorebug import BugTemplate

log = logging.getLogger(__name__)

RECOGNIZE_SCORE = 0.55
RECOGNIZE_LOOKS = 10
MISSING_SECONDS = 10.0


def group_of(name: str) -> str:
    """The name an overlay was learned under: "fox" for "fox-2" and "fox-logo-3"."""
    return re.sub(r"(-logo)?(-\d+)?$", "", name)


class GroupPicker:
    """Works out from the score bug which group of overlays is on, so the rest needn't be matched."""

    def __init__(self):
        self.group: str | None = None
        self.seen_at = 0.0
        self.looks: Counter[str] = Counter()
        self.turn = 0

    def choose(self, templates: list[BugTemplate], t: float) -> list[BugTemplate]:
        """Every overlay until a group is recognized, then that group's.

        While its score bug is missing, the other groups' score bugs take turns, in case the channel changed.
        """
        groups = sorted({group_of(template.name) for template in templates})
        if self.group not in groups:
            self.group = None
            return templates
        own = [template for template in templates if group_of(template.name) == self.group]
        others = [group for group in groups if group != self.group]
        if not others or t - self.seen_at < MISSING_SECONDS:
            return own
        self.turn += 1
        tried = others[self.turn % len(others)]
        return own + [template for template in templates if group_of(template.name) == tried and not template.extra]

    def observe(self, scores: list[tuple[BugTemplate, float]], t: float) -> None:
        shown = [(score, group_of(template.name)) for template, score in scores
                 if score >= RECOGNIZE_SCORE and not template.extra and not template.doubtful]
        if not shown:
            return
        group = max(shown)[1]
        self.looks[group] += 1
        if group != self.group and self.looks[group] < RECOGNIZE_LOOKS:
            return
        if group != self.group:
            log.info("Score bug group: %s", group)
        self.group, self.seen_at = group, t
        self.looks.clear()
