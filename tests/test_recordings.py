"""Checks the detector and decider on the real recordings, which stay on the PC and aren't in the repo."""
import json

import pytest

import recordings
from admuter.decider import PRESETS
from admuter.evaluate import Report, decide, score

BASELINE = recordings.REAL / "baseline.json"
ALLOWED = {"ad_muted_percent": -0.5, "game_muted_seconds": 1.0, "wrong_mutes": 0, "wrong_unmutes": 0,
           "mute_delays": 0.5, "unmute_delays": 0.5}


def still_open(moment: dict, bugs: str) -> bool:
    case = bugs if bugs in (recordings.PI, recordings.OTHER_GAMES) else "learned"
    return moment.get("open") is True or case in moment.get("open", [])


MOMENTS = [
    pytest.param(name, bugs, moment, id=f"{name}-{bugs}-{int(moment['start'])}s {moment['what']}",
                 marks=[pytest.mark.xfail(strict=True)] if still_open(moment, bugs) else [])
    for name, bugs in recordings.cases() for moment in recordings.moments(name)
]


def key(recording: str, bugs: str, preset: str) -> str:
    return f"{recording} {bugs} {preset}"


def measure(recording: str, bugs: str, preset: str) -> Report:
    signals = recordings.signals(recording, bugs)
    states = decide(signals, recordings.sport_for(recording), preset)
    return score(signals, states, recordings.breaks(recording), preset, recordings.ignored(recording),
                 recordings.skipped(recording))


def summary(report: Report) -> dict:
    return {
        "ad_muted_percent": round(report.ad_muted_share, 1),
        "game_muted_seconds": round(report.false_mute_seconds, 1),
        "wrong_mutes": len(report.wrong_mutes),
        "wrong_unmutes": len(report.wrong_unmutes),
        "mute_delays": [None if d is None else round(d, 1) for d in report.mute_delays],
        "unmute_delays": [None if d is None else round(d, 1) for d in report.unmute_delays],
    }


def worse(name: str, now, before) -> bool:
    if isinstance(now, list):
        return any(b is not None and (n is None or n > b + ALLOWED[name]) for n, b in zip(now, before, strict=True))
    return now < before + ALLOWED[name] if ALLOWED[name] < 0 else now > before + ALLOWED[name]


@pytest.mark.parametrize("preset", PRESETS)
@pytest.mark.parametrize("recording, bugs", recordings.cases())
def test_no_worse_than_the_baseline(recording, bugs, preset, request):
    now = summary(measure(recording, bugs, preset))
    baseline = json.loads(BASELINE.read_text())
    if request.config.getoption("--update-baseline"):
        baseline[key(recording, bugs, preset)] = now
        BASELINE.write_text(json.dumps(dict(sorted(baseline.items())), indent=1) + "\n")
        return
    before = baseline[key(recording, bugs, preset)]
    changes = {name: f"{before[name]} -> {now[name]}" for name in now if worse(name, now[name], before[name])}
    assert not changes


@pytest.mark.parametrize("recording, bugs, moment", MOMENTS)
def test_moment(recording, bugs, moment):
    signals = recordings.signals(recording, bugs)
    states = decide(signals, recordings.sport_for(recording), "balanced")
    settled = moment["start"] + moment["within"]
    wrong = [s.t for s, state in zip(signals, states) if settled <= s.t < moment["end"] and state != moment["expect"]]
    assert not wrong, f"{len(wrong)} frames are not {moment['expect']}, from {wrong[0]:.1f} s"
