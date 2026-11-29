"""Short ground grabs and directional throws, independent of the item button."""

from dataclasses import dataclass

from controls.state import Button
from gameplay.attacks import Action, Strike
from gameplay.hitboxes import Box

WINDUP = 7
WHIFF_END = 26
HOLD_TIME = 26
ESCAPE_AFTER = 9
THROWS = {"forward": Strike(11, 9.8, 1.25, 31, 11, 5),
          "back": Strike(12, 10.5, 1.35, 34, 12, 5),
          "up": Strike(9, 9, 1.15, 83, 13, 4),
          "down": Strike(8, 6.4, .85, 61, 15, 4)}


@dataclass
class Hold:
    source: int
    target: int
    age: int = 0
    direction: str = ""
    aim: int = 0


class Grapples:
    def __init__(self):
        self.holds: list[Hold] = []

    def update(self, fighters, inputs, active):
        """Advance existing holds. Return immobilized seats and resolved throws."""
        from gameplay.combat import Contact

        locked, throws = set(), []
        for hold in self.holds[:]:
            source, target = fighters[hold.source], fighters[hold.target]
            if (hold.source not in active or hold.target not in active
                    or source.combat.action != Action.HOLD or target.combat.action != Action.GRABBED):
                self.release(hold, source, target)
                continue
            locked.update((hold.source, hold.target))
            hold.age += 1
            choice = inputs[hold.source]
            if not hold.direction and (choice.just_pressed(Button.ATTACK | Button.FIGHTER_GRAB) or
                                       choice.just_pressed(Button.LEFT | Button.RIGHT | Button.UP | Button.DOWN)):
                self.select_throw(hold, choice)
            # A quick throw beats mash-out; delayed throws give the defender a way out.
            if hold.direction and hold.age >= 5:
                key = hold.direction
                facing = hold.aim or source.facing
                if key == "horizontal":
                    key = "forward" if facing == source.facing else "back"
                self.release(hold, source, target, thrown=True)
                throws.append(Contact(hold.source, hold.target, THROWS[key], facing, False, target.hurtbox.center, True))
            elif (hold.age >= HOLD_TIME or hold.age >= ESCAPE_AFTER and
                  inputs[hold.target].just_pressed(Button.JUMP | Button.FIGHTER_GRAB)):
                self.release(hold, source, target)
        return locked, throws

    def catch(self, fighters, inputs, active, frozen, stage, blocked):
        both = {seat for hold in self.holds for seat in (hold.source, hold.target)}
        attempts = []
        for i in active:
            source = fighters[i]
            if (i in frozen or i in both or i in blocked or source.combat.action != Action.GRAB
                    or source.combat.remaining != WHIFF_END - WINDUP or not source.grounded):
                continue
            reach = Box(3, -50, 44, 47).at(source.x, source.y, source.facing)
            for j in active:
                target = fighters[j]
                if (i == j or j in both or j in blocked or not target.grounded
                        or target.invincibility_ticks or target.combat.grab_immunity
                        or target.combat.action == Action.DODGE or not reach.overlaps(target.hurtbox)):
                    continue
                attempts.append((abs(source.x - target.x), i, j))
        pairs = {(i, j) for _, i, j in attempts}
        caught = []
        for _, i, j in sorted(attempts):
            if i in both or j in both or (j, i) in pairs:
                continue  # Two simultaneous grabs against each other whiff.
            source, target = fighters[i], fighters[j]
            # Don't pull the victim through stage geometry or across a platform edge.
            platform = next((p for p in stage.platforms if source.y == p.y and p.x <= source.x <= p.right), None)
            if platform:
                offset = source.x + source.facing * 30
                target.x = max(platform.x + 4, min(platform.right - 4, offset))
                target.y = source.y
                target.grounded = True
            source.horizontal_speed = target.horizontal_speed = target.vertical_speed = 0
            source.combat.enter(Action.HOLD)
            target.combat.enter(Action.GRABBED)
            target.variable_jump = target.fast_falling = False
            target.jump_buffer = 0
            hold = Hold(i, j)
            self.holds.append(hold)
            both.update((i, j))
            caught.append((i, target.x, target.y - 30))
        return caught

    @staticmethod
    def select_throw(hold, controls):
        if controls.is_held(Button.UP):
            hold.direction = "up"
        elif controls.is_held(Button.DOWN):
            hold.direction = "down"
        else:
            hold.direction = "horizontal"
            hold.aim = controls.horizontal

    def release(self, hold, source, target, *, thrown=False):
        self.holds.remove(hold)
        if source.combat.action == Action.HOLD:
            source.combat.enter(Action.THROW if thrown else Action.LANDING_LAG, 14 if thrown else 11)
        if target.combat.action == Action.GRABBED:
            target.combat.enter(Action.READY)
        target.combat.grab_immunity = 45
