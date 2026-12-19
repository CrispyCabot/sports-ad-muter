import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("compare_networks", Path(__file__).parent.parent / "scripts" / "compare-networks.py")
compare = importlib.util.module_from_spec(spec)
spec.loader.exec_module(compare)


def rows(shared, network, ad_muted=97.0):
    """One recording per game, with each game's wrong mutes."""
    return [("cbs", f"game-{i}", preset, kind, [share, 5.0, wrong, 1.0, 1.0, 1.0])
            for kind, mistakes, share in (("shared", shared, 97.0), ("network", network, ad_muted))
            for i, wrong in enumerate(mistakes) for preset in compare.PRESETS]


def test_network_weights_need_enough_games_and_fewer_mistakes_without_new_ones():
    assert compare.verdict(rows([2, 2, 0], [1, 1, 0])).startswith("USE")
    assert "not enough games" in compare.verdict(rows([2, 2], [1, 1]))
    assert "only 1 of 3" in compare.verdict(rows([2, 2, 0], [0, 2, 0]))
    assert "a game gets more" in compare.verdict(rows([3, 3, 0], [0, 0, 1]))
    assert "less ad time" in compare.verdict(rows([2, 2, 0], [1, 1, 0], ad_muted=96.0))
