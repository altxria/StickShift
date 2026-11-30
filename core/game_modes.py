"""One catalog for setup, authoritative rules, and the match HUD."""

from dataclasses import dataclass

from core.config import SIMULATION_HZ


@dataclass(frozen=True)
class GameMode:
    name: str
    description: str
    seconds: int = 0
    respawns: bool = False
    stage: str = ""


MODES = {
    "stock": GameMode("Stock match", "Set your own stocks, timer, and items. Last fighter standing wins."),
    "sudden": GameMode("Sudden Shift", "One stock at 125%. Finish the fight in 30 seconds.", 30),
    "king": GameMode("King of the Platform", "Hold the moving zone alone for 12 seconds total. Unlimited respawns.", 90, True),
    "orb": GameMode("Orb Rush", "Break Shift Orbs and land two Awakenings. Unlimited respawns.", 120, True),
    "mirror": GameMode("Mirror Roulette", "Everyone rolls the same fighter each round. First to three wins, up to five rounds.", 45),
    "boss": GameMode("Boss Bout", "Solo vs. Volcanic Earth. Knock out the heavier boss in 60 seconds.", 60, stage="volcanic"),
}

KING_TARGET = 12 * SIMULATION_HZ
KING_ROTATION = 7 * SIMULATION_HZ
ORB_TARGET = 2
ORB_INTERVAL = 4 * SIMULATION_HZ
MIRROR_ROUNDS = 5
MIRROR_WINS = 3
BOSS_NAME = "Volcanic Earth"
