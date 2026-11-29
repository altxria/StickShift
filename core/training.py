"""Practice commands applied locally to the same simulation as a stock match."""

from dataclasses import dataclass

from gameplay.item_rules import ITEMS
from gameplay.items import MAX_PICKUPS


@dataclass
class TrainingOptions:
    dummy: str = "Idle"
    start_charged: bool = False
    recovery_side: int = -1

    def spawn(self, sim, kind):
        if not sim.rules.training or kind not in ITEMS:
            return False
        player, main = sim.fighters[0], sim.stage.main
        x = max(main.x + 24, min(main.right - 24, player.x + player.facing * 45))
        y = min(main.y - 24, max(sim.stage.blast_top + 30, player.y - 34))
        sim.items.tick = sim.tick
        # Keep dropped practice items near the player without replacing a held item.
        if len(sim.items.pickups) >= MAX_PICKUPS:
            sim.items.pickups.pop(0)
        return sim.items.spawn(kind, x, y) is not None

    @staticmethod
    def charge(sim):
        if sim.rules.training:
            sim.items.inventory[0].awakening = True

    def start_recovery(self, sim):
        if not sim.rules.training:
            return
        player, main = sim.fighters[0], sim.stage.main
        side = self.recovery_side
        edge = main.x if side < 0 else main.right
        player.respawn((edge + side * 83, main.y + 79), -side, 0)
        sim.items.clear(0)
        player.grounded = False
        player.vertical_speed = 2.6
        self.recovery_side *= -1
