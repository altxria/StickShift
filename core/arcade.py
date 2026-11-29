"""Three local CPU bouts, with retry and progression independent of rendering."""

from dataclasses import dataclass

from characters import ROSTER
from core.match import MATCH_COUNTDOWN, MatchRules


@dataclass(frozen=True)
class Bout:
    name: str
    arena: str
    opponent: str
    alternate: str


BOUTS = (Bout("Opening round", "battlefield", "water", "fire"),
         Bout("The heavyweight", "volcanic", "earth", "metal"),
         Bout("Final round", "sky", "lightning", "shadow"))


@dataclass
class ArcadeRun:
    fighter: str
    difficulty: str
    round_index: int = 0

    @property
    def bout(self):
        return BOUTS[self.round_index]

    @property
    def lineup(self):
        rival = self.bout.opponent if self.bout.opponent != self.fighter else self.bout.alternate
        return ROSTER[self.fighter], ROSTER[rival]

    @property
    def rules(self):
        return MatchRules(stocks=2, duration_seconds=150, countdown_ticks=MATCH_COUNTDOWN, stage_id=self.bout.arena)

    @property
    def label(self):
        return f"Arcade  {self.round_index + 1}/{len(BOUTS)} · {self.difficulty}"

    def result_action(self, result):
        if result.winner != 0:
            return "Retry · Enter"
        return "New run · Enter" if self.cleared(result) else "Next fight · Enter"

    def cleared(self, result):
        return result.winner == 0 and self.round_index == len(BOUTS) - 1

    def proceed(self, result):
        if result.winner == 0:
            self.round_index = (self.round_index + 1) % len(BOUTS)
