import cv2
import numpy as np

TRUE_CORNERS = np.array([[300, 150], [1010, 185], [990, 585], [310, 560]], dtype=np.float32)
BUG_BOX = (40, 300, 230, 36)


def game_screen(t: float, w: int = 640, h: int = 360) -> np.ndarray:
    img = np.zeros((h, w, 3), np.uint8)
    img[:] = (40, 140, 50)
    rng = np.random.default_rng(int(t * 10))
    img = cv2.add(img, rng.integers(0, 25, img.shape, dtype=np.uint8))
    offset = int(t * 37) % 80
    for x in range(-80 + offset, w + 80, 80):
        cv2.line(img, (x, 20), (x + 40, h - 60), (235, 235, 235), 3)
    for i in range(8):
        cx = int((i * 83 + t * 60 * (1 + i % 3)) % w)
        cy = 80 + (i * 41) % 180
        cv2.circle(img, (cx, cy), 9, (20, 20, 160) if i % 2 else (230, 230, 230), -1)
    x, y, bw, bh = BUG_BOX
    cv2.rectangle(img, (x, y), (x + bw, y + bh), (30, 30, 30), -1)
    cv2.rectangle(img, (x, y), (x + 60, y + bh), (0, 80, 200), -1)
    cv2.putText(img, "CIN 14  PIT 7", (x + 66, y + 25), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
    cv2.putText(img, "Q2", (x + 8, y + 25), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
    return img


def ad_screen(t: float, w: int = 640, h: int = 360) -> np.ndarray:
    img = np.zeros((h, w, 3), np.uint8)
    phase = int(t * 3) % 3
    colors = [(30, 60, 200), (200, 120, 40), (160, 40, 160)]
    img[:] = colors[phase]
    for i in range(6):
        cx = int((i * 97 + t * 90) % w)
        cv2.rectangle(img, (cx, 40 + i * 45), (cx + 70, 80 + i * 45), (240, 240, 240), -1)
    cv2.putText(img, "BUY NOW", (int(150 + 40 * np.sin(t)), 200), cv2.FONT_HERSHEY_SIMPLEX, 2, (255, 255, 255), 4)
    return img


def film(screen: np.ndarray, size=(1280, 720), corners=TRUE_CORNERS, seed: int = 0) -> np.ndarray:
    w, h = size
    room = np.full((h, w, 3), 35, np.uint8)
    rng = np.random.default_rng(seed)
    room = cv2.add(room, rng.integers(0, 10, room.shape, dtype=np.uint8))
    sh, sw = screen.shape[:2]
    src = np.array([[0, 0], [sw - 1, 0], [sw - 1, sh - 1], [0, sh - 1]], dtype=np.float32)
    matrix = cv2.getPerspectiveTransform(src, corners.astype(np.float32))
    warped = cv2.warpPerspective(screen, matrix, (w, h))
    mask = cv2.warpPerspective(np.full((sh, sw), 255, np.uint8), matrix, (w, h))
    room[mask > 0] = warped[mask > 0]
    return room
