import cv2
import numpy as np

from admuter.learner import OverlayLearner
from admuter.screen import FLAT_H, FLAT_W
from synthetic import ad_screen, busy_screen, corner_logo, game_screen


def watch(screen, seconds, logos=True):
    learner = OverlayLearner("cbs", logos=logos)
    for t in np.arange(0, seconds, 0.5):
        if learner.add(screen(t), t):
            return learner, t
    return learner, seconds


def test_keeps_watching_until_the_logo_shows():
    learner, _ = watch(lambda t: corner_logo(game_screen(t)) if t > 25 else game_screen(t), 130)
    assert [o.name for o in learner.overlays] == ["cbs", "cbs-logo"]


def test_bug_is_the_main_overlay_even_when_the_logo_was_found_first():
    hidden = lambda t: corner_logo(busy_screen(int(t * 2) // 3))
    learner, _ = watch(lambda t: hidden(t) if t < 25 else corner_logo(game_screen(t)), 130)
    assert [(o.name, o.extra) for o in learner.overlays] == [("cbs", False), ("cbs-logo", True)]
    assert learner.overlays[0].box[1] > FLAT_H / 2
    assert learner.overlays[1].box[0] > FLAT_W / 2


def test_learns_nothing_from_an_ad_that_starts_meanwhile():
    still_ad = corner_logo(ad_screen(0))
    learner, _ = watch(lambda t: game_screen(t) if t < 34 else still_ad, 130)
    assert [o.name for o in learner.overlays] == ["cbs"]


def test_gives_up_after_the_first_stretch_without_any_overlay():
    learner, stopped = watch(lambda t: busy_screen(int(t * 2)), 130)
    assert learner.overlays == []
    assert 29 <= stopped <= 31


def test_whole_bug_replaces_a_half_hidden_one():
    def half_hidden(t):
        screen = corner_logo(game_screen(t))
        if t < 45:
            screen[290:345, 150:290] = screen[200:255, 150:290]
        return screen

    learner, _ = watch(half_hidden, 130)
    assert learner.overlays[0].box[2] > 240


def test_clean_logo_is_kept_over_one_joined_to_the_picture_edge():
    def joined(t):
        screen = game_screen(t)
        if t > 60:
            screen[:10, 380:525] = 110
        return corner_logo(screen)

    learner, _ = watch(joined, 130)
    assert learner.overlays[1].box[2] < 140


def test_learns_the_logos_of_both_corners():
    def two_logos(t):
        screen = game_screen(t)
        cv2.putText(screen, "NET 7", (20, 34), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        return corner_logo(screen) if t > 45 else screen

    learner, _ = watch(two_logos, 130)
    assert [o.extra for o in learner.overlays] == [False, True, True]


def test_learns_only_the_score_bug_when_logos_are_not_used():
    learner, _ = watch(lambda t: corner_logo(game_screen(t)), 130, logos=False)
    assert [o.name for o in learner.overlays] == ["cbs"]
