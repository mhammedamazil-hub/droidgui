import pytest
from droidgui.vision import locate

cv = pytest.importorskip("cv2")
import numpy as np


def encode(im):
    return cv.imencode(".png", im)[1].tobytes()


def test_match():
    icon = np.random.default_rng(2).integers(50, 220, (9, 11, 3), dtype=np.uint8)
    screen = np.zeros((90, 180, 3), np.uint8)
    screen[20:29, 45:56] = icon
    screen[51:60, 110:121] = icon + 5
    hits = locate(encode(screen), encode(icon), region=(30, 15, 140, 80))
    assert [h.center for h in hits] == [(50, 24), (115, 55)]
    assert hits[0].confidence == 1 > hits[1].confidence > 0.97
    assert len(locate(encode(screen), encode(icon), threshold=0.99)) == 1
    screen[60:78, 10:32] = cv.resize(icon, (22, 18))
    assert locate(encode(screen), encode(icon), scales=(2,))[0].center == (21, 69)
