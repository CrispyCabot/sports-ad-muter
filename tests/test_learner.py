import numpy as np

from admuter.learner import OverlayLearner
from admuter.screen import FLAT_H
from synthetic import ad_screen, busy_screen, corner_logo, game_screen


def watch(screen, seconds):
    learner = OverlayLearner("cbs")
    for t in np.arange(0, seconds, 0.5):
        if learner.add(screen(t), t):
            return learner, t
    return learner, seconds


def test_learns_the_score_bug_even_when_a_corner_logo_was_found_first():
    hidden = lambda t: corner_logo(busy_screen(int(t * 2) // 3))
    learner, _ = watch(lambda t: hidden(t) if t < 25 else corner_logo(game_screen(t)), 130)
    assert [o.name for o in learner.overlays] == ["cbs"]
    assert learner.overlays[0].box[1] > FLAT_H / 2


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
