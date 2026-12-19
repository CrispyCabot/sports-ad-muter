"""Checks whether picture weights per network beat the shared ones, each time on a game neither was trained on.

Run after scripts/train-picture.py and the regression tests, whose saved features, weights and signals it reads.
"""
import importlib.util
import os
import sys
import tomllib
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "5")

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))

import recordings  # noqa: E402
from admuter.evaluate import Report, decide, score  # noqa: E402
from admuter.groups import RECOGNIZE_LOOKS, RECOGNIZE_SCORE  # noqa: E402
from admuter.labels import NETWORKS, load_network  # noqa: E402
from admuter.training import fit  # noqa: E402

spec = importlib.util.spec_from_file_location("train_picture", ROOT / "scripts" / "train-picture.py")
train_picture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(train_picture)

MIN_GAMES = 3
MAX_AD_MUTED_LOSS = 0.5
# Chosen on the first 9 recordings; picking it again on the games being compared would flatter the network weights.
PULL_TO_SHARED = 3.0
PRESETS = ("balanced", "aggressive")
COLUMNS = ("ad muted %", "game muted s", "wrong mutes", "wrong unmutes", "mute delay", "unmute delay")

Row = tuple[str, str, str, str, list[float]]


def games_by_network() -> dict[str, dict[str, list[str]]]:
    same_game = tomllib.loads((recordings.REAL / "games.toml").read_text())
    networks: dict[str, dict[str, list[str]]] = {}
    for name in recordings.labeled_recordings():
        network = load_network(recordings.RECORDINGS / f"{name}.labels.csv")
        if network is None:
            raise SystemExit(f"Set the network of {name} in `admuter labels` first")
        networks.setdefault(network, {}).setdefault(same_game.get(name, name), []).append(name)
    return networks


def shared_weights(game: list[str]) -> np.ndarray:
    trained_on = [name for name in game if name not in train_picture.LEFT_OUT]
    if len(trained_on) < 2:
        return recordings.sport_for((trained_on or game)[0]).picture
    others = [name for name in recordings.labeled_recordings() if name not in game and name not in train_picture.LEFT_OUT]
    return train_picture.train([train_picture.examples(name) for name in others])


def network_weights(others: list[str], shared: np.ndarray) -> np.ndarray:
    sets = [train_picture.examples(name) for name in others]
    return fit(np.concatenate([f for f, _ in sets]), np.concatenate([g for _, g in sets]), PULL_TO_SHARED, shared)


def recognized_at(recording: str) -> float:
    looks = [s.t for s in recordings.signals(recording, recordings.PI) if s.bug_score >= RECOGNIZE_SCORE]
    return looks[RECOGNIZE_LOOKS - 1]


def numbers(report: Report) -> list[float]:
    def mean(delays: list[float | None]) -> float:
        known = [d for d in delays if d is not None]
        return sum(known) / len(known) if known else 0.0
    return [report.ad_muted_share, report.false_mute_seconds, len(report.wrong_mutes), len(report.wrong_unmutes),
            mean(report.mute_delays), mean(report.unmute_delays)]


def compare_game(network: str, game: str, names: list[str], others: list[str]) -> list[Row]:
    """Both kinds of weights on each recording of one game, averaged over its score bugs."""
    shared = shared_weights(names)
    own = network_weights(others, shared)
    rows = []
    for name in names:
        features = np.load(train_picture.features_path(name))["features"][::train_picture.ALTERED_COPIES + 1]
        cases = [recordings.signals(name, bugs) for recording, bugs in recordings.cases() if recording == name]
        on_network = np.array([s.t >= recognized_at(name) for s in cases[0]])
        by_shared = features @ shared[:-1] + shared[-1]
        by_network = np.where(on_network, features @ own[:-1] + own[-1], by_shared)
        for kind, picture in (("shared", by_shared), ("network", by_network)):
            for preset in PRESETS:
                reports = []
                for case in cases:
                    signals = [replace(s, picture=round(float(p), 2)) for s, p in zip(case, picture, strict=True)]
                    states = decide(signals, recordings.sport_for(name), preset)
                    reports.append(numbers(score(signals, states, recordings.breaks(name), preset,
                                                 recordings.ignored(name), recordings.skipped(name))))
                rows.append((network, game, preset, kind, np.mean(reports, axis=0).tolist()))
                print(f"{name} {preset:10} {kind:7} " + line(rows[-1][-1]), flush=True)
    return rows


def line(values: list[float]) -> str:
    return " / ".join(f"{value:.1f}" for value in values)


def per_game(rows: list[Row], preset: str, kind: str) -> dict[str, np.ndarray]:
    games = dict.fromkeys(row[1] for row in rows)
    return {game: np.mean([row[4] for row in rows if row[1:4] == (game, preset, kind)], axis=0) for game in games}


def verdict(rows: list[Row]) -> str:
    """Whether one network's own weights are worth using, from all its rows."""
    mistakes = {}
    for preset in PRESETS:
        shared, own = per_game(rows, preset, "shared"), per_game(rows, preset, "network")
        if len(shared) < MIN_GAMES:
            return f"not enough games ({len(shared)} of {MIN_GAMES})"
        lost = np.mean([shared[game][0] - own[game][0] for game in shared])
        if lost > MAX_AD_MUTED_LOSS:
            return f"keep the shared weights: {lost:.1f} points less ad time muted on {preset}"
        mistakes[preset] = [float(own[game][2:4].sum() - shared[game][2:4].sum()) for game in shared]
    if max(mistakes["balanced"]) > 0:
        return "keep the shared weights: a game gets more wrong mutes or unmutes on balanced"
    if sum(mistakes["aggressive"]) > 0:
        return "keep the shared weights: more wrong mutes or unmutes on aggressive"
    better = sum(change < 0 for change in mistakes["balanced"])
    if better < 2:
        return f"keep the shared weights: fewer mistakes in only {better} of {len(shared)} games, needs 2"
    return f"USE THE NETWORK WEIGHTS: fewer mistakes in {better} of {len(shared)} games and more in none"


def main() -> None:
    networks = games_by_network()
    recordings.analyze_changed()
    jobs = [(network, game, names, [name for other, rest in games.items() if other != game for name in rest])
            for network, games in networks.items() if len(games) > 1 for game, names in games.items()]
    print("Each row: " + " / ".join(COLUMNS))
    with ProcessPoolExecutor(max_workers=3) as pool:
        rows = [row for game in pool.map(compare_game, *zip(*jobs)) for row in game]
    for network, games in networks.items():
        own_rows = [row for row in rows if row[0] == network]
        print(f"\n{NETWORKS[network]}, {len(games)} game(s)")
        if not own_rows:
            print("  not enough games to compare")
            continue
        for preset in PRESETS:
            for kind in ("shared", "network"):
                print(f"  {preset:10} {kind:7} " + line(np.mean(list(per_game(own_rows, preset, kind).values()), axis=0)))
        print("  " + verdict(own_rows))


if __name__ == "__main__":
    main()
