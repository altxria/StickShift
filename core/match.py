"""Configuration and result data for the stock match."""

from dataclasses import dataclass, replace
from pathlib import Path

from core.config import DATA_DIR
from core.game_modes import MODES
from core.settings import read_json_object
from gameplay.item_rules import ITEM_INTERVALS, ITEM_SETS, RARITY_WEIGHTS, valid_weights
from stages.catalog import STAGES

MATCH_PATH = DATA_DIR / "match.json"
MATCH_COUNTDOWN = 180


@dataclass(frozen=True)
class MatchRules:
    stocks: int = 3
    duration_seconds: int = 0
    respawn_ticks: int = 36
    invincibility_ticks: int = 120
    damage_multiplier: float = 1.0
    knockback_multiplier: float = 1.0
    countdown_ticks: int = 0
    training: bool = False
    stage_id: str = "battlefield"
    hazards: bool = False
    item_frequency: str = "off"
    item_weights: tuple[int, ...] = RARITY_WEIGHTS
    item_seed: int | None = None
    item_set: str = "all"
    mode: str = "stock"

    def for_mode(self) -> "MatchRules":
        """Resolve fixed presets at launch; keep the original stock settings for setup."""
        if self.training or self.mode == "stock":
            return self
        preset = MODES[self.mode]
        return replace(self, stocks=1, duration_seconds=preset.seconds, item_frequency="off", item_set="all",
                       stage_id=preset.stage or self.stage_id, hazards=bool(preset.stage) or self.hazards)

    @classmethod
    def load(cls, path: Path = MATCH_PATH) -> "MatchRules":
        values = read_json_object(path)
        defaults = cls()
        stocks = values.get("stocks")
        seconds = values.get("duration_seconds")
        stage_id = values.get("stage")
        frequency = values.get("item_frequency")
        weights = values.get("item_weights")
        seed = values.get("item_seed")
        item_set = values.get("item_set")
        mode = values.get("mode")

        def multiplier(key: str) -> float:
            value = values.get(key)
            return float(value) if type(value) in (int, float) and 0.25 <= value <= 3.0 else 1.0

        return cls(
            stocks=stocks if type(stocks) is int and 1 <= stocks <= 9 else defaults.stocks,
            duration_seconds=seconds if type(seconds) is int and 0 <= seconds <= 3600 else defaults.duration_seconds,
            damage_multiplier=multiplier("damage_multiplier"),
            knockback_multiplier=multiplier("knockback_multiplier"),
            stage_id=stage_id if isinstance(stage_id, str) and stage_id in STAGES else defaults.stage_id,
            hazards=values.get("hazards") is True,
            item_frequency=frequency if isinstance(frequency, str) and frequency in ITEM_INTERVALS else "off",
            item_weights=tuple(weights) if valid_weights(weights) else RARITY_WEIGHTS,
            item_seed=seed if type(seed) is int else None,
            item_set=item_set if isinstance(item_set, str) and item_set in ITEM_SETS else "all",
            mode=mode if isinstance(mode, str) and mode in MODES else "stock",
        )


@dataclass(frozen=True)
class MatchResult:
    # A None winner means a draw; otherwise this is a zero-based player index.
    winner: int | None
    reason: str
