import numpy as np

from admuter.groups import MISSING_SECONDS, RECOGNIZE_LOOKS, GroupPicker, group_of
from admuter.scorebug import DOUBTFUL_AD_MATCHES, BugTemplate

NAMES = ["cbs", "cbs-logo", "fox", "fox-2", "fox-logo", "fox-logo-3", "nbc"]


def overlay(name, ad_matches=0):
    blank = np.zeros((20, 40), np.float32)
    return BugTemplate(name=name, box=(0, 0, 40, 20), edges=blank, preview=blank.astype(np.uint8), extra="-logo" in name,
                       ad_matches=ad_matches)


def look(picker, templates, showing, t):
    chosen = picker.choose(templates, t)
    picker.observe([(x, 0.8 if x.name in showing else 0.2) for x in chosen], t)
    return {x.name for x in chosen}


def watch(picker, templates, showing, start, looks):
    return [look(picker, templates, showing, start + i / 3) for i in range(looks)]


def test_the_group_is_the_name_the_overlay_was_learned_under():
    assert [group_of(n) for n in NAMES] == ["cbs", "cbs", "fox", "fox", "fox", "fox", "nbc"]
    assert group_of("sunday-night") == "sunday-night"


def test_tries_one_group_at_a_time_then_keeps_only_the_one_that_shows():
    picker, templates = GroupPicker(), [overlay(n) for n in NAMES]
    looks = watch(picker, templates, {"fox-2"}, 0, RECOGNIZE_LOOKS + 2)
    assert looks[0] == {"cbs"}
    assert all(chosen == {"fox", "fox-2"} for chosen in looks[1:-1])
    assert looks[-1] == {"fox", "fox-2", "fox-logo", "fox-logo-3"}
    assert picker.group == "fox"


def test_an_unknown_network_keeps_trying_one_group_at_a_time():
    looks = watch(GroupPicker(), [overlay(n) for n in NAMES], set(), 0, 60)
    assert {frozenset(chosen) for chosen in looks} == {frozenset({"cbs"}), frozenset({"fox", "fox-2"}), frozenset({"nbc"})}


def test_a_corner_logo_does_not_pick_the_group():
    picker = GroupPicker()
    watch(picker, [overlay(n) for n in NAMES], {"fox-logo"}, 0, 60)
    assert picker.group is None


def test_a_bug_that_matched_ads_does_not_pick_the_group():
    picker = GroupPicker()
    watch(picker, [overlay("cbs", DOUBTFUL_AD_MATCHES), overlay("fox")], {"cbs"}, 0, 60)
    assert picker.group is None


def test_an_ad_break_keeps_the_group_and_tries_one_other_score_bug_at_a_time():
    picker, templates = GroupPicker(), [overlay(n) for n in NAMES]
    watch(picker, templates, {"fox"}, 0, 30)
    looks = watch(picker, templates, set(), 10, 180)
    own = {"fox", "fox-2", "fox-logo", "fox-logo-3"}
    assert looks[0] == own
    late = looks[int(MISSING_SECONDS * 3) + 1:]
    assert {frozenset(chosen - own) for chosen in late} == {frozenset({"cbs"}), frozenset({"nbc"})}
    assert picker.group == "fox"
    assert watch(picker, templates, {"fox"}, 70, 2)[-1] == own


def test_changing_the_channel_changes_the_group():
    picker, templates = GroupPicker(), [overlay(n) for n in NAMES]
    watch(picker, templates, {"fox"}, 0, 30)
    watch(picker, templates, {"cbs", "cbs-logo"}, 10, 90)
    assert picker.group == "cbs"


def test_deleting_the_group_starts_over_with_the_rest():
    picker, templates = GroupPicker(), [overlay(n) for n in NAMES]
    watch(picker, templates, {"nbc"}, 0, 30)
    assert look(picker, templates[:-1], set(), 11) <= set(NAMES[:-1])
