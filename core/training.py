"""Practice commands applied locally to the same simulation as a stock match."""

from dataclasses import dataclass

from gameplay.item_rules import ITEMS
from gameplay.items import MAX_PICKUPS

DRILLS = {
    "Recovery": "Return from below the island. Use Jump, Up + Special, then catch the ledge.",
    "Edgeguard": "Stop the dummy from landing. Try to cover its jump or ledge climb.",
    "Awakening": "Practice the range and timing of your Awakening against the dummy.",
}

@dataclass
class TrainingOptions:
    dummy: str = "Idle"
    start_charged: bool = False
    recovery_side: int = -1
    drill: str = "Recovery"
    drill_active: str = ""
    drill_reset_count: int = 0
    drill_feedback: str = ""
    drill_cast: bool = False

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

    def start_drill(self, sim, damage):
        if not sim.rules.training:
            return
        sim.restart()
        player, dummy = sim.fighters
        main = sim.stage.main
        dummy.damage = damage
        self.drill_active = self.drill
        self.drill_feedback = ""
        self.drill_cast = False
        if self.drill == "Recovery":
            self.start_recovery(sim)
            # Deeper than a normal ledge catch; both the jump and recovery are available.
            player.y += 155
            self.drill_reset_count = player.reset_count
        elif self.drill == "Edgeguard":
            side = self.recovery_side
            edge = main.x if side < 0 else main.right
            player.x, player.facing = edge - side * 48, side
            dummy.respawn((edge + side * 115, main.y + 157), -side, 0)
            dummy.damage = damage
            dummy.grounded = False
            dummy.vertical_speed = 3.5
            self.drill_reset_count = dummy.reset_count
            self.recovery_side *= -1
        else:
            dummy.x = player.x + 112
            self.charge(sim)

    def update_drill(self, sim):
        if not self.drill_active or self.drill_feedback:
            return
        if self.drill_active == "Awakening":
            player = sim.fighters[0]
            attack = player.combat.attack
            self.drill_cast |= attack is not None and attack.definition.behavior == "awakening"
            if self.drill_cast and attack is None and not any(a.owner == 0 and a.kind == player.character.id for a in sim.items.areas):
                self.drill_feedback = ("Awakening landed · Set up the drill to repeat." if sim.items.awakening_hits[0]
                                       else "Awakening missed · Try another position or timing.")
            return
        player = sim.fighters[0 if self.drill_active == "Recovery" else 1]
        if player.reset_count != self.drill_reset_count:
            self.drill_feedback = ("Missed the recovery · Set up the drill to retry." if self.drill_active == "Recovery"
                                   else "Edgeguard landed · Set up the drill to repeat.")
        elif player.grounded:
            self.drill_feedback = ("Back onstage · Set up the drill to try the other side." if self.drill_active == "Recovery"
                                   else "The dummy made it back · Set up the drill to retry.")
