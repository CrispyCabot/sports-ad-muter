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


CAMERA_GREEN = (112, 130, 24)


TICKER_HEIGHT = 52
TICKER_BUG_BOX = (BUG_BOX[0], BUG_BOX[1] - 30, BUG_BOX[2], BUG_BOX[3])


def ticker(img: np.ndarray, t: float) -> np.ndarray:
    """A news ticker across the bottom: tall blocks at both ends and a line of text between them."""
    h, w = img.shape[:2]
    top = h - TICKER_HEIGHT
    img[top:] = (60, 20, 10)
    for x, label in ((14, "WK 14"), (84, "BEARS"), (500, "TODAY"), (570, "NFL")):
        cv2.rectangle(img, (x, top + 1), (x + 56, h - 24), (230, 150, 90), -1)
        cv2.putText(img, label, (x + 4, top + 23), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1)
    cv2.putText(img, "LIONS NOTES  LEAD THE NFL IN YARDS", (150, top + 23), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
    cv2.putText(img, "SEEK THEIR FIRST 9 GAME WIN STREAK", (20, h - 9), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1)
    return img


def ticker_game(t: float) -> np.ndarray:
    game = game_screen(t)
    game[:-30] = game[30:].copy()
    return ticker(game, t)


def busy_screen(t: float, w: int = 640, h: int = 360) -> np.ndarray:
    """A crowd or close-up shot: hard edges everywhere and no field."""
    rng = np.random.default_rng(int(t * 10))
    small = rng.choice(np.array([0, 255], np.uint8), (h // 12, w // 12, 1))
    return cv2.resize(np.repeat(small, 3, axis=2), (w, h), interpolation=cv2.INTER_NEAREST)


def copy_bug(source: np.ndarray, target: np.ndarray) -> np.ndarray:
    x, y, w, h = BUG_BOX
    target[y:y + h + 1, x:x + w + 1] = source[y:y + h + 1, x:x + w + 1]
    return target


def living_room(screen: np.ndarray, t: float, corners=TRUE_CORNERS) -> np.ndarray:
    """The TV on a dark wall beside a bright doorway, with a lamp, a framed picture and a busy PC monitor."""
    frame = film(screen, corners=corners, seed=int(t * 10))
    tv = cv2.fillConvexPoly(np.zeros(frame.shape[:2], np.uint8), corners.astype(np.int32), 1)
    room = frame.copy()
    cv2.fillConvexPoly(room, np.array([[975, 0], [1279, 0], [1279, 719], [1030, 719]]), (190, 205, 210))
    cv2.rectangle(room, (0, 590), (1279, 719), (185, 195, 200), -1)
    cv2.rectangle(room, (60, 120), (220, 260), (200, 200, 200), -1)
    cv2.rectangle(room, (40, 420), (240, 540), (int(120 + 100 * np.sin(t * 3)), 90, 40), -1)
    room[tv > 0] = frame[tv > 0]
    return room


def moved_camera(frame: np.ndarray, dx: float, dy: float) -> np.ndarray:
    h, w = frame.shape[:2]
    return cv2.warpAffine(frame, np.float32([[1, 0, dx], [0, 1, dy]]), (w, h), borderMode=cv2.BORDER_REPLICATE)


def corner_logo(img: np.ndarray) -> np.ndarray:
    cv2.putText(img, "TV SPORTS", (525, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 2)
    cv2.putText(img, "WEEK 13", (540, 44), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 2)
    return img


def plant(img: np.ndarray) -> np.ndarray:
    """Leaves hanging in front of the TV's upper left corner, reaching in from outside the screen."""
    for i, x in enumerate(range(0, 91, 15)):
        tip = (x + (-8, 6, 10)[i % 3], (40, 52, 46)[i % 3])
        cv2.fillPoly(img, [np.array([(x - 6, 0), tip, (x + 6, 0)], np.int32)], (10, 25, 15))
    return img
