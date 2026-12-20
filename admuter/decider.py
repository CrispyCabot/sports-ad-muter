from dataclasses import dataclass

import numpy as np

from .detector import Signals
from .sports import SportProfile

GAME = "game"
AD = "ad"
DARK_RESET_SECONDS = 20.0
MAX_STEP = 1.0
BUG_RAMP = (0.42, 0.65)
BUG_WEIGHT = 6.0
LOGO_RAMP = (0.65, 0.8)
PICTURE_CAP = 6.0
GAME_LEAN = 1.0
GAME_NEEDS = 6.0
# Mean brightness. Networks often go black between ads and at both ends of a break, but never during play.
BLACK = 30.0
# After going black, evidence leans toward a switch. Ads also have short blacks between them, the game has none.
BLACK_LEAN = 3.0
BLACK_LEAN_SECONDS = {GAME: 5.0, AD: 2.0}
BLACK_LOOKS = {GAME: 1, AD: 2}
# Seconds without a cut, while muted.
SHOT_RAMP = (5.0, 15.0)
SHOT_WEIGHT = 3.0
FIELD_COUNTS = 0.3
FIELD_EVIDENCE = ((0.0, FIELD_COUNTS, 1.0), (-2.67, -1.0, -0.67))


@dataclass(frozen=True)
class Preset:
    ad_needs: float


@dataclass(frozen=True)
class Factor:
    name: str
    seen: str
    adds: float | None


# Evidence is in log-odds, added up over seconds: an ad scoring -5 a second is called by "balanced" in 1 second.
PRESETS = {
    "conservative": Preset(ad_needs=8.0),
    "balanced": Preset(ad_needs=5.0),
    "aggressive": Preset(ad_needs=3.0),
}


def ramp(value: float, low: float, high: float) -> float:
    return min(1.0, max(0.0, (value - low) / (high - low)))


class Decider:
    """Keeps a 0 to 1 game level that evidence fills and drains. Empty means ad, full means game."""

    def __init__(self, sport: SportProfile, preset: str):
        self.sport = sport
        self.set_preset(preset)
        self.state = GAME
        self.reason = "starting"
        self.level = 1.0
        self._last_t: float | None = None
        self._dark_since: float | None = None
        self._black_looks = 0
        self._black_until = 0.0
        self._forced: str | None = None
        self._forced_until = 0.0

    def set_preset(self, preset: str) -> None:
        if preset not in PRESETS:
            raise ValueError(f"Unknown preset '{preset}'. Available: {', '.join(PRESETS)}")
        self.preset_name = preset
        self.preset = PRESETS[preset]

    def force(self, state: str, now: float, hold_seconds: float) -> None:
        self._forced = state
        self._forced_until = now + hold_seconds
        self._switch(state, "button press")

    def update(self, s: Signals) -> str:
        now = s.t
        elapsed = min(MAX_STEP, max(0.0, now - self._last_t)) if self._last_t is not None else 0.0
        self._last_t = now
        if self._forced is not None:
            if now < self._forced_until:
                return self.state
            self._forced = None

        if s.dark:
            self._dark_since = self._dark_since if self._dark_since is not None else now
            if now - self._dark_since >= DARK_RESET_SECONDS:
                self._switch(GAME, "screen dark")
                return self.state
        else:
            self._dark_since = None

        self._watch_black(s)
        self.level = min(1.0, max(0.0, self.level + elapsed * self._rate(s)))
        if self.state == GAME and self.level <= 0:
            self._switch(AD, "looks like an ad")
        elif self.state == AD and self.level >= 1:
            self._switch(GAME, "score bug back" if s.bug_score > BUG_RAMP[0] else "looks like the game")
        return self.state

    def _watch_black(self, s: Signals) -> None:
        self._black_looks = self._black_looks + 1 if s.brightness < BLACK else 0
        if self._black_looks >= BLACK_LOOKS[self.state]:
            self._black_until = s.t + BLACK_LEAN_SECONDS[self.state]

    def factors(self, s: Signals) -> list[Factor]:
        """Everything the decision counts, and how much each adds for the game (above 0) or an ad (below 0)."""
        return [
            Factor("Image model", *self._picture_factor(s)),
            Factor("Score bug", *self._bug_factor(s)),
            Factor("Corner logo", *self._logo_factor(s)),
            Factor("Field", *self._field_factor(s)),
            Factor("Long shot", *self._shot_factor(s)),
            Factor("Black screen", *self._black_factor(s)),
            Factor("Lean toward the game", "always", GAME_LEAN),
        ]

    def _picture_factor(self, s: Signals) -> tuple[str, float | None]:
        if s.picture is None:
            return "not trained for this sport", None
        return f"looks like {'the game' if s.picture > 0 else 'an ad'}", self._scene(s)

    def _bug_factor(self, s: Signals) -> tuple[str, float | None]:
        if not s.bug_name:
            return "none to compare with", None
        adds = self._bug(s)
        return f"{s.bug_name} matches {s.bug_score:.0%}" if adds else "not showing", adds

    def _logo_factor(self, s: Signals) -> tuple[str, float | None]:
        adds = self._logo(s)
        shows = s.logo_score > LOGO_RAMP[0]
        return f"matches {s.logo_score:.0%}{'' if adds else ', but the score bug already counts'}" if shows else "not showing", adds

    def _field_factor(self, s: Signals) -> tuple[str, float | None]:
        seen = f"{s.field_share:.0%} of the screen, {s.lines} lines" if s.field_learned else "color not learned yet"
        return (seen, self._scene(s)) if s.picture is None else (f"{seen}; not counted for this sport", None)

    def _shot_factor(self, s: Signals) -> tuple[str, float | None]:
        if s.picture is None:
            return "not used for this sport", None
        return f"{s.shot_seconds:.0f} s without a cut{'' if self.state == AD else '; counts only while muted'}", self._shot(s)

    def _black_factor(self, s: Signals) -> tuple[str, float | None]:
        adds = self._black(s)
        if adds:
            return f"just went black, so {'an ad' if adds < 0 else 'the game'} is likelier", adds
        return "black now" if s.brightness < BLACK else "not black lately", 0.0

    def explain(self, s: Signals, now: float) -> str:
        if self._forced is not None and now < self._forced_until:
            return f"Decision: {self.state}, held by a button press for {self._forced_until - now:.0f} more seconds."
        if s.dark:
            return f"Decision: {self.state}. The screen is dark, and after {DARK_RESET_SECONDS:.0f} seconds dark it goes back to game."
        rate, total = self._rate(s), f"The evidence adds up to {self._total(s):+.1f}"
        if self.state == GAME and rate < 0:
            return f"Decision: game for now. {total}, so it calls an ad in {self.level / -rate:.1f} seconds unless that changes."
        if self.state == AD and rate > 0:
            return f"Decision: ad for now. {total}, so it calls the game in {(1 - self.level) / rate:.1f} seconds."
        return f"Decision: {self.state}. {total}."

    def _switch(self, state: str, reason: str) -> None:
        self.state, self.reason = state, reason
        self.level = 1.0 if state == GAME else 0.0
        self._black_looks, self._black_until = 0, 0.0

    def _rate(self, s: Signals) -> float:
        total = self._total(s)
        return total / (GAME_NEEDS if total > 0 else self.preset.ad_needs)

    def _total(self, s: Signals) -> float:
        return GAME_LEAN + self._black(s) + self._shot(s) + self._bug(s) + self._logo(s) + self._scene(s)

    def _black(self, s: Signals) -> float:
        """Without a picture model a clear ad only scores -2.67, so there black never leans toward the game."""
        if s.t >= self._black_until:
            return 0.0
        if self.state == GAME:
            return -BLACK_LEAN
        return 0.0 if s.picture is None or s.brightness < BLACK else BLACK_LEAN

    def _shot(self, s: Signals) -> float:
        return SHOT_WEIGHT * ramp(s.shot_seconds, *SHOT_RAMP) if self.state == AD else 0.0

    def _bug(self, s: Signals) -> float:
        return BUG_WEIGHT * ramp(s.bug_score, *BUG_RAMP)

    def _logo(self, s: Signals) -> float:
        """Stands in for a missing score bug, so the two together count no more than one of them."""
        return max(0.0, BUG_WEIGHT * ramp(s.logo_score, *LOGO_RAMP) - self._bug(s))

    def _scene(self, s: Signals) -> float:
        """Sports without a trained picture model go by the field, which fills slowly since ads can be full of grass."""
        if s.picture is None:
            return float(np.interp(self._field(s), *FIELD_EVIDENCE))
        return min(PICTURE_CAP, max(-PICTURE_CAP, s.picture))

    def _field(self, s: Signals) -> float:
        if not s.field_learned:
            return 0.0
        f, lines = self.sport.field, self.sport.lines
        if lines.enabled and s.lines >= lines.min_count and s.field_share >= f.min_share:
            return 1.0
        return ramp(s.field_share, f.min_share / 2, f.strong_share)
