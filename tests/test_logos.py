import cv2
import numpy as np
import pytest

from admuter import logos
from admuter.logos import LogoWatcher
from admuter.scorebug import directed_edges
from synthetic import ad_screen, busy_screen, corner_logo, game_screen, plant

LOOKS = 30


@pytest.fixture(autouse=True)
def learn_quickly(monkeypatch):
    monkeypatch.setattr(logos, "LEARN_LOOKS", LOOKS)


def look(watcher, screen, t, bug_score=0.8, group="cbs"):
    return watcher.look(directed_edges(screen), group, bug_score, t)


def learned(folder, screen=lambda t: corner_logo(game_screen(t)), bug_score=0.8):
    watcher = LogoWatcher(folder)
    for t in range(LOOKS):
        look(watcher, screen(t), t, bug_score)
    return watcher


def test_learns_the_logo_while_the_score_bug_shows(tmp_path):
    watcher = learned(tmp_path)
    [logo] = watcher.groups["cbs"].logos
    assert logo.box[0] > 480 and logo.box[1] < 40
    assert look(watcher, corner_logo(busy_screen(50) // 3), 50, bug_score=0.0) > 0.8
    assert look(watcher, ad_screen(51), 51, bug_score=0.0) < 0.5


def test_learns_nothing_while_the_score_bug_is_gone(tmp_path):
    assert learned(tmp_path, bug_score=0.2).groups == {}


def test_a_plant_and_captions_are_not_logos(tmp_path):
    def captions(t):
        screen = plant(game_screen(t))
        cv2.rectangle(screen, (150, 20), (400, 60), (0, 0, 0), -1)
        return screen

    assert learned(tmp_path, captions).groups == {}


def test_learns_the_logos_of_both_corners(tmp_path):
    def both(t):
        screen = corner_logo(game_screen(t))
        cv2.putText(screen, "NET 7", (20, 34), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        return screen

    assert len(learned(tmp_path, both).groups["cbs"].logos) == 2


def test_other_text_in_the_same_corner_does_not_match(tmp_path):
    watcher = learned(tmp_path)
    for t, (first, second) in enumerate([("BUY TODAY", "OFFER 9"), ("CALL NOW!", "50% OFF"), ("SAVE BIG$", "FREE TV")], start=50):
        screen = ad_screen(t)
        cv2.rectangle(screen, (515, 8), (625, 50), (30, 30, 30), -1)
        cv2.putText(screen, first, (525, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 2)
        cv2.putText(screen, second, (540, 44), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 2)
        assert look(watcher, screen, t, bug_score=0.0) < 0.65


def test_only_the_logo_of_the_group_that_is_on_is_matched(tmp_path):
    watcher = learned(tmp_path)
    assert look(watcher, corner_logo(game_screen(50)), 50, bug_score=0.0, group="fox") == 0.0


def test_a_logo_is_saved_and_deleted(tmp_path):
    learned(tmp_path).save()
    again = LogoWatcher(tmp_path)
    assert look(again, corner_logo(game_screen(50)), 50, bug_score=0.0) > 0.8
    again.remove("cbs")
    assert not list(tmp_path.iterdir())


def test_a_logo_that_shows_during_two_ads_stops_counting(tmp_path):
    watcher = learned(tmp_path)
    still_up = corner_logo(ad_screen(50))
    assert watcher.note_ad(directed_edges(ad_screen(50))) is None
    assert [watcher.note_ad(directed_edges(still_up)) for _ in range(2)] == ["cbs", "cbs"]
    assert look(watcher, still_up, 51, bug_score=0.0) == 0.0


def test_a_logo_identifies_its_network_until_it_showed_during_two_ads(tmp_path):
    watcher = learned(tmp_path)
    on = directed_edges(corner_logo(game_screen(50)))
    assert watcher.showing(on) == "cbs"
    assert watcher.showing(directed_edges(game_screen(50))) is None
    for _ in range(2):
        watcher.note_ad(on)
    assert watcher.showing(on) is None
