import json
import re
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from .screen import FLAT_H, FLAT_W

SCALES = (0.95, 1.0, 1.05)
SEARCH_MARGIN = 28
MIN_LEARN_FRAMES = 8
EDGE_CAP = 400.0
PIECES = 2
SMALL_WIDTH = 160
SMALL_PENALTY = 1.7
STILL_TOLERANCE = 14.0
MIN_STILL_SHARE = 0.6
MAX_BUG_WIDTH = 0.8
MIN_BUG_HEIGHT = 18
MIN_STRENGTH = 120
ALONE_LIMIT = 45.0
TICKER_COVER = 0.45
TICKER_SIDE = 0.2
TICKER_TILTS = (0, -8, 8, -16, 16, -24, 24)


def gradient(flat_bgr: np.ndarray) -> np.ndarray:
    gray = cv2.cvtColor(flat_bgr, cv2.COLOR_BGR2GRAY) if flat_bgr.ndim == 3 else flat_bgr
    gray = cv2.GaussianBlur(gray.astype(np.float32), (5, 5), 0)
    gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
    return cv2.magnitude(gx, gy)


def directed_edges(image: np.ndarray) -> np.ndarray:
    """Edge strength across and down, capped; the direction tells light text on dark from dark text on light."""
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image
    gray = cv2.GaussianBlur(gray.astype(np.float32), (5, 5), 0)
    edges = np.dstack([cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3), cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)])
    size = np.maximum(np.linalg.norm(edges, axis=2, keepdims=True), 1e-3)
    return edges * (np.minimum(size, EDGE_CAP) / size)


def _best_match(frame: np.ndarray, box: tuple[int, int, int, int], edges: np.ndarray, support: np.ndarray) -> float:
    """Best agreement over the supported pixels only, so the picture behind the overlay doesn't count."""
    x, y, w, h = box
    window = frame[max(0, y - SEARCH_MARGIN):y + h + SEARCH_MARGIN, max(0, x - SEARCH_MARGIN):x + w + SEARCH_MARGIN]
    across, down = window[:, :, 0].copy(), window[:, :, 1].copy()
    energy = across ** 2 + down ** 2
    best = 0.0
    for scale in SCALES:
        size = (max(4, int(round(w * scale))), max(4, int(round(h * scale))))
        if size[0] > window.shape[1] or size[1] > window.shape[0]:
            continue
        mask = (cv2.resize(support, size, interpolation=cv2.INTER_AREA) > 0.5).astype(np.float32)
        template = cv2.resize(edges, size, interpolation=cv2.INTER_AREA) * mask[:, :, None]
        template_energy = float((template ** 2).sum())
        if template_energy < 1e-6:
            continue
        agreement = (cv2.matchTemplate(across, template[:, :, 0].copy(), cv2.TM_CCORR)
                     + cv2.matchTemplate(down, template[:, :, 1].copy(), cv2.TM_CCORR))
        window_energy = np.maximum(cv2.matchTemplate(energy, mask, cv2.TM_CCORR), 0.05 * template_energy)
        best = max(best, float((agreement / np.sqrt(window_energy * template_energy)).max()))
    return best


@dataclass
class BugTemplate:
    name: str
    box: tuple[int, int, int, int]
    edges: np.ndarray
    preview: np.ndarray
    ad_matches: int = 0
    extra: bool = False
    alone_seconds: float = 0.0
    gone_seconds: float = 0.0
    saved_seconds: float = 0.0

    @property
    def trusted(self) -> bool:
        """An extra that outlasts every other sign of the game is probably on screen during ads too."""
        return not self.extra or self.alone_seconds < ALONE_LIMIT or self.gone_seconds >= self.alone_seconds

    def __post_init__(self):
        self.directed = directed_edges(self.preview)
        self.support = (self.edges > 0).astype(np.float32)

    def score(self, frame: np.ndarray) -> float:
        """Match against directed_edges of the flattened view.

        A wide bug is matched in pieces, each free to shift a little, so slightly wrong TV corners don't matter.
        """
        x, y, w, h = self.box
        small = w < SMALL_WIDTH
        pieces = 1 if small else PIECES
        cuts = [round(w * i / pieces) for i in range(pieces + 1)]
        scores = [
            _best_match(frame, (x + left, y, right - left, h), self.directed[:, left:right], self.support[:, left:right])
            for left, right in zip(cuts, cuts[1:])
            if self.support[:, left:right].any()
        ]
        score = float(np.mean(scores)) if scores else 0.0
        # A small overlay resembles other text by chance more often, so it has to match better for the same score.
        return max(0.0, 1 - SMALL_PENALTY * (1 - score)) if small else score


def _ticker_rows(static: np.ndarray) -> np.ndarray:
    """Rows of a news ticker: still edges at both sides of the screen and across much of the middle.

    The band grows through neighboring rows that reach both sides, then on to the nearest screen edge.
    """
    height, width = static.shape
    side = int(width * TICKER_SIDE)
    both_sides = (static[:, :side].any(axis=1) & static[:, -side:].any(axis=1)).astype(np.uint8)
    both_sides = cv2.morphologyEx(both_sides.reshape(-1, 1), cv2.MORPH_CLOSE, np.ones((5, 1), np.uint8)).ravel() > 0
    cover = cv2.dilate(static, np.ones((1, 25), np.uint8)).mean(axis=1) > TICKER_COVER
    ticker = np.zeros(height, dtype=bool)
    edges = np.flatnonzero(np.diff(np.concatenate([[0], both_sides.astype(np.int8), [0]])))
    for top, bottom in zip(edges[::2], edges[1::2]):
        if cover[top:bottom].any():
            if top + bottom > height:
                ticker[max(0, top - 2):] = True
            else:
                ticker[:bottom + 2] = True
    return ticker


def _ticker_mask(static: np.ndarray) -> np.ndarray:
    """The ticker's pixels, at whichever tilt it fills the most rows; wrong TV corners leave it slightly tilted."""
    height, width = static.shape
    best, best_rows = np.zeros_like(static), 0
    for tilt in TICKER_TILTS:
        shear = np.float32([[1, 0, 0], [tilt / width, 1, -tilt / 2]])
        level = cv2.warpAffine(static, shear, (width, height), flags=cv2.INTER_NEAREST)
        rows = _ticker_rows(level)
        if rows.sum() > best_rows:
            band = np.repeat(rows.astype(np.uint8).reshape(-1, 1), width, axis=1)
            best_rows = rows.sum()
            best = cv2.warpAffine(band, shear, (width, height), flags=cv2.INTER_NEAREST | cv2.WARP_INVERSE_MAP,
                                  borderMode=cv2.BORDER_REPLICATE)
    return best


def learn_overlays(flats: list[np.ndarray], name: str) -> list[BugTemplate]:
    """Finds the overlays that stay put while the game moves underneath: the score bug first, then a corner logo.

    A pixel counts as still when it matches the median in most frames, so the bug may
    disappear for part of the window. News tickers are left out.
    """
    if len(flats) < MIN_LEARN_FRAMES:
        return []
    grays = np.stack([cv2.cvtColor(f, cv2.COLOR_BGR2GRAY).astype(np.float32) for f in flats])
    median = np.median(grays, axis=0)
    still_share = (np.abs(grays - median) < STILL_TOLERANCE).mean(axis=0)
    edges = gradient(median)
    edge_cut = max(float(np.percentile(edges, 90)), 8.0)
    static = ((still_share >= MIN_STILL_SHARE) & (edges > edge_cut)).astype(np.uint8)
    border_x, border_y = int(FLAT_W * 0.02), int(FLAT_H * 0.02)
    static[:border_y, :] = 0
    static[-border_y:, :] = 0
    static[:, :border_x] = 0
    static[:, -border_x:] = 0
    static[_ticker_mask(static) > 0] = 0
    grouped = cv2.dilate(static, cv2.getStructuringElement(cv2.MORPH_RECT, (25, 11)))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(grouped)
    found = []
    for i in range(1, count):
        x, y, w, h, area = stats[i]
        if not (0.003 * FLAT_W * FLAT_H <= w * h <= 0.2 * FLAT_W * FLAT_H) or w > MAX_BUG_WIDTH * FLAT_W or h < MIN_BUG_HEIGHT:
            continue
        own = (static > 0) & (labels == i)
        strength = int(own.sum())
        if strength >= MIN_STRENGTH:
            reaches_side = bool(own[:, [border_x, -border_x - 1]].any())
            found.append((strength, (int(x), int(y), int(w), int(h)), reaches_side))
    found.sort(reverse=True)
    # Networks keep logos clear of the picture's sides; what reaches one is in front of the TV, like a plant.
    logos = [box for _, box, reaches_side in found[1:] if in_corner(box) and not reaches_side]
    boxes = [box for _, box, _ in found[:1]] + logos[:1]
    kept = cv2.dilate(static, np.ones((5, 5), np.uint8))
    overlays = []
    for i, (x, y, w, h) in enumerate(boxes):
        area = (slice(y, y + h), slice(x, x + w))
        overlays.append(BugTemplate(
            name=f"{name}-logo" if i else name,
            box=(x, y, w, h),
            edges=(edges[area] * kept[area]).astype(np.float32),
            preview=median[area].astype(np.uint8),
            extra=i > 0,
        ))
    return overlays


def in_corner(box: tuple[int, int, int, int]) -> bool:
    x, y, w, h = box
    return not 0.3 < (x + w / 2) / FLAT_W < 0.7 and not 0.25 < (y + h / 2) / FLAT_H < 0.75


def safe_name(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "-", name.strip()).strip("-").lower()
    return cleaned or "scorebug"


def best_trusted(scores: list[tuple[BugTemplate, float]]) -> tuple[float, str]:
    trusted = [(score, template.name) for template, score in scores if template.trusted]
    return max(trusted, default=(0.0, ""))


class BugLibrary:
    def __init__(self, folder: Path):
        self.folder = folder
        self.templates: list[BugTemplate] = []
        self.reload()

    def reload(self) -> None:
        self.templates = []
        if not self.folder.is_dir():
            return
        for meta_path in sorted(self.folder.glob("*.json")):
            npz_path = meta_path.with_suffix(".npz")
            if not npz_path.exists():
                continue
            meta = json.loads(meta_path.read_text())
            data = np.load(npz_path)
            self.templates.append(
                BugTemplate(
                    name=meta["name"],
                    box=tuple(meta["box"]),
                    edges=data["edges"],
                    preview=data["preview"],
                    ad_matches=meta.get("ad_matches", 0),
                    extra=meta.get("extra", False),
                    alone_seconds=meta.get("alone_seconds", 0.0),
                    gone_seconds=meta.get("gone_seconds", 0.0),
                    saved_seconds=meta.get("alone_seconds", 0.0) + meta.get("gone_seconds", 0.0),
                )
            )

    def add(self, template: BugTemplate) -> str:
        self.folder.mkdir(parents=True, exist_ok=True)
        base = safe_name(template.name)
        stem, n = base, 2
        while (self.folder / f"{stem}.json").exists():
            stem, n = f"{base}-{n}", n + 1
        template.name = stem
        np.savez_compressed(self.folder / f"{stem}.npz", edges=template.edges, preview=template.preview)
        cv2.imwrite(str(self.folder / f"{stem}.png"), template.preview)
        self._save_meta(template)
        self.templates = [*self.templates, template]
        return stem

    def _save_meta(self, template: BugTemplate) -> None:
        meta = {
            "name": template.name,
            "box": list(template.box),
            "ad_matches": template.ad_matches,
            "extra": template.extra,
            "alone_seconds": round(template.alone_seconds, 1),
            "gone_seconds": round(template.gone_seconds, 1),
        }
        path = self.folder / f"{template.name}.json"
        partial = path.with_suffix(".partial")
        partial.write_text(json.dumps(meta))
        partial.replace(path)
        template.saved_seconds = template.alone_seconds + template.gone_seconds

    def get(self, name: str) -> BugTemplate:
        for template in self.templates:
            if template.name == name:
                return template
        raise ValueError(f"No score bug named '{name}'")

    def remove(self, name: str) -> None:
        self.get(name)
        self.templates = [t for t in self.templates if t.name != name]
        for suffix in (".json", ".npz", ".png"):
            (self.folder / f"{name}{suffix}").unlink(missing_ok=True)

    def note_ad(self, frame: np.ndarray, threshold: float) -> list[str]:
        """Counts the bugs that still match while someone says an ad is on; those are likely not score bugs."""
        hits = []
        for template in self.templates:
            if template.score(frame) >= threshold:
                template.ad_matches += 1
                self._save_meta(template)
                hits.append(template.name)
        return hits

    def save_trust(self) -> None:
        for template in self.templates:
            timed = template.alone_seconds + template.gone_seconds
            if template.extra and abs(timed - template.saved_seconds) >= 10:
                self._save_meta(template)

    def scores(self, frame: np.ndarray) -> list[tuple[BugTemplate, float]]:
        return [(template, template.score(frame)) for template in self.templates]

    def best(self, frame: np.ndarray) -> tuple[float, str]:
        return best_trusted(self.scores(frame))
