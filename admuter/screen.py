import cv2
import numpy as np

from .follow import RoomReference

FLAT_W, FLAT_H = 640, 360
ANALYSIS_W = 480
FIND_FRAMES = 15
MOVE_LOOKS = 24
SETTLE_LOOKS = 3
KEPT_LOOKS = 9
MOTION = 6.0
FOLLOW_SECONDS = 0.6


def order_corners(points: np.ndarray) -> np.ndarray:
    pts = np.asarray(points, dtype=np.float32).reshape(4, 2)
    s = pts.sum(axis=1)
    d = np.diff(pts, axis=1).ravel()
    return np.array(
        [pts[np.argmin(s)], pts[np.argmin(d)], pts[np.argmax(s)], pts[np.argmax(d)]],
        dtype=np.float32,
    )


def warp(frame: np.ndarray, corners: np.ndarray) -> np.ndarray:
    dst = np.array([[0, 0], [FLAT_W - 1, 0], [FLAT_W - 1, FLAT_H - 1], [0, FLAT_H - 1]], dtype=np.float32)
    matrix = cv2.getPerspectiveTransform(order_corners(corners), dst)
    return cv2.warpPerspective(frame, matrix, (FLAT_W, FLAT_H), flags=cv2.INTER_AREA)


def _quad_from_contour(contour: np.ndarray) -> np.ndarray | None:
    hull = cv2.convexHull(contour)
    perimeter = cv2.arcLength(hull, True)
    for eps in np.linspace(0.01, 0.08, 15):
        approx = cv2.approxPolyDP(hull, eps * perimeter, True)
        if len(approx) == 4:
            return approx.reshape(4, 2).astype(np.float32)
        if len(approx) < 4:
            break
    return cv2.boxPoints(cv2.minAreaRect(hull)).astype(np.float32)


def _plausible(quad: np.ndarray, image_area: float) -> bool:
    if not cv2.isContourConvex(quad.reshape(-1, 1, 2).astype(np.int32)):
        return False
    area = cv2.contourArea(quad)
    if area < 0.02 * image_area:
        return False
    tl, tr, br, bl = quad
    width = (np.linalg.norm(tr - tl) + np.linalg.norm(br - bl)) / 2
    height = (np.linalg.norm(bl - tl) + np.linalg.norm(br - tr)) / 2
    return height > 0 and 1.0 <= width / height <= 2.6


def _straighten(quad: np.ndarray, contour: np.ndarray) -> np.ndarray:
    """Refits each side to the outline's middle stretch, so a plant or trim touching the TV doesn't pull a corner."""
    points = contour.reshape(-1, 2).astype(np.float32)
    sides = []
    for a, b in zip(quad, np.roll(quad, -1, axis=0)):
        length = float(np.linalg.norm(b - a))
        if length < 1:
            return quad
        along = (b - a) / length
        position = (points - a) @ along
        distance = np.abs((points - a) @ np.array([-along[1], along[0]]))
        near = points[(position > 0.1 * length) & (position < 0.9 * length) & (distance < 0.06 * length)]
        if len(near) >= 10:
            vx, vy, x, y = cv2.fitLine(near, cv2.DIST_HUBER, 0, 0.01, 0.01).ravel()
            sides.append((np.array([x, y]), np.array([vx, vy])))
        else:
            sides.append((a, along))
    corners = []
    for (p1, d1), (p2, d2) in zip([sides[-1], *sides[:-1]], sides):
        system = np.array([d1, -d2]).T
        if abs(np.linalg.det(system)) < 0.1:
            return quad
        corners.append(p1 + np.linalg.solve(system, p2 - p1)[0] * d1)
    return np.array(corners, dtype=np.float32)


def _quad_mask(quad: np.ndarray, shape: tuple[int, int]) -> np.ndarray:
    return cv2.fillConvexPoly(np.zeros(shape, np.uint8), np.round(quad).astype(np.int32), 1)


def _rate_screen(contour: np.ndarray, moving: np.ndarray | None, shape: tuple[int, int]) -> tuple[float, np.ndarray | None]:
    h, w = shape
    quad = _straighten(order_corners(_quad_from_contour(contour)), contour)
    if not _plausible(quad, float(h * w)):
        return 0.0, None
    if quad.min() < 2 or quad[:, 0].max() > w - 3 or quad[:, 1].max() > h - 3:
        return 0.0, None
    inside = _quad_mask(quad, shape)
    outline = cv2.drawContours(np.zeros(shape, np.uint8), [contour], -1, 1, -1)
    fit = float((inside & outline).sum() / max(1, (inside | outline).sum()))
    if fit < 0.85:
        return 0.0, None
    motion = 1.0
    if moving is not None:
        ring = cv2.dilate(inside, np.ones((13, 13), np.uint8)) - cv2.dilate(inside, np.ones((5, 5), np.uint8))
        within = float(moving[inside > 0].mean())
        motion = within - (float(moving[ring > 0].mean()) if ring.any() else 0.0)
        if within < 0.5 or motion < 0.3:
            return 0.0, None
    tl, tr, br, bl = quad
    width = np.linalg.norm(tr - tl) + np.linalg.norm(br - bl)
    height = np.linalg.norm(bl - tl) + np.linalg.norm(br - tr)
    off_shape = np.log(width / height / (16 / 9)) / 0.2
    return float(inside.sum() * fit ** 2 * motion / (1 + off_shape ** 2)), quad


def find_screen(frames: list[np.ndarray]) -> np.ndarray | None:
    """Finds the TV's four corners: the largest 16:9-like shape whose picture changes while its surroundings don't."""
    if not frames:
        return None
    h, w = frames[0].shape[:2]
    scale = ANALYSIS_W / w
    small = [cv2.resize(f, (ANALYSIS_W, int(h * scale)), interpolation=cv2.INTER_AREA) for f in frames]
    stack = np.stack(small).astype(np.float32)
    mean = stack.mean(axis=0)
    maps = [(mean.max(axis=2), range(60, 230, 15)), (mean.max(axis=2) - mean.min(axis=2), (25, 40, 60, 80))]
    moving = None
    if len(small) > 1:
        change = stack.std(axis=0).max(axis=2)
        moving = change > MOTION
        maps.append((change, (3, 5, 8, 12, 18, 25)))
    best, best_rating = None, 0.0
    min_area = 0.02 * mean.shape[0] * mean.shape[1]
    for values, thresholds in maps:
        for threshold in thresholds:
            for size in (3, 9):
                mask = cv2.morphologyEx((values > threshold).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((size, size), np.uint8))
                mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((7, 7), np.uint8))
                contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
                for contour in contours:
                    if cv2.contourArea(contour) < min_area:
                        continue
                    rating, quad = _rate_screen(contour, moving, mean.shape[:2])
                    if rating > best_rating:
                        best, best_rating = quad, rating
    return None if best is None else best / scale


def _same_place(old: np.ndarray, new: np.ndarray, shape: tuple[int, int]) -> bool:
    """True for a small shift or a better fit, False for another screen or a picture shrunk inside the TV."""
    a, b = _quad_mask(order_corners(old), shape), _quad_mask(order_corners(new), shape)
    return (a & b).sum() > 0.6 * (a | b).sum() and b.sum() > 0.93 * a.sum()


class ScreenTracker:
    """Keeps the TV's corners current: finds them now and then, and follows camera movement in between.

    A very different spot is only believed after MOVE_LOOKS looks in a row agree on it.
    """

    def __init__(self, refind_seconds: float):
        self.refind_seconds = refind_seconds
        self.reset()

    def reset(self) -> None:
        self.corners: np.ndarray | None = None
        self.pinned = False
        self.base: np.ndarray | None = None
        self.room: RoomReference | None = None
        self.shift = np.zeros(2, np.float32)
        self.following = False
        self.followed_at = float("-inf")
        self.settled_at: float | None = None
        self.recent: list[np.ndarray] = []
        self.agreeing: list[np.ndarray] = []
        self.new_looks = 0
        self.elsewhere: np.ndarray | None = None
        self.elsewhere_looks = 0
        self.looked = False

    def pin(self, corners: np.ndarray) -> None:
        """Uses corners set by hand instead of finding them."""
        self.reset()
        self.pinned = True
        self.base = self.corners = order_corners(corners)

    def find_progress(self) -> float | None:
        """How far the first find has got, from 0 to 1, or None once the corners are settled or pinned."""
        if self.pinned or self.settled_at is not None:
            return None
        return min(1.0, (self.new_looks * FIND_FRAMES + len(self.recent)) / (SETTLE_LOOKS * FIND_FRAMES))

    def update(self, frame: np.ndarray, now: float) -> np.ndarray | None:
        self._follow(frame, now)
        if self.pinned or (self.settled_at is not None and now - self.settled_at <= self.refind_seconds):
            return self.corners
        self.recent.append(frame)
        if len(self.recent) < FIND_FRAMES:
            return self.corners
        found = find_screen(self.recent)
        self.recent = []
        self.looked = True
        if found is not None:
            self._consider(order_corners(found), frame, now)
        return self.corners

    def _follow(self, frame: np.ndarray, now: float) -> None:
        if self.base is None or now - self.followed_at < FOLLOW_SECONDS:
            return
        self.followed_at = now
        if self.room is None:
            self.room = RoomReference(frame, self.base)
            return
        shift = self.room.shift(frame)
        self.following = shift is not None
        if shift is not None:
            self.shift = shift
            self.corners = self.base + shift

    def _place(self, corners: np.ndarray, frame: np.ndarray) -> None:
        self.base = self.corners = corners
        self.shift = np.zeros(2, np.float32)
        self.room = RoomReference(frame, corners)

    def _consider(self, found: np.ndarray, frame: np.ndarray, now: float) -> None:
        shape = frame.shape[:2]
        if self.corners is not None and not _same_place(self.corners, found, shape):
            again = self.elsewhere is not None and _same_place(self.elsewhere, found, shape)
            self.elsewhere_looks = self.elsewhere_looks + 1 if again else 1
            self.elsewhere = found
            if self.elsewhere_looks < MOVE_LOOKS:
                return
            self.corners = None
        if self.corners is None:
            self._place(found, frame)
            self.agreeing, self.new_looks = [], 0
        self.elsewhere, self.elsewhere_looks = None, 0
        self.agreeing = [*self.agreeing, found - self.shift][-KEPT_LOOKS:]
        self.new_looks += 1
        if self.new_looks >= SETTLE_LOOKS:
            # Without a recognizable room the shift is unknown, so older looks may be out of date.
            looks = self.agreeing if self.following else self.agreeing[-SETTLE_LOOKS:]
            self.agreeing = [look + self.shift for look in looks]
            self._place(np.median(self.agreeing, axis=0).astype(np.float32), frame)
            self.settled_at, self.new_looks = now, 0


def draw_corners(frame: np.ndarray, corners: np.ndarray | None) -> np.ndarray:
    out = frame.copy()
    if corners is not None:
        pts = order_corners(corners).astype(np.int32)
        cv2.polylines(out, [pts.reshape(-1, 1, 2)], True, (0, 255, 255), 3)
        for i, (x, y) in enumerate(pts):
            cv2.circle(out, (int(x), int(y)), 8, (0, 0, 255), -1)
            cv2.putText(out, str(i + 1), (int(x) + 10, int(y) - 10), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
    return out
