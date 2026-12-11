import cv2
import numpy as np

FLAT_W, FLAT_H = 640, 360
ANALYSIS_W = 480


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


def _normalize(img: np.ndarray) -> np.ndarray:
    lo, hi = np.percentile(img, [2, 98])
    if hi - lo < 1e-6:
        return np.zeros_like(img, dtype=np.float32)
    return np.clip((img - lo) / (hi - lo), 0, 1).astype(np.float32)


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


def find_screen(frames: list[np.ndarray]) -> np.ndarray | None:
    """Finds the TV's four corners using brightness and, across several frames, motion on the screen."""
    if not frames:
        return None
    h, w = frames[0].shape[:2]
    scale = ANALYSIS_W / w
    small = [
        cv2.cvtColor(cv2.resize(f, (ANALYSIS_W, int(h * scale)), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
        for f in frames
    ]
    stack = np.stack(small).astype(np.float32)
    score = _normalize(stack.mean(axis=0))
    if len(small) > 1:
        score = 0.5 * score + 0.5 * _normalize(stack.std(axis=0))
    score = cv2.GaussianBlur(score, (5, 5), 0)
    _, mask = cv2.threshold((score * 255).astype(np.uint8), 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (9, 9))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel, iterations=2)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    image_area = float(mask.shape[0] * mask.shape[1])
    best, best_area = None, 0.0
    for contour in contours:
        quad = _quad_from_contour(contour)
        if quad is None:
            continue
        quad = order_corners(quad)
        area = cv2.contourArea(quad)
        fill = cv2.contourArea(contour) / max(area, 1.0)
        if fill > 0.8 and area > best_area and _plausible(quad, image_area):
            best, best_area = quad, area
    if best is None:
        return None
    return best / scale


def draw_corners(frame: np.ndarray, corners: np.ndarray | None) -> np.ndarray:
    out = frame.copy()
    if corners is not None:
        pts = order_corners(corners).astype(np.int32)
        cv2.polylines(out, [pts.reshape(-1, 1, 2)], True, (0, 255, 255), 3)
        for i, (x, y) in enumerate(pts):
            cv2.circle(out, (int(x), int(y)), 8, (0, 0, 255), -1)
            cv2.putText(out, str(i + 1), (int(x) + 10, int(y) - 10), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
    return out
