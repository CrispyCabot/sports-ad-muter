import cv2
import numpy as np

from admuter.detector import Detector
from admuter.scorebug import BugLibrary, gradient, learn
from admuter.screen import find_screen, order_corners, warp
from admuter.sports import load_sport
from synthetic import BUG_BOX, TRUE_CORNERS, ad_screen, film, game_screen


def test_finds_tv_corners():
    frames = [film(game_screen(i * 0.4), seed=i) for i in range(15)]
    corners = find_screen(frames)
    assert corners is not None
    assert np.abs(order_corners(corners) - TRUE_CORNERS).max() < 10


def test_finds_tv_from_one_frame():
    corners = find_screen([film(game_screen(1.0))])
    assert corners is not None
    assert np.abs(order_corners(corners) - TRUE_CORNERS).max() < 10


def _flats(screen_fn, times):
    return [warp(film(screen_fn(t), seed=int(t * 10)), TRUE_CORNERS) for t in times]


def test_learns_and_matches_score_bug(tmp_path):
    template = learn(_flats(game_screen, np.arange(0, 12, 0.5)), "test")
    assert template is not None
    x, y, w, h = template.box
    bx, by, bw, bh = BUG_BOX
    overlap_w = min(x + w, bx + bw) - max(x, bx)
    overlap_h = min(y + h, by + bh) - max(y, by)
    assert overlap_w > 0.7 * bw and overlap_h > 0.7 * bh

    library = BugLibrary(tmp_path)
    library.add(template)
    reloaded = BugLibrary(tmp_path)
    game_scores = [reloaded.best(gradient(f))[0] for f in _flats(game_screen, [20.1, 31.7, 44.2])]
    ad_scores = [reloaded.best(gradient(f))[0] for f in _flats(ad_screen, [1.0, 5.3, 9.9])]
    assert min(game_scores) > 0.6
    assert max(ad_scores) < 0.4


def test_field_share_and_lines(tmp_path):
    detector = Detector(load_sport("football"), BugLibrary(tmp_path))
    game = detector.analyze(_flats(game_screen, [3.0])[0], 0)
    ad = detector.analyze(_flats(ad_screen, [3.0])[0], 0)
    assert game.field_share > 0.5
    assert game.lines >= 2
    assert ad.field_share < 0.1


def _ticker_screen(t):
    img = game_screen(t)
    img[325:350, 8:632] = (90, 20, 20)
    cv2.putText(img, "NFL NETWORK  LATEST NEWS", (20, 343), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
    return img


def test_learn_skips_full_width_ticker_and_tolerates_hidden_bug():
    times = np.arange(0, 15, 0.5)
    flats = [warp(film(_ticker_screen(t) if i % 4 else ad_screen(t), seed=i), TRUE_CORNERS) for i, t in enumerate(times)]
    template = learn(flats, "test")
    assert template is not None
    x, y, w, h = template.box
    bx, by, bw, bh = BUG_BOX
    assert w < 0.8 * 640
    assert min(x + w, bx + bw) - max(x, bx) > 0.7 * bw


def test_delete_and_ad_matches(tmp_path):
    template = learn(_flats(game_screen, np.arange(0, 12, 0.5)), "cbs")
    library = BugLibrary(tmp_path)
    name = library.add(template)
    assert library.note_ad(gradient(_flats(game_screen, [30.0])[0]), 0.5) == [name]
    assert BugLibrary(tmp_path).templates[0].ad_matches == 1
    library.remove(name)
    assert not BugLibrary(tmp_path).templates
    assert not list(tmp_path.iterdir())
