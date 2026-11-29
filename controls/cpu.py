"""Local CPU inputs. Bots have no extra movement, combat or recovery privileges."""

from dataclasses import dataclass
from random import Random

from controls.state import Button, InputState
from gameplay.attacks import Action
from gameplay.fighter import Fighter
from gameplay.hitboxes import sweep_time
from gameplay.item_rules import ITEMS

IDLE = InputState()
DUMMY_MODES = ("Idle", "Shield after hit", "Jump after hit", "Recover", "Sparring CPU")


@dataclass(frozen=True)
class Difficulty:
    decision: int
    defense_chance: float
    pressure: float


DIFFICULTIES = {"Rookie": Difficulty(18, .18, .21), "Standard": Difficulty(10, .52, .54),
                "Expert": Difficulty(5, .84, .81)}


def direction(delta):
    return Button.RIGHT if delta > 0 else Button.LEFT if delta < 0 else Button.NONE


class CPU:
    def __init__(self, slot, difficulty="Standard", *, seed=0, dummy=None):
        self.slot = slot
        self.difficulty = difficulty
        self.level = DIFFICULTIES[difficulty]
        self.random = Random(seed)
        self.dummy = dummy
        self.previous = Button.NONE
        self.plan = Button.NONE
        self.rethink = 0
        self.jump_until = -1
        self.damage = 0.0
        self.follow_up = False
        self.reset_count = -1

    def controls(self, sim) -> InputState:
        me = sim.fighters[self.slot]
        if me.reset_count != self.reset_count:
            self.reset_count = me.reset_count
            self.damage = me.damage
            self.follow_up = False
            self.plan = Button.NONE
            self.rethink = 0
            self.previous = Button.NONE
            self.jump_until = -1
        held = self.choose(sim, me) if me.stocks and not me.respawn_ticks and not sim.countdown_ticks and not sim.result else Button.NONE
        output = InputState(held, held & ~self.previous, self.previous & ~held)
        self.previous = held
        return output

    def choose(self, sim, me: Fighter):
        tick, stage = sim.tick, sim.stage
        if self.dummy == "Idle":
            return Button.NONE
        if self.dummy in ("Jump after hit", "Shield after hit"):
            self.follow_up |= me.damage > self.damage
            self.damage = me.damage
            if self.follow_up and not me.combat.hitlag and me.combat.action in (Action.READY, Action.HITSTUN):
                if me.combat.action == Action.HITSTUN and me.combat.remaining:
                    return Button.NONE
                if self.dummy == "Shield after hit" and me.grounded:
                    self.jump_until = tick + 26  # Also used as the end of the shield hold.
                    self.follow_up = False
                elif self.dummy == "Jump after hit" and (me.grounded or me.air_jumps):
                    self.jump_until = tick + 12
                    self.follow_up = False
            button = Button.SHIELD if self.dummy == "Shield after hit" else Button.JUMP
            return button if tick < self.jump_until else Button.NONE

        if me.combat.action == Action.LEDGE_HANG:
            return Button.NONE if self.previous & Button.UP else Button.UP
        if me.combat.action == Action.LEDGE_CLIMB:
            return Button.NONE

        main = stage.main
        projected = me.x + me.horizontal_speed * 8
        offside = not main.x + 12 <= me.x <= main.right - 12
        corner = offside or not main.x - 8 <= projected <= main.right + 8
        if (not me.grounded and (corner or me.y > main.y + 8)) or (me.grounded and offside and main.y <= me.y):
            self.plan = Button.NONE
            return self.recover(me, main, tick)
        if self.dummy == "Recover":
            return Button.JUMP if tick < self.jump_until else Button.NONE

        enemies = [(i, fighter) for i, fighter in enumerate(sim.fighters)
                   if i != self.slot and fighter.stocks and not fighter.respawn_ticks]
        if not enemies:
            return Button.NONE
        _, foe = min(enemies, key=lambda entry: abs(entry[1].x - me.x) + abs(entry[1].y - me.y) * .75)
        if me.combat.hitlag or me.combat.action in (Action.HITSTUN, Action.SHIELD_BREAK, Action.LANDING_LAG):
            return direction((main.x + main.right) / 2 - me.x) if corner else direction(foe.x - me.x)

        if tick < self.rethink:
            # Reuse movement and held defense, but don't fire an old attack on a later tick.
            return self.plan | (Button.JUMP if tick < self.jump_until else Button.NONE)
        self.rethink = tick + self.level.decision + self.random.randint(0, 3)
        aim = direction(foe.x - me.x) or direction(me.facing)
        facing_target = aim == direction(me.facing)
        distance = abs(foe.x - me.x)
        dy = foe.y - me.y
        action = move = Button.NONE
        guard = (me.grounded and me.combat.guard > 28 and self.threatened(sim, me, foe)
                 and self.random.random() < self.level.defense_chance)
        if guard:
            move = Button.SHIELD
        else:
            inv = sim.items.inventory[self.slot]
            pickup = min((p for p in sim.items.pickups if abs(p.y - me.y + 31) <= 76),
                         key=lambda p: abs(p.x - me.x), default=None)
            if inv.awakening and distance < 210 and abs(dy) < 110:
                action = aim | Button.AWAKEN
            elif inv.held and ITEMS[inv.held].kind != "weapon" and distance < 220 and abs(dy) < 90:
                action = Button.GRAB
            elif pickup and abs(pickup.x - me.x) < 58 and abs(pickup.y - me.y + 28) < 65:
                action = (direction(pickup.x - me.x) | Button.ATTACK) if pickup.kind in ("shift", "crate") else Button.GRAB
            elif dy < -66 and distance < 125 and me.grounded:
                self.jump_until = tick + 13
                move = aim if distance > 36 else Button.NONE
            elif dy > 58 and me.grounded and any(p.one_way and me.y == p.y and p.x <= me.x <= p.right for p in stage.floating):
                move = Button.DOWN
            elif not foe.invincibility_ticks and abs(dy) < 62 and distance <= (78 if not me.grounded else 62):
                if dy < -33 and distance < 45:
                    action = Button.UP | Button.ATTACK
                elif not facing_target:
                    action = aim | Button.ATTACK
                elif distance < 49 and me.grounded and self.random.random() < self.level.pressure * .17:
                    action = Button.DOWN | Button.ATTACK
                elif distance > 27 and self.random.random() < self.level.pressure * .42:
                    action = aim | Button.SPECIAL
                else:
                    action = (aim if distance > 23 else Button.NONE) | Button.ATTACK
            elif (not foe.invincibility_ticks and abs(dy) < 65 and distance < 285 and
                  distance > 82 and self.random.random() < self.level.pressure):
                if me.character.attacks["neutral_special"].projectile and facing_target:
                    action = Button.SPECIAL
                elif distance < 135:
                    action = aim | Button.SPECIAL
                else:
                    move = aim
            else:
                goal = foe.x
                if pickup and abs(pickup.x - me.x) < min(180, distance):
                    goal = pickup.x
                goal = max(main.x + 30, min(main.right - 30, goal))
                if abs(goal - me.x) > 26:
                    move = direction(goal - me.x)
        self.plan = move
        return move | action | (Button.JUMP if tick < self.jump_until else Button.NONE)

    def recover(self, me, main, tick):
        left = me.x < (main.x + main.right) / 2
        edge = main.x if left else main.right
        # Below the lip, stay on the outside until we can clear the solid side.
        below = me.y > main.y + 3
        side = -1 if left else 1
        inside = (me.x - edge) * side < 0
        if below and not inside:
            aim = direction(edge + side * 4 - me.x) if abs(me.x - edge) > 38 else Button.NONE
        elif below:
            aim = direction(side)
        else:
            aim = direction(edge - side * 64 - me.x)
        if me.combat.hitlag or me.combat.action not in (Action.READY, Action.HITSTUN) or me.combat.remaining:
            return aim
        if me.air_jumps and me.vertical_speed >= -2 and (below or me.y > main.y - 135):
            if not self.previous & Button.JUMP:
                self.jump_until = tick + 12
                return aim | Button.JUMP
            return aim
        if (me.combat.recovery_available and me.vertical_speed >= -1 and me.y > main.y - 68
                and not self.previous & Button.SPECIAL):
            return aim | Button.UP | Button.SPECIAL
        return aim | (Button.JUMP if tick < self.jump_until and me.vertical_speed < -2 else Button.NONE)

    def threatened(self, sim, me, foe):
        attack = foe.combat.attack
        if attack and attack.frame < attack.definition.startup + attack.definition.active:
            startup = attack.definition.startup - attack.frame
            if startup <= self.level.decision + 2:
                if any(box.at(foe.x, foe.y, attack.facing).overlaps(me.hurtbox) for box in attack.definition.hitboxes):
                    return True
        horizon = self.level.decision + 3
        return any(shot.owner != self.slot and sweep_time(shot.box, shot.facing * shot.definition.speed * horizon,
                     shot.vertical_speed * horizon, me.hurtbox) is not None for shot in sim.combat.projectiles)
