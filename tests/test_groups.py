import numpy as np

from admuter.groups import MISSING_SECONDS, RECOGNIZE_LOGO_LOOKS, RECOGNIZE_LOOKS, GroupPicker, group_of
from admuter.scorebug import DOUBTFUL_AD_MATCHES, BugTemplate

NAMES = ["cbs", "cbs-2", "fox", "fox-2", "fox-3", "nbc"]


def overlay(name, ad_matches=0):
    blank = np.zeros((20, 40), np.float32)
    return BugTemplate(name=name, box=(0, 0, 40, 20), edges=blank, preview=blank.astype(np.uint8),
                       ad_matches=ad_matches)


def look(picker, templates, showing, t):
    chosen = picker.choose(templates, t)
    picker.observe([(x, 0.8 if x.name in showing else 0.2) for x in chosen], t)
    return {x.name for x in chosen}


def watch(picker, templates, showing, start, looks):
    return [look(picker, templates, showing, start + i / 3) for i in range(looks)]


def test_the_group_is_the_name_the_overlay_was_learned_under():
    assert [group_of(n) for n in NAMES] == ["cbs", "cbs", "fox", "fox", "fox", "nbc"]
    assert group_of("cbs2") == "cbs"
    assert group_of("sunday-night") == "sunday-night"


def test_tries_one_group_at_a_time_then_keeps_only_the_one_that_shows():
    picker, templates = GroupPicker(), [overlay(n) for n in NAMES]
    looks = watch(picker, templates, {"fox-2"}, 0, RECOGNIZE_LOOKS + 2)
    assert looks[0] == {"cbs", "cbs-2"}
    assert all(chosen == {"fox", "fox-2", "fox-3"} for chosen in looks[1:])
    assert picker.group == "fox"


def test_an_unknown_network_keeps_trying_one_group_at_a_time():
    looks = watch(GroupPicker(), [overlay(n) for n in NAMES], set(), 0, 60)
    assert {frozenset(chosen) for chosen in looks} == {frozenset({"cbs", "cbs-2"}), frozenset({"fox", "fox-2", "fox-3"}),
                                                       frozenset({"nbc"})}


def test_a_bug_that_matched_ads_does_not_pick_the_group():
    picker = GroupPicker()
    watch(picker, [overlay("cbs", DOUBTFUL_AD_MATCHES), overlay("fox")], {"cbs"}, 0, 60)
    assert picker.group is None


def test_an_ad_break_keeps_the_group_and_tries_one_other_score_bug_at_a_time():
    picker, templates = GroupPicker(), [overlay(n) for n in NAMES]
    watch(picker, templates, {"fox"}, 0, 30)
    looks = watch(picker, templates, set(), 10, 180)
    own = {"fox", "fox-2", "fox-3"}
    assert looks[0] == own
    late = looks[int(MISSING_SECONDS * 3) + 1:]
    assert {frozenset(chosen - own) for chosen in late} == {frozenset({"cbs", "cbs-2"}), frozenset({"nbc"})}
    assert picker.group == "fox"
    assert watch(picker, templates, {"fox"}, 70, 2)[-1] == own


def test_changing_the_channel_changes_the_group():
    picker, templates = GroupPicker(), [overlay(n) for n in NAMES]
    watch(picker, templates, {"fox"}, 0, 30)
    watch(picker, templates, {"cbs", "cbs-2"}, 10, 90)
    assert picker.group == "cbs"


def test_deleting_the_group_starts_over_with_the_rest():
    picker, templates = GroupPicker(), [overlay(n) for n in NAMES]
    watch(picker, templates, {"nbc"}, 0, 30)
    assert look(picker, templates[:-1], set(), 11) <= set(NAMES[:-1])


def test_the_corner_logo_recognizes_a_network_whose_score_bug_does_not_match():
    picker, templates = GroupPicker(), [overlay(n) for n in NAMES]
    for i in range(RECOGNIZE_LOGO_LOOKS):
        assert picker.group is None
        picker.observe([(x, 0.4) for x in picker.choose(templates, i / 3)], i / 3, logo="fox")
    assert picker.group == "fox" and not picker.searching(i / 3)
    assert picker.searching(i / 3 + MISSING_SECONDS + 1)


def test_a_logo_without_score_bugs_is_not_a_group():
    picker, templates = GroupPicker(), [overlay(n) for n in NAMES]
    for i in range(RECOGNIZE_LOGO_LOOKS * 2):
        picker.observe([(x, 0.2) for x in picker.choose(templates, i / 3)], i / 3, logo="prime")
    assert picker.group is None


def test_ads_that_look_like_another_logo_do_not_change_the_group():
    picker, templates = GroupPicker(), [overlay(n) for n in NAMES]
    watch(picker, templates, {"fox"}, 0, 30)
    for start in (30, 200):
        for i in range(RECOGNIZE_LOGO_LOOKS - 1):
            picker.observe([(x, 0.2) for x in picker.choose(templates, start + i / 3)], start + i / 3, logo="cbs")
        picker.observe([(x, 0.2) for x in picker.choose(templates, start + 20)], start + 20, logo="fox")
    assert picker.group == "fox"
