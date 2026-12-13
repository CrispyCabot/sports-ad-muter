import cv2
import numpy as np

from .sports import SportProfile

HIST_DECAY = 0.995
MIN_OBSERVATIONS = 20
BRIGHTEST_SHARE = 0.9
LINE_MAX_SAT = 110
LINE_CONTRAST = 35


def to_hsv(flat_bgr: np.ndarray) -> np.ndarray:
    """HSV with brightness scaled so the frame's median sits mid-range, so a dim or bright TV reads the same."""
    hsv = cv2.cvtColor(flat_bgr, cv2.COLOR_BGR2HSV)
    median = float(np.median(hsv[:, :, 2]))
    if median > 10:
        hsv[:, :, 2] = np.clip(hsv[:, :, 2].astype(np.float32) * (128.0 / median), 0, 255).astype(np.uint8)
    return hsv


def brightness(flat_bgr: np.ndarray) -> np.ndarray:
    return flat_bgr.max(axis=2)


class FieldModel:
    """Tracks this game's field color, starting from the sport's default range."""

    def __init__(self, sport: SportProfile):
        self.sport = sport
        self.hue_lo, self.hue_hi = sport.field.hue
        self.sat_min = sport.field.sat_min
        self.hist = np.zeros(180, dtype=np.float64)
        self.bright_max = 255
        self.bright_hist = np.zeros(256, dtype=np.float64)
        self.observations = 0

    @property
    def learned(self) -> bool:
        return self.observations >= MIN_OBSERVATIONS

    def observe(self, hsv: np.ndarray, bright: np.ndarray) -> None:
        if not self.sport.field.learn:
            return
        h, w = hsv.shape[:2]
        center = hsv[int(h * 0.15):int(h * 0.78), int(w * 0.05):int(w * 0.95)].reshape(-1, 3)
        usable = center[(center[:, 1] >= 40) & (center[:, 2] >= 40) & (center[:, 2] <= 245)]
        if len(usable) < 500:
            return
        counts = np.bincount(usable[:, 0], minlength=180)[:180].astype(np.float64)
        self.hist = self.hist * HIST_DECAY + counts / len(usable)
        self.observations += 1
        if self.learned:
            self._fit(usable)
        self._fit_brightness(bright[self._field_colored(hsv)])

    def _fit(self, usable: np.ndarray) -> None:
        smooth = np.convolve(np.concatenate([self.hist[-5:], self.hist, self.hist[:5]]), np.ones(5) / 5, "same")[5:-5]
        lowest, highest = self.sport.field.hue
        peak = lowest + int(np.argmax(smooth[lowest:highest + 1]))
        if smooth[peak] <= 0:
            return
        if smooth[max(0, peak - 15):peak + 16].sum() < 0.2 * smooth.sum():
            return
        cutoff = smooth[peak] * 0.2
        lo = peak
        while lo > lowest and smooth[lo - 1] > cutoff and peak - lo < 20:
            lo -= 1
        hi = peak
        while hi < highest and smooth[hi + 1] > cutoff and hi - peak < 20:
            hi += 1
        self.hue_lo, self.hue_hi = max(lowest, lo - 3), min(highest, hi + 3)
        on_field = usable[(usable[:, 0] >= self.hue_lo) & (usable[:, 0] <= self.hue_hi)]
        if len(on_field) > 200:
            self.sat_min = int(max(25, np.percentile(on_field[:, 1], 10) * 0.8))

    def _fit_brightness(self, on_field: np.ndarray) -> None:
        """Sky and graphics in ads can share the grass's hue, but they glow much brighter than grass does."""
        self.bright_hist = self.bright_hist * HIST_DECAY + np.bincount(on_field, minlength=256)
        if self.learned:
            total = np.cumsum(self.bright_hist)
            self.bright_max = int(np.searchsorted(total, BRIGHTEST_SHARE * total[-1]))

    def _field_colored(self, hsv: np.ndarray) -> np.ndarray:
        hue, sat, val = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]
        return (hue >= self.hue_lo) & (hue <= self.hue_hi) & (sat >= self.sat_min) & (val >= 30)

    def mask(self, hsv: np.ndarray, bright: np.ndarray) -> np.ndarray:
        return (self._field_colored(hsv) & (bright <= self.bright_max)).astype(np.uint8)

    def share(self, field_mask: np.ndarray) -> float:
        return float(field_mask.mean())

    def lines(self, hsv: np.ndarray, field_mask: np.ndarray) -> int:
        segments = self.line_segments(hsv, field_mask)
        h, w = field_mask.shape
        distinct = set()
        for x1, y1, x2, y2 in segments:
            angle = int(np.degrees(np.arctan2(y2 - y1, x2 - x1)) // 10)
            offset = int(((x1 + x2) / 2) // (w * 0.05))
            distinct.add((angle, offset))
        return min(len(distinct), 20)

    def line_segments(self, hsv: np.ndarray, field_mask: np.ndarray) -> np.ndarray:
        cfg = self.sport.lines
        if not cfg.enabled or field_mask.mean() < 0.05:
            return np.empty((0, 4), dtype=np.int32)
        w = field_mask.shape[1]
        kernel = np.ones((15, 15), np.uint8)
        # Closing only fills gaps thinner than the kernel, so a mark needs field on both sides to count.
        marks = cv2.morphologyEx(field_mask, cv2.MORPH_CLOSE, kernel) > 0
        contrast = cv2.morphologyEx(hsv[:, :, 2], cv2.MORPH_TOPHAT, kernel)
        white = (marks & (hsv[:, :, 1] < LINE_MAX_SAT) & (contrast > LINE_CONTRAST)).astype(np.uint8) * 255
        found = cv2.HoughLinesP(white, 1, np.pi / 180, threshold=40, minLineLength=int(w * cfg.min_length), maxLineGap=6)
        return np.empty((0, 4), dtype=np.int32) if found is None else found.reshape(-1, 4)
