from admuter.decider import AD, GAME, Decider
from admuter.detector import Signals
from admuter.sports import load_sport


def sig(t, bug=0.0, field=0.0, lines=0, brightness=120):
    return Signals(t=t, bug_score=bug, bug_name="", field_share=field, lines=lines, brightness=brightness)


def run(decider, frames):
    return [decider.update(s) for s in frames]


def test_ad_after_three_seconds_without_bug_or_field():
    d = Decider(load_sport("football"), "balanced")
    states = run(d, [sig(t / 3) for t in range(0, 15)])
    first_ad = next(i for i, s in enumerate(states) if s == AD) / 3
    assert 2.9 <= first_ad <= 3.4


def test_missing_bug_never_mutes_while_field_shows():
    d = Decider(load_sport("football"), "balanced")
    states = run(d, [sig(t / 3, field=0.6, lines=4) for t in range(0, 60)])
    assert set(states) == {GAME}


def test_game_back_after_a_second_of_bug():
    d = Decider(load_sport("football"), "balanced")
    run(d, [sig(t / 3) for t in range(0, 30)])
    assert d.state == AD
    states = run(d, [sig(10 + t / 3, bug=0.8) for t in range(0, 10)])
    back = next(i for i, s in enumerate(states) if s == GAME) / 3
    assert 0.6 <= back <= 1.4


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


def test_weak_stray_matches_do_not_stop_an_ad_from_muting():
    d = Decider(load_sport("football"), "balanced")
    states = run(d, [sig(t / 3, bug=0.52 if t % 6 == 5 else 0.2) for t in range(0, 30)])
    assert states[-1] == AD


def test_weak_but_steady_score_bug_never_mutes():
    d = Decider(load_sport("football"), "balanced")
    assert set(run(d, [sig(t / 3, bug=0.51) for t in range(0, 90)])) == {GAME}


def test_grass_in_an_ad_does_not_unmute():
    d = Decider(load_sport("football"), "balanced")
    run(d, [sig(t / 3) for t in range(0, 15)])
    assert set(run(d, [sig(5 + t / 3, field=0.6, lines=4) for t in range(0, 24)])) == {AD}


def test_long_steady_field_unmutes_without_a_score_bug():
    d = Decider(load_sport("football"), "balanced")
    run(d, [sig(t / 3) for t in range(0, 15)])
    assert run(d, [sig(5 + t / 3, field=0.6, lines=4) for t in range(0, 60)])[-1] == GAME


def test_skipped_frames_count_as_little_time():
    d = Decider(load_sport("football"), "balanced")
    assert run(d, [sig(0, bug=0.8), sig(30)])[-1] == GAME


def test_explain_names_each_factor_and_the_time_to_switch():
    d = Decider(load_sport("football"), "balanced")
    playing = Signals(t=0.0, bug_score=0.7, bug_name="cbs", field_share=0.5, lines=4, brightness=120)
    d.update(playing)
    bug, field, decision = d.explain(playing, now=0.0)
    assert "cbs at 0.70" in bug and "100% game evidence" in bug
    assert "4 field lines" in field and "full proof" in field
    assert decision.startswith("Decision: game.")

    blank = sig(1.0)
    d.update(blank)
    assert "calls an ad in 2.0 seconds" in d.explain(blank, now=1.0)[2]
    run(d, [sig(1 + t / 3) for t in range(1, 15)])
    assert d.explain(sig(6.0), now=6.0)[2] == "Decision: ad. Neither the score bug nor the field counts."
