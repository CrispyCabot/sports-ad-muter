from dataclasses import dataclass

from .detector import Signals
from .sports import SportProfile

GAME = "game"
AD = "ad"
DARK_RESET_SECONDS = 20.0


@dataclass(frozen=True)
class Preset:
    ad_after: float
    game_after: float
    bug_threshold: float
    field_scale: float


PRESETS = {
    "conservative": Preset(ad_after=6.0, game_after=1.5, bug_threshold=0.45, field_scale=0.8),
    "balanced": Preset(ad_after=4.0, game_after=2.0, bug_threshold=0.5, field_scale=1.0),
    "aggressive": Preset(ad_after=3.0, game_after=2.5, bug_threshold=0.55, field_scale=1.15),
}


class Decider:
    """Turns per-frame signals into game or ad, with time rules so single odd frames change nothing."""

    def __init__(self, sport: SportProfile, preset: str):
        self.sport = sport
        self.set_preset(preset)
        self.state = GAME
        self.reason = "starting"
        self._not_game_since: float | None = None
        self._game_since: float | None = None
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
        self.state = state
        self.reason = "button press"
        self._not_game_since = self._game_since = None

    def evidence(self, s: Signals) -> tuple[bool, bool]:
        bug = s.bug_score >= self.preset.bug_threshold
        f = self.sport.field
        min_share = f.min_share * self.preset.field_scale
        strong_share = f.strong_share * self.preset.field_scale
        lines_ok = not self.sport.lines.enabled or s.lines >= self.sport.lines.min_count
        field = s.field_learned and (s.field_share >= strong_share or (s.field_share >= min_share and lines_ok))
        return bug, field

    def update(self, s: Signals) -> str:
        now = s.t
        if self._forced is not None:
            if now < self._forced_until:
                return self.state
            self._forced = None

        if s.dark:
            self._dark_since = self._dark_since if self._dark_since is not None else now
            if now - self._dark_since >= DARK_RESET_SECONDS:
                self.state, self.reason = GAME, "screen dark"
                self._not_game_since = self._game_since = None
                return self.state
        else:
            self._dark_since = None

        bug, field = self.evidence(s)
        game_like = (bug or field) and not s.dark

        if self.state == GAME:
            self._game_since = None
            if game_like:
                self._not_game_since = None
            else:
                self._not_game_since = self._not_game_since if self._not_game_since is not None else now
                if now - self._not_game_since >= self.preset.ad_after:
                    self.state, self.reason = AD, "no score bug and no field"
                    self._not_game_since = None
        else:
            self._not_game_since = None
            if game_like:
                self._game_since = self._game_since if self._game_since is not None else now
                if now - self._game_since >= self.preset.game_after:
                    self.state = GAME
                    self.reason = "score bug back" if bug else "field back"
                    self._game_since = None
            else:
                self._game_since = None
        return self.state
