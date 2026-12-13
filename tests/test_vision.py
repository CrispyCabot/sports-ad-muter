from dataclasses import replace

import cv2
import numpy as np

from admuter.detector import Detector
from admuter.field import FieldModel, brightness, to_hsv
from admuter.scorebug import BugLibrary, directed_edges, learn_overlays
from admuter.screen import MOVE_LOOKS, ScreenTracker, find_screen, order_corners, warp
from admuter.sports import load_sport
from synthetic import (BUG_BOX, CAMERA_GREEN, TICKER_BUG_BOX, TRUE_CORNERS, ad_screen, busy_screen, copy_bug, corner_logo,
                       film, game_screen, living_room, moved_camera, plant, ticker_game)


def learn(flats, name):
    overlays = learn_overlays(flats, name)
    return overlays[0] if overlays else None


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
    game_scores = [max(score for _, score in reloaded.scores(directed_edges(f))) for f in _flats(game_screen, [20.1, 31.7, 44.2])]
    ad_scores = [max(score for _, score in reloaded.scores(directed_edges(f))) for f in _flats(ad_screen, [1.0, 5.3, 9.9])]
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
    assert library.note_ad(directed_edges(_flats(game_screen, [30.0])[0])) == [name]
    assert BugLibrary(tmp_path).templates[0].ad_matches == 1
    library.remove(name)
    assert not BugLibrary(tmp_path).templates
    assert not list(tmp_path.iterdir())


def _overlap(box):
    x, y, w, h = box
    bx, by, bw, bh = TICKER_BUG_BOX
    return (min(x + w, bx + bw) - max(x, bx)) / bw, (min(y + h, by + bh) - max(y, by)) / bh


def test_learn_separates_score_bug_from_touching_ticker():
    template = learn(_flats(ticker_game, np.arange(0, 15, 0.5)), "test")
    assert template is not None
    across, down = _overlap(template.box)
    assert across > 0.7 and down > 0.6
    assert template.box[3] < 1.4 * TICKER_BUG_BOX[3]


def test_learn_never_returns_the_ticker():
    def hidden_bug(t):
        screen = ticker_game(t)
        x, y, w, h = TICKER_BUG_BOX
        screen[y:y + h + 1, x:x + w + 1] = screen[y - 60:y - 60 + h + 1, x:x + w + 1]
        return screen

    assert learn(_flats(hidden_bug, np.arange(0, 15, 0.5)), "test") is None


def test_score_bug_matches_over_a_busy_picture():
    template = learn(_flats(game_screen, np.arange(0, 12, 0.5)), "test")
    over_crowd = [template.score(directed_edges(f)) for f in
                  _flats(lambda t: copy_bug(game_screen(t), busy_screen(t)), [20.1, 31.7, 44.2])]
    crowd_only = [template.score(directed_edges(f)) for f in _flats(busy_screen, [20.1, 31.7, 44.2])]
    assert min(over_crowd) > 0.6
    assert max(crowd_only) < 0.45


def test_default_field_range_covers_grass_as_the_camera_sees_it():
    field = FieldModel(load_sport("football"))
    for hue in (76, 85, 94, 98):
        patch = cv2.cvtColor(np.full((360, 640, 3), (hue, 180, 128), np.uint8), cv2.COLOR_HSV2BGR)
        assert field.share(field.mask(to_hsv(patch), brightness(patch))) == 1.0


def test_learned_field_leaves_out_blue_and_cyan():
    rng = np.random.default_rng(1)
    hsv = np.zeros((360, 640, 3), np.uint8)
    hsv[:] = (0, 180, 128)
    hsv[:, :, 0] = np.clip(rng.normal(88, 4, (360, 640)), 76, 94)
    hsv[:, 380:, 0] = rng.integers(96, 112, (360, 260))
    field = FieldModel(load_sport("football"))
    for _ in range(30):
        field.observe(hsv, _evenly(128))
    assert field.learned
    assert field.share(field.mask(_solid_hsv(86), _evenly(128))) == 1.0
    assert field.share(field.mask(_solid_hsv(105), _evenly(128))) == 0.0


def _solid_hsv(hue):
    return np.full((360, 640, 3), (hue, 180, 128), np.uint8)


def _evenly(value):
    return np.full((360, 640), value, np.uint8)


def test_learned_field_leaves_out_the_same_color_when_much_brighter():
    grass = np.random.default_rng(1).integers(150, 230, (360, 640)).astype(np.uint8)
    field = FieldModel(load_sport("football"))
    assert field.share(field.mask(_solid_hsv(94), _evenly(255))) == 1.0
    for _ in range(30):
        field.observe(_solid_hsv(94), grass)
    assert field.share(field.mask(_solid_hsv(94), grass)) > 0.85
    assert field.share(field.mask(_solid_hsv(94), _evenly(255))) == 0.0


def test_lines_found_when_grass_color_bleeds_into_them():
    screen = np.full((360, 640, 3), CAMERA_GREEN, np.uint8)
    for x in range(40, 640, 120):
        cv2.line(screen, (x, 20), (x + 60, 290), (185, 190, 120), 3)
    field = FieldModel(load_sport("football"))
    hsv = to_hsv(screen)
    assert field.lines(hsv, field.mask(hsv, brightness(screen))) >= 3


def test_no_lines_on_plain_grass_or_at_its_edge():
    screen = np.full((360, 640, 3), CAMERA_GREEN, np.uint8)
    screen[:120] = (250, 250, 250)
    field = FieldModel(load_sport("football"))
    hsv = to_hsv(screen)
    assert field.lines(hsv, field.mask(hsv, brightness(screen))) == 0


def test_finds_tv_next_to_a_bright_doorway():
    frames = [living_room(game_screen(i * 0.4), i * 0.4) for i in range(15)]
    corners = find_screen(frames)
    assert corners is not None
    assert np.abs(order_corners(corners) - TRUE_CORNERS).max() < 15


def _look(tracker, screen_fn, corners, start, seconds):
    for i in range(int(seconds * 3)):
        t = start + i / 3
        tracker.update(film(screen_fn(t), corners=corners, seed=i), t)


def test_tracker_follows_a_sagging_camera():
    tracker = ScreenTracker(refind_seconds=10)
    _look(tracker, game_screen, TRUE_CORNERS, 0, 16)
    moved = TRUE_CORNERS + np.float32([2, -14])
    _look(tracker, game_screen, moved, 30, 16)
    assert np.abs(order_corners(tracker.corners) - moved).max() < 10


def test_tracker_ignores_a_picture_shrunk_during_ads():
    tracker = ScreenTracker(refind_seconds=10)
    _look(tracker, game_screen, TRUE_CORNERS, 0, 6)
    center = TRUE_CORNERS.mean(axis=0)
    _look(tracker, ad_screen, center + (TRUE_CORNERS - center) * 0.85, 20, 12)
    assert np.abs(order_corners(tracker.corners) - TRUE_CORNERS).max() < 10


def test_tracker_accepts_a_moved_camera_after_repeated_looks():
    tracker = ScreenTracker(refind_seconds=10)
    _look(tracker, game_screen, TRUE_CORNERS, 0, 6)
    moved = TRUE_CORNERS + np.float32([-250, 100])
    _look(tracker, game_screen, moved, 20, 5 * (MOVE_LOOKS + 2))
    assert np.abs(order_corners(tracker.corners) - moved).max() < 10


def test_score_bug_matches_when_corners_are_slightly_off():
    template = learn(_flats(game_screen, np.arange(0, 12, 0.5)), "test")
    off = TRUE_CORNERS + np.float32([[35, 0], [0, 0], [20, 14], [-25, 10]])
    scores = [template.score(directed_edges(warp(film(game_screen(t), seed=1), off))) for t in (20.1, 31.7, 44.2)]
    assert min(scores) > 0.6


def test_score_bug_matches_when_learned_with_corners_set_lower():
    template = learn(_flats(game_screen, np.arange(0, 12, 0.5)), "test")
    lower = TRUE_CORNERS + np.float32([0, 24])
    scores = [template.score(directed_edges(warp(film(game_screen(t), seed=1), lower))) for t in (20.1, 31.7, 44.2)]
    assert min(scores) > 0.6


def test_tracker_is_not_skewed_by_one_bad_look(monkeypatch):
    skewed = TRUE_CORNERS + np.float32([[40, 0], [0, 0], [0, 0], [-40, 0]])
    looks = iter([skewed, TRUE_CORNERS, TRUE_CORNERS + 1])
    monkeypatch.setattr("admuter.screen.find_screen", lambda frames: next(looks))
    tracker = ScreenTracker(refind_seconds=1000)
    frame = np.zeros((720, 1280, 3), np.uint8)
    for i in range(45):
        tracker.update(frame, i / 3)
    assert np.abs(tracker.corners - TRUE_CORNERS).max() <= 1


def test_learn_skips_a_ticker_tilted_by_wrong_corners():
    off = TRUE_CORNERS + np.float32([[0, 0], [0, 0], [0, -18], [0, 18]])
    flats = [warp(film(ticker_game(t), seed=int(t * 10)), off) for t in np.arange(0, 15, 0.5)]
    template = learn(flats, "test")
    assert template is not None
    assert _overlap(template.box)[0] > 0.7
    assert template.box[2] < 1.25 * TICKER_BUG_BOX[2] and template.box[3] < 1.6 * TICKER_BUG_BOX[3]


def test_learn_ignores_a_thin_strip_of_tv_frame():
    def framed(t):
        screen = game_screen(t)
        x, y, w, h = BUG_BOX
        screen[y:y + h + 1, x:x + w + 1] = screen[y - 60:y - 60 + h + 1, x:x + w + 1]
        screen[:10, 100:420] = (90, 120, 160)
        return screen

    assert learn(_flats(framed, np.arange(0, 15, 0.5)), "test") is None


def _watch_room(tracker, shift, start, seconds):
    for i in range(int(seconds * 3)):
        t = start + i / 3
        tracker.update(moved_camera(living_room(game_screen(t), t), *shift), t)


def test_tracker_follows_a_bump_without_waiting_for_the_next_find():
    tracker = ScreenTracker(refind_seconds=10_000)
    _watch_room(tracker, (0, 0), 0, 16)
    before = tracker.corners.copy()
    _watch_room(tracker, (12, -30), 16, 3)
    assert np.abs(tracker.corners - before - np.float32([12, -30])).max() < 2


def test_hand_set_corners_follow_the_camera():
    tracker = ScreenTracker(refind_seconds=10_000)
    tracker.pin(TRUE_CORNERS)
    _watch_room(tracker, (0, 0), 0, 2)
    assert np.abs(tracker.corners - TRUE_CORNERS).max() < 1
    _watch_room(tracker, (-9, 14), 2, 3)
    assert np.abs(tracker.corners - TRUE_CORNERS - np.float32([-9, 14])).max() < 2


def _logo_game(t):
    return corner_logo(game_screen(t))


def test_learns_the_corner_logo_along_with_the_score_bug():
    overlays = learn_overlays(_flats(_logo_game, np.arange(0, 15, 0.5)), "cbs")
    assert [o.name for o in overlays] == ["cbs", "cbs-logo"]
    assert [o.extra for o in overlays] == [False, True]
    x, y, w, h = overlays[1].box
    assert x > 480 and y < 40


def test_a_plant_in_front_of_the_tv_is_not_learned_as_a_logo():
    with_plant = _flats(lambda t: plant(game_screen(t)), np.arange(0, 15, 0.5))
    assert [o.name for o in learn_overlays(with_plant, "cbs")] == ["cbs"]
    with_logo = learn_overlays(_flats(lambda t: plant(_logo_game(t)), np.arange(0, 15, 0.5)), "cbs")
    assert [o.name for o in with_logo] == ["cbs", "cbs-logo"]
    assert with_logo[1].box[0] > 480


def test_a_logo_touching_the_top_of_the_picture_is_still_learned():
    def raised_logo(t):
        screen = game_screen(t)
        screen[:40, 480:] = corner_logo(game_screen(t))[8:48, 480:]
        return screen

    overlays = learn_overlays(_flats(raised_logo, np.arange(0, 15, 0.5)), "cbs")
    assert [o.name for o in overlays] == ["cbs", "cbs-logo"]


def _watch(detector, screen_fn, start, seconds):
    for i in range(int(seconds * 3)):
        t = start + i / 3
        signals = detector.analyze(_flats(screen_fn, [t])[0], t)
    return signals


def _logo_library(folder):
    library = BugLibrary(folder)
    for overlay in learn_overlays(_flats(_logo_game, np.arange(0, 15, 0.5)), "cbs"):
        library.add(overlay)
    return library


FIELD_ONLY = replace(load_sport("football"), picture=None)


def test_logo_shows_the_game_while_the_score_is_hidden(tmp_path):
    detector = Detector(FIELD_ONLY, _logo_library(tmp_path))
    signals = _watch(detector, lambda t: corner_logo(ad_screen(t)), 0, 10)
    assert signals.bug_name == "cbs-logo" and signals.bug_score > 0.5


def test_logo_that_stays_up_through_an_ad_break_stops_counting(tmp_path):
    library = _logo_library(tmp_path)
    detector = Detector(FIELD_ONLY, library)
    _watch(detector, _logo_game, 0, 10)
    signals = _watch(detector, lambda t: corner_logo(ad_screen(t)), 10, 60)
    assert signals.bug_score < 0.5
    library.save_trust()
    assert not next(t for t in BugLibrary(tmp_path).templates if t.extra).trusted


def test_logo_that_leaves_during_ads_stays_trusted(tmp_path):
    library = _logo_library(tmp_path)
    detector = Detector(FIELD_ONLY, library)
    _watch(detector, ad_screen, 0, 70)
    signals = _watch(detector, lambda t: corner_logo(ad_screen(t)), 70, 55)
    assert signals.bug_score > 0.5


def test_logo_is_told_apart_from_other_text_in_the_same_corner(tmp_path):
    logo = next(t for t in _logo_library(tmp_path).templates if t.extra)

    def other_text(t):
        screen = ad_screen(t)
        cv2.rectangle(screen, (515, 8), (625, 50), (30, 30, 30), -1)
        cv2.putText(screen, ("BUY TODAY", "CALL NOW!", "SAVE BIG$")[int(t) % 3], (525, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 2)
        cv2.putText(screen, ("OFFER 9", "50% OFF", "FREE TV")[int(t) % 3], (540, 44), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 2)
        return screen

    shown = [logo.score(directed_edges(f)) for f in _flats(lambda t: corner_logo(busy_screen(t) // 3), [20.1, 31.7, 44.2])]
    others = [logo.score(directed_edges(f)) for f in _flats(other_text, [3.2, 4.2, 5.2])]
    assert min(shown) > 0.6
    assert max(others) < 0.5


def test_logo_does_not_count_beside_the_picture_model(tmp_path):
    detector = Detector(load_sport("football"), _logo_library(tmp_path))
    signals = _watch(detector, lambda t: corner_logo(ad_screen(t)), 0, 10)
    assert signals.bug_name == "cbs" and signals.bug_score < 0.5 and signals.picture is not None
