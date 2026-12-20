"""Optional image matching. Coordinates are in original screenshot pixels."""

from dataclasses import dataclass
from pathlib import Path
from math import isfinite
from .ui import Bounds
from .errors import InvalidCoordinate, ObservationError


@dataclass(frozen=True)
class Match:
    bounds: Bounds
    confidence: float

    @property
    def center(self) -> tuple[int, int]:
        l, t, r, b = self.bounds
        return (l + r) // 2, (t + b) // 2


def locate(
    screen: bytes,
    template: bytes | str | Path,
    *,
    threshold: float = 0.95,
    region: Bounds | None = None,
    scales: tuple[float, ...] = (1.0,),
    limit: int = 10,
) -> list[Match]:
    import cv2
    import numpy as np

    def decode(data: bytes):
        im = (
            cv2.imdecode(np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_COLOR)
            if data
            else None
        )
        if im is None:
            raise ObservationError("Invalid image")
        return im

    if not 0 <= threshold <= 1 or limit < 1 or not scales:
        raise ValueError("Invalid threshold, limit or scales")
    scene = decode(screen)
    icon = decode(
        template if isinstance(template, bytes) else Path(template).read_bytes()
    )
    H, W = scene.shape[:2]
    l, t, r, b = region or (0, 0, W, H)
    if not (0 <= l < r <= W and 0 <= t < b <= H):
        raise InvalidCoordinate("Invalid search region")
    hits = []
    for scale in scales:
        if not isfinite(scale) or scale <= 0:
            raise ValueError("Expected positive scale")
        w, h = round(icon.shape[1] * scale), round(icon.shape[0] * scale)
        if not (0 < w <= r - l and 0 < h <= b - t):
            continue
        target = cv2.resize(icon, (w, h))
        diff = cv2.matchTemplate(scene[t:b, l:r], target, cv2.TM_SQDIFF)
        for _ in range(limit):
            value, _, (x, y), _ = cv2.minMaxLoc(diff)
            score = 1 - (max(0, value) / (w * h * 3 * 255**2)) ** 0.5
            if np.array_equal(scene[t + y : t + y + h, l + x : l + x + w], target):
                score = 1.0
            if value >= 1e29 or score < threshold:
                break
            hits.append(Match((l + x, t + y, l + x + w, t + y + h), score))
            diff[
                max(0, y - h // 2) : y + h // 2 + 1, max(0, x - w // 2) : x + w // 2 + 1
            ] = 1e30
    selected: list[Match] = []
    for hit in sorted(hits, key=lambda m: -m.confidence):
        x, y = hit.center
        if not any(
            a <= x < c and d <= y < e for a, d, c, e in (m.bounds for m in selected)
        ):
            selected.append(hit)
            if len(selected) == limit:
                break
    return selected
