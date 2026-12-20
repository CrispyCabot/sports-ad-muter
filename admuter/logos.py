from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from .groups import group_of
from .screen import FLAT_H, FLAT_W

LEARN_BUG_SCORE = 0.55
LOOK_SECONDS = 1.0
LEARN_LOOKS = 120
STEADY = 0.45
WEAK_EDGE = 40.0
BORDER = 8
MIN_PIXELS = 250
MAX_WIDTH = 160
CORNER_WIDTH = 0.3
CORNER_HEIGHT = 0.25
SHIFT = 5
SHOWS = 0.65
IDENTIFIES = 0.8
DOUBTFUL_AD_MATCHES = 2


def directions(edges: np.ndarray) -> np.ndarray:
    """Edge directions at about the same strength, so a bright picture behind a logo doesn't outweigh it."""
    return edges / np.maximum(np.linalg.norm(edges, axis=2, keepdims=True), WEAK_EDGE)


@dataclass
class Logo:
    box: tuple[int, int, int, int]
    steady: np.ndarray

    def score(self, edges: np.ndarray) -> float:
        x, y, w, h = self.box
        window = directions(edges[max(0, y - SHIFT):y + h + SHIFT, max(0, x - SHIFT):x + w + SHIFT])
        mask = self.steady.any(axis=2).astype(np.float32)
        agreement = sum(cv2.matchTemplate(window[:, :, i].copy(), self.steady[:, :, i].copy(), cv2.TM_CCORR) for i in (0, 1))
        energy = cv2.matchTemplate((window ** 2).sum(axis=2), mask, cv2.TM_CCORR)
        own_energy = float((self.steady ** 2).sum())
        return float((agreement / np.sqrt(np.maximum(energy, 0.1 * mask.sum()) * own_energy)).max())


def find_logos(mean: np.ndarray) -> list[Logo]:
    """What kept its edges in a top corner of the picture while everything behind it changed."""
    steady = (np.linalg.norm(mean, axis=2) > STEADY).astype(np.uint8)
    steady[:BORDER] = steady[-BORDER:] = 0
    steady[:, :BORDER] = steady[:, -BORDER:] = 0
    count, labels, stats, _ = cv2.connectedComponentsWithStats(cv2.dilate(steady, np.ones((7, 17), np.uint8)))
    logos = []
    for i, (x, y, w, h, _) in enumerate(stats[1:count], start=1):
        area = (slice(y, y + h), slice(x, x + w))
        own = steady[area] * (labels[area] == i)
        aside = not CORNER_WIDTH < (x + w / 2) / FLAT_W < 1 - CORNER_WIDTH
        on_top = (y + h / 2) / FLAT_H < CORNER_HEIGHT
        if aside and on_top and w < MAX_WIDTH and x > 0 and x + w < FLAT_W and own.sum() >= MIN_PIXELS:
            logos.append(Logo((int(x), int(y), int(w), int(h)), (mean[area] * own[:, :, None]).astype(np.float32)))
    return logos


@dataclass
class GroupLogos:
    logos: list[Logo]
    ad_matches: int = 0

    @property
    def counts(self) -> bool:
        return self.ad_matches < DOUBTFUL_AD_MATCHES

    def preview(self) -> np.ndarray:
        """The outlines of the logos, where they sit along the top of the picture."""
        picture = np.zeros((max(y + h for (_, y, _, h) in (logo.box for logo in self.logos)), FLAT_W), np.uint8)
        for logo in self.logos:
            x, y, w, h = logo.box
            picture[y:y + h, x:x + w] = (np.linalg.norm(logo.steady, axis=2) * 255).clip(0, 255)
        return picture


class LogoWatcher:
    """Learns each network's corner logos by itself while its score bug shows, then matches those of the network that's on."""

    def __init__(self, folder: Path):
        self.folder = folder
        self.groups = {path.stem: _load(path) for path in sorted(folder.glob("*.npz"))}
        self.unsaved: set[str] = set()
        self.reset()

    def reset(self, group: str | None = None) -> None:
        self.group = group
        self.total = np.zeros((FLAT_H, FLAT_W, 2), np.float32)
        self.looks = 0
        self.looked_at = float("-inf")

    def look(self, edges: np.ndarray, group: str | None, bug_score: float, t: float) -> float:
        """The best match of the group's logos, 0 when there are none."""
        if group != self.group:
            self.reset(group)
        if group and bug_score >= LEARN_BUG_SCORE and t - self.looked_at >= LOOK_SECONDS:
            self._learn(edges, t)
        known = self.groups.get(group)
        return max((logo.score(edges) for logo in known.logos), default=0.0) if known and known.counts else 0.0

    def showing(self, edges: np.ndarray) -> str | None:
        """The group whose logo matches best, if it matches well enough to tell networks apart."""
        scores = {name: max(logo.score(edges) for logo in known.logos) for name, known in self.groups.items() if known.counts}
        best = max(scores, key=scores.get, default=None)
        return group_of(best) if best and scores[best] >= IDENTIFIES else None

    def _learn(self, edges: np.ndarray, t: float) -> None:
        self.total += directions(edges)
        self.looks += 1
        self.looked_at = t
        if self.looks % LEARN_LOOKS:
            return
        logos = find_logos(self.total / self.looks)
        if logos:
            self.groups.setdefault(self.group, GroupLogos([])).logos = logos
            self.unsaved.add(self.group)

    def note_ad(self, edges: np.ndarray) -> str | None:
        """Counts a logo that shows while someone says an ad is on; returns its group."""
        known = self.groups.get(self.group)
        if not known or max(logo.score(edges) for logo in known.logos) < SHOWS:
            return None
        known.ad_matches += 1
        self.unsaved.add(self.group)
        return self.group

    def save(self) -> None:
        for group in self.unsaved:
            known = self.groups[group]
            self.folder.mkdir(parents=True, exist_ok=True)
            partial = self.folder / f"{group}.partial"
            with partial.open("wb") as handle:
                np.savez_compressed(handle, ad_matches=known.ad_matches, boxes=np.array([logo.box for logo in known.logos]),
                                    **{f"steady{i}": logo.steady for i, logo in enumerate(known.logos)})
            partial.replace(self.folder / f"{group}.npz")
        self.unsaved.clear()

    def remove(self, group: str) -> None:
        del self.groups[group]
        self.unsaved.discard(group)
        (self.folder / f"{group}.npz").unlink(missing_ok=True)
        self.reset()


def _load(path: Path) -> GroupLogos:
    data = np.load(path)
    logos = [Logo(tuple(int(v) for v in box), data[f"steady{i}"]) for i, box in enumerate(data["boxes"])]
    return GroupLogos(logos, int(data["ad_matches"]))
