from admuter.decider import AD, GAME, Decider
from admuter.detector import Signals
from admuter.sports import load_sport


def sig(t, bug=0.0, field=0.0, lines=0, brightness=120, picture=None, logo=0.0, shot=0.0):
    return Signals(t=t, bug_score=bug, bug_name="", field_share=field, lines=lines, brightness=brightness, picture=picture,
                   logo_score=logo, shot_seconds=shot)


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


def adds(decider, signals):
    return {f.name: f.adds for f in decider.factors(signals)}


def test_every_piece_of_evidence_is_listed_and_adds_up_to_the_decision():
    d = Decider(load_sport("football"), "balanced")
    playing = Signals(t=0.0, bug_score=0.7, bug_name="cbs", field_share=0.5, lines=4, brightness=120, picture=2.0)
    d.update(playing)
    assert adds(d, playing) == {"Image model": 2.0, "Score bug": 6.0, "Corner logo": 0.0, "Field": None,
                                "Long shot": 0.0, "Black screen": 0.0, "Lean toward the game": 1.0}
    assert d.explain(playing, now=0.0) == "Decision: game. The evidence adds up to +9.0."

    ad = sig(0.5, picture=-6.0)
    d.update(ad)
    assert "calls an ad in 0.5 seconds" in d.explain(ad, now=0.5)
    run(d, [sig(1 + t / 3, picture=-6.0) for t in range(0, 6)])
    assert d.explain(sig(4.0, picture=-6.0), now=4.0).startswith("Decision: ad.")


def test_the_field_is_evidence_only_without_an_image_model():
    d = Decider(load_sport("football"), "balanced")
    factors = adds(d, sig(0, field=0.6, lines=4))
    assert factors["Image model"] is None and factors["Field"] == -0.67


def seconds_to_mute(preset, picture):
    states = run(Decider(load_sport("football"), preset), [sig(t / 3, picture=picture) for t in range(0, 60)])
    return states.index(AD) / 3


def test_picture_of_an_ad_mutes_faster_the_surer_it_is():
    assert seconds_to_mute("balanced", -6) < 1.5 < seconds_to_mute("balanced", -2.5) < 4


def test_presets_ask_for_more_or_less_evidence():
    assert seconds_to_mute("aggressive", -4) < seconds_to_mute("balanced", -4) < seconds_to_mute("conservative", -4)


def test_picture_of_the_game_never_mutes_without_a_score_bug():
    d = Decider(load_sport("football"), "balanced")
    assert set(run(d, [sig(t / 3, picture=2.0) for t in range(0, 90)])) == {GAME}


def test_score_bug_outweighs_a_picture_that_looks_like_an_ad():
    d = Decider(load_sport("football"), "balanced")
    assert set(run(d, [sig(t / 3, bug=0.75, picture=-6.0) for t in range(0, 90)])) == {GAME}


def test_weak_match_during_a_clear_ad_stays_muted():
    d = Decider(load_sport("football"), "balanced")
    run(d, [sig(t / 3, picture=-5.0) for t in range(0, 15)])
    assert set(run(d, [sig(5 + t / 3, bug=0.5, picture=-5.0) for t in range(0, 30)])) == {AD}


def test_picture_of_the_game_unmutes_without_a_score_bug():
    d = Decider(load_sport("football"), "balanced")
    run(d, [sig(t / 3, picture=-5.0) for t in range(0, 15)])
    states = run(d, [sig(5 + t / 3, picture=4.0) for t in range(0, 15)])
    assert 0.6 <= states.index(GAME) / 3 <= 2


def black(t):
    return sig(t, brightness=12, picture=-9.0)


def test_a_black_frame_makes_a_break_mute_sooner():
    def muted_after(first):
        states = run(Decider(load_sport("football"), "balanced"),
                     [sig(0, picture=3.0), first] + [sig(1 + t / 3, picture=-3.0) for t in range(0, 15)])
        return states.index(AD)
    assert muted_after(black(2 / 3)) < muted_after(sig(2 / 3, picture=-9.0))


def test_a_black_frame_alone_does_not_mute_the_game():
    d = Decider(load_sport("football"), "balanced")
    frames = [sig(0, picture=3.0), black(1 / 3)] + [sig(2 / 3 + t / 3, picture=3.0) for t in range(0, 30)]
    assert set(run(d, frames)) == {GAME}


def after_black_in_an_ad(looks, picture):
    d = Decider(load_sport("football"), "balanced")
    run(d, [sig(t / 3, picture=-5.0) for t in range(0, 15)])
    run(d, [black(5 + t / 3) for t in range(0, looks)])
    return run(d, [sig(5 + (looks + t) / 3, picture=picture) for t in range(0, 9)])[-1]


def test_a_long_black_brings_an_unclear_game_picture_back():
    assert after_black_in_an_ad(3, picture=0.0) == GAME
    assert after_black_in_an_ad(1, picture=0.0) == AD


def test_the_black_that_starts_a_break_does_not_hint_at_the_game():
    d = Decider(load_sport("football"), "balanced")
    run(d, [sig(0, picture=3.0)] + [black((1 + t) / 3) for t in range(0, 3)])
    assert d.state == AD
    unclear = sig(4 / 3, picture=0.0)
    d.update(unclear)
    assert adds(d, unclear)["Black screen"] == 0.0


def test_a_black_during_the_game_leans_toward_an_ad_for_5_seconds():
    d = Decider(load_sport("football"), "balanced")
    run(d, [sig(0, picture=4.0), black(1 / 3)])
    soon, later = sig(4, picture=4.0), sig(6, picture=4.0)
    assert adds(d, soon)["Black screen"] == -3.0 and adds(d, later)["Black screen"] == 0.0


def test_a_long_black_between_ads_stays_muted():
    assert after_black_in_an_ad(3, picture=-5.0) == AD


def test_an_unclear_ad_after_a_black_between_ads_stays_muted():
    d = Decider(load_sport("football"), "balanced")
    run(d, [sig(t / 3, picture=-5.0) for t in range(0, 15)] + [black(5), black(5.33)])
    assert set(run(d, [sig(5.67 + t / 3, picture=-1.2) for t in range(0, 30)])) == {AD}


def test_black_is_listed_as_evidence():
    d = Decider(load_sport("football"), "balanced")
    run(d, [sig(0, picture=3.0), black(0.33)])
    assert adds(d, black(0.33))["Black screen"] == -3.0
    run(d, [sig(1 + t / 3, picture=-5.0) for t in range(0, 15)] + [black(6), black(6.33)])
    back = sig(6.67, picture=0.5)
    d.update(back)
    assert adds(d, back)["Black screen"] == 3.0


def test_a_long_black_between_ads_stays_muted_without_a_picture_model():
    d = Decider(load_sport("football"), "balanced")
    run(d, [sig(t / 3) for t in range(0, 15)] + [sig(5 + t / 3, brightness=12) for t in range(0, 3)])
    assert set(run(d, [sig(6 + t / 3) for t in range(0, 30)])) == {AD}


def test_a_corner_logo_stands_in_for_a_missing_score_bug():
    d = Decider(load_sport("football"), "balanced")
    assert set(run(d, [sig(t / 3, picture=-3.0, logo=0.85) for t in range(60)])) == {GAME}


def test_a_corner_logo_and_the_score_bug_count_as_one():
    d = Decider(load_sport("football"), "balanced")
    both, bug = sig(0, bug=0.7, logo=0.85, picture=0.0), sig(0, bug=0.7, picture=0.0)
    assert sum(f.adds or 0 for f in d.factors(both)) == sum(f.adds or 0 for f in d.factors(bug))


def muted():
    d = Decider(load_sport("football"), "balanced")
    run(d, [sig(t / 3, picture=-6.0) for t in range(30)])
    assert d.state == AD
    return d


def test_a_long_shot_brings_an_unclear_picture_back():
    assert GAME not in run(muted(), [sig(10 + t / 3, picture=-1.0, shot=2.0) for t in range(60)])
    assert GAME in run(muted(), [sig(10 + t / 3, picture=-1.0, shot=t / 3) for t in range(60)])


def test_a_long_shot_in_a_clear_ad_stays_muted():
    assert GAME not in run(muted(), [sig(10 + t / 3, picture=-5.0, shot=t / 3) for t in range(90)])


def test_a_long_shot_does_not_hold_off_muting():
    frames = [sig(t / 3, picture=-5.0) for t in range(9)]
    long = [sig(t / 3, picture=-5.0, shot=20.0) for t in range(9)]
    assert run(Decider(load_sport("football"), "balanced"), frames) == run(Decider(load_sport("football"), "balanced"), long)
