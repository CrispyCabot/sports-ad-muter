from dataclasses import dataclass

from .detector import Signals
from .sports import SportProfile

GAME = "game"
AD = "ad"
DARK_RESET_SECONDS = 20.0
ENOUGH = 0.3
BUG_RAMP = (-0.08, 0.15)
MAX_STEP = 1.0


@dataclass(frozen=True)
class Preset:
    ad_after: float
    game_after: float
    field_after: float
    bug_threshold: float
    field_scale: float


PRESETS = {
    "conservative": Preset(ad_after=5.0, game_after=1.0, field_after=10.0, bug_threshold=0.5, field_scale=0.9),
    "balanced": Preset(ad_after=3.0, game_after=1.0, field_after=15.0, bug_threshold=0.5, field_scale=1.0),
    "aggressive": Preset(ad_after=2.0, game_after=1.0, field_after=20.0, bug_threshold=0.5, field_scale=1.15),
}


def ramp(value: float, low: float, high: float) -> float:
    return min(1.0, max(0.0, (value - low) / (high - low)))


class Decider:
    """Keeps a 0 to 1 game level that signals fill and drain. Empty means ad, full means game."""

    def __init__(self, sport: SportProfile, preset: str):
        self.sport = sport
        self.set_preset(preset)
        self.state = GAME
        self.reason = "starting"
        self.level = 1.0
        self._last_t: float | None = None
        self._dark_since: float | None = None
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

    def evidence(self, s: Signals) -> tuple[bool, bool]:
        return self._bug(s) >= ENOUGH, self._field(s) >= ENOUGH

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

        self.level = min(1.0, max(0.0, self.level + elapsed * self._rate(s)))
        if self.state == GAME and self.level <= 0:
            self._switch(AD, "no score bug and no field")
        elif self.state == AD and self.level >= 1:
            self._switch(GAME, "score bug back" if self._bug(s) >= ENOUGH else "field back")
        return self.state

    def explain(self, s: Signals, now: float) -> list[str]:
        """Plain sentences on how each signal adds up to the current decision."""
        bug, field = self._bug(s), self._field(s)
        return [self._explain_bug(s, bug), self._explain_field(s, field), self._explain_decision(s, bug, field, now)]

    def _explain_bug(self, s: Signals, bug: float) -> str:
        if not s.bug_name:
            return "Score bug: none learned for this sport, so it gives no game evidence."
        low, high = (self.preset.bug_threshold + d for d in BUG_RAMP)
        counts = low + ENOUGH * (high - low)
        return (f"Score bug: best match is {s.bug_name} at {s.bug_score:.2f}. It counts from {counts:.2f} and is full proof "
                f"of the game at {high:.2f}, so {bug:.0%} game evidence.")

    def _explain_field(self, s: Signals, field: float) -> str:
        if not s.field_learned:
            return "Field: its color isn't learned yet, so it gives no game evidence. It's learned while the score bug shows."
        f, lines = self.sport.field, self.sport.lines
        min_share, strong_share = (v * self.preset.field_scale for v in (f.min_share, f.strong_share))
        counts = min_share / 2 + ENOUGH * (strong_share - min_share / 2)
        text = f"Field: {s.field_share:.0%} of the screen"
        if lines.enabled:
            text += f" with {s.lines} field lines"
            if s.lines >= lines.min_count and s.field_share >= min_share:
                return text + f". {lines.min_count} or more lines with at least {min_share:.0%} field is full proof of the game."
        return text + f". Field counts from {counts:.0%} and is full proof at {strong_share:.0%}, so {field:.0%} game evidence."

    def _explain_decision(self, s: Signals, bug: float, field: float, now: float) -> str:
        if self._forced is not None and now < self._forced_until:
            return f"Decision: {self.state}, held by a button press for {self._forced_until - now:.0f} more seconds."
        if s.dark:
            return f"Decision: {self.state}. The screen is dark, and after {DARK_RESET_SECONDS:.0f} seconds dark it goes back to game."
        rate = self._rate(s)
        if self.state == GAME:
            shown = 1 - (1 - bug) * (1 - field)
            if shown >= ENOUGH:
                return f"Decision: game. Together that's {shown:.0%} game evidence, at least the {ENOUGH:.0%} needed."
            return (f"Decision: game for now. Together that's {shown:.0%} game evidence, under the {ENOUGH:.0%} needed, "
                    f"so it calls an ad in {self.level / -rate:.1f} seconds unless that changes.")
        if bug >= ENOUGH:
            return f"Decision: ad for now. The score bug is back, so it calls the game in {(1 - self.level) / rate:.1f} seconds."
        if field >= ENOUGH:
            return (f"Decision: ad for now. The field is back without the score bug, so it calls the game slowly, "
                    f"in {(1 - self.level) / rate:.1f} seconds, since ads can be full of grass.")
        return "Decision: ad. Neither the score bug nor the field counts."

    def _switch(self, state: str, reason: str) -> None:
        self.state, self.reason = state, reason
        self.level = 1.0 if state == GAME else 0.0

    def _rate(self, s: Signals) -> float:
        bug, field = (0.0, 0.0) if s.dark else (self._bug(s), self._field(s))
        p = self.preset
        if self.state == GAME:
            shown = 1 - (1 - bug) * (1 - field)
            if shown >= ENOUGH:
                return (shown - ENOUGH) / (1 - ENOUGH) / p.game_after
            return (shown / ENOUGH - 1) / p.ad_after
        # Ads can be full of grass, so field alone unmutes slowly.
        if bug >= ENOUGH:
            return (bug - ENOUGH) / (1 - ENOUGH) / p.game_after
        if field >= ENOUGH:
            return (field - ENOUGH) / (1 - ENOUGH) / p.field_after
        return -1 / p.ad_after

    def _bug(self, s: Signals) -> float:
        low, high = BUG_RAMP
        return ramp(s.bug_score, self.preset.bug_threshold + low, self.preset.bug_threshold + high)

    def _field(self, s: Signals) -> float:
        if not s.field_learned:
            return 0.0
        f = self.sport.field
        min_share, strong_share = (v * self.preset.field_scale for v in (f.min_share, f.strong_share))
        if self.sport.lines.enabled and s.lines >= self.sport.lines.min_count and s.field_share >= min_share:
            return 1.0
        return ramp(s.field_share, min_share / 2, strong_share)
