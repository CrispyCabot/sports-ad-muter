import cv2
import numpy as np

ROOM_W = 640
EDGE_LIMIT = 150.0
MIN_RESPONSE = 0.3


class RoomReference:
    """Measures how far the camera has moved by lining up the still room around the TV with an earlier picture."""

    def __init__(self, frame: np.ndarray, corners: np.ndarray):
        h, w = frame.shape[:2]
        self.scale = w / ROOM_W
        self.size = (ROOM_W, int(round(h / self.scale)))
        tv = np.round(corners / self.scale).astype(np.int32)
        mask = cv2.fillConvexPoly(np.zeros(self.size[::-1], np.uint8), tv, 1)
        self.tv = cv2.dilate(mask, np.ones((15, 15), np.uint8)) > 0
        self.window = cv2.createHanningWindow(self.size, cv2.CV_32F)
        self.reference = self._room(frame)

    def _room(self, frame: np.ndarray) -> np.ndarray:
        gray = cv2.cvtColor(cv2.resize(frame, self.size, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
        edges = cv2.magnitude(cv2.Sobel(gray, cv2.CV_32F, 1, 0), cv2.Sobel(gray, cv2.CV_32F, 0, 1))
        edges = np.minimum(edges, EDGE_LIMIT)
        edges[self.tv] = 0
        return edges

    def shift(self, frame: np.ndarray) -> np.ndarray | None:
        moved, response = cv2.phaseCorrelate(self.reference, self._room(frame), self.window)
        return np.array(moved, dtype=np.float32) * self.scale if response >= MIN_RESPONSE else None
