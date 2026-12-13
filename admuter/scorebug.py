import json
import re
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from .screen import FLAT_H, FLAT_W

SCALES = (0.9, 1.0, 1.1)
SEARCH_MARGIN = 0.06
MIN_LEARN_FRAMES = 8
STILL_TOLERANCE = 14.0
MIN_STILL_SHARE = 0.6
MAX_BUG_WIDTH = 0.8
TICKER_COVER = 0.65


def gradient(flat_bgr: np.ndarray) -> np.ndarray:
    gray = cv2.cvtColor(flat_bgr, cv2.COLOR_BGR2GRAY) if flat_bgr.ndim == 3 else flat_bgr
    gray = cv2.GaussianBlur(gray.astype(np.float32), (5, 5), 0)
    gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
    return cv2.magnitude(gx, gy)


@dataclass
class BugTemplate:
    name: str
    box: tuple[int, int, int, int]
    edges: np.ndarray
    preview: np.ndarray
    ad_matches: int = 0

    def score(self, frame_edges: np.ndarray) -> float:
        x, y, w, h = self.box
        mx, my = int(FLAT_W * SEARCH_MARGIN), int(FLAT_H * SEARCH_MARGIN)
        x0, y0 = max(0, x - mx), max(0, y - my)
        x1, y1 = min(FLAT_W, x + w + mx), min(FLAT_H, y + h + my)
        window = frame_edges[y0:y1, x0:x1]
        best = 0.0
        for scale in SCALES:
            tw, th = max(4, int(round(w * scale))), max(4, int(round(h * scale)))
            if tw > window.shape[1] or th > window.shape[0]:
                continue
            template = cv2.resize(self.edges, (tw, th), interpolation=cv2.INTER_AREA)
            if template.std() < 1e-6:
                continue
            result = cv2.matchTemplate(window, template, cv2.TM_CCOEFF_NORMED)
            best = max(best, float(np.nan_to_num(result).max()))
        return best


def _ticker_rows(static: np.ndarray) -> np.ndarray:
    """Rows where still edges run across most of the screen, like a news ticker under the score bug."""
    cover = cv2.dilate(static, np.ones((1, 25), np.uint8)).mean(axis=1) > TICKER_COVER
    return cv2.dilate(cover.astype(np.uint8).reshape(-1, 1), np.ones((5, 1), np.uint8)).ravel() > 0


def learn(flats: list[np.ndarray], name: str) -> BugTemplate | None:
    """Finds the overlay that stays put while the game moves underneath it.

    A pixel counts as still when it matches the median in most frames, so the bug may
    disappear for part of the window. Overlays spanning nearly the full width are tickers.
    """
    if len(flats) < MIN_LEARN_FRAMES:
        return None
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
    static[_ticker_rows(static)] = 0
    grouped = cv2.dilate(static, cv2.getStructuringElement(cv2.MORPH_RECT, (25, 11)))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(grouped)
    best, best_strength = None, 0
    for i in range(1, count):
        x, y, w, h, area = stats[i]
        if not (0.003 * FLAT_W * FLAT_H <= w * h <= 0.2 * FLAT_W * FLAT_H) or w > MAX_BUG_WIDTH * FLAT_W:
            continue
        strength = int(static[labels == i].sum())
        if strength > best_strength:
            best, best_strength = (int(x), int(y), int(w), int(h)), strength
    if best is None or best_strength < 120:
        return None
    x, y, w, h = best
    keep = cv2.dilate(static, np.ones((5, 5), np.uint8))[y:y + h, x:x + w]
    template_edges = edges[y:y + h, x:x + w] * keep
    preview = median[y:y + h, x:x + w].astype(np.uint8)
    return BugTemplate(name=name, box=best, edges=template_edges.astype(np.float32), preview=preview)


def safe_name(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "-", name.strip()).strip("-").lower()
    return cleaned or "scorebug"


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
        meta = {"name": template.name, "box": list(template.box), "ad_matches": template.ad_matches}
        (self.folder / f"{template.name}.json").write_text(json.dumps(meta))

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

    def note_ad(self, frame_edges: np.ndarray, threshold: float) -> list[str]:
        """Counts the bugs that still match while someone says an ad is on; those are likely not score bugs."""
        hits = []
        for template in self.templates:
            if template.score(frame_edges) >= threshold:
                template.ad_matches += 1
                self._save_meta(template)
                hits.append(template.name)
        return hits

    def best(self, frame_edges: np.ndarray) -> tuple[float, str]:
        best_score, best_name = 0.0, ""
        for template in self.templates:
            score = template.score(frame_edges)
            if score > best_score:
                best_score, best_name = score, template.name
        return best_score, best_name
