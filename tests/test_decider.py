from admuter.decider import AD, GAME, Decider
from admuter.detector import Signals
from admuter.sports import load_sport


def sig(t, bug=0.0, field=0.0, lines=0, brightness=120):
    return Signals(t=t, bug_score=bug, bug_name="", field_share=field, lines=lines, brightness=brightness)


def run(decider, frames):
    return [decider.update(s) for s in frames]


def test_ad_after_four_seconds_without_bug_or_field():
    d = Decider(load_sport("football"), "balanced")
    states = run(d, [sig(t / 3) for t in range(0, 15)])
    first_ad = next(i for i, s in enumerate(states) if s == AD) / 3
    assert 3.9 <= first_ad <= 4.4


def test_missing_bug_never_mutes_while_field_shows():
    d = Decider(load_sport("football"), "balanced")
    states = run(d, [sig(t / 3, field=0.6, lines=4) for t in range(0, 60)])
    assert set(states) == {GAME}


def test_game_back_after_two_seconds_of_bug():
    d = Decider(load_sport("football"), "balanced")
    run(d, [sig(t / 3) for t in range(0, 30)])
    assert d.state == AD
    states = run(d, [sig(10 + t / 3, bug=0.8) for t in range(0, 10)])
    back = next(i for i, s in enumerate(states) if s == GAME) / 3
    assert 1.9 <= back <= 2.4


def test_brief_flicker_does_not_mute():
    d = Decider(load_sport("football"), "balanced")
    frames = [sig(t / 3, bug=0.0 if (t // 6) % 2 else 0.8) for t in range(0, 60)]
    assert set(run(d, frames)) == {GAME}


def test_dark_screen_returns_to_game():
    d = Decider(load_sport("football"), "balanced")
    states = run(d, [sig(t / 3, brightness=5) for t in range(0, 90)])
    assert states[20] == AD
    assert states[-1] == GAME


def test_button_hold():
    d = Decider(load_sport("football"), "balanced")
    d.force(GAME, 0.0, 60.0)
    assert set(run(d, [sig(t) for t in range(0, 59)])) == {GAME}
    run(d, [sig(60 + t / 3) for t in range(0, 15)])
    assert d.state == AD
