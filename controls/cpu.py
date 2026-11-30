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


@dataclass(frozen=True)
class Style:
    spacing: int
    reach: int
    counter: str = ""


STYLES = {"fire": Style(26, 118, "punish"), "water": Style(88, 119, "barrier"),
          "earth": Style(54, 141, "landing"), "air": Style(56, 109, "aerial"),
          "lightning": Style(29, 145, "mark"), "ice": Style(113, 166, "frost"),
          "metal": Style(106, 160, "mine"), "nature": Style(93, 141, "snare"),
          "shadow": Style(44, 131, "crossup"), "light": Style(123, 162, "reflect")}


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

        if me.combat.action == Action.GRABBED:
            return Button.NONE if self.previous & Button.FIGHTER_GRAB else Button.FIGHTER_GRAB
        if me.combat.action == Action.HOLD:
            main = stage.main
            toward_edge = direction(-1 if me.x - main.x < main.right - me.x else 1)
            return Button.ATTACK | (toward_edge if min(me.x - main.x, main.right - me.x) < 125 else Button.UP)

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

        if sim.mode == "king" and sim.zone is not None:
            zone = sim.zone
            center = zone.center[0]
            on_zone = me.grounded and abs(me.y - zone.y - zone.height) <= 1 and zone.x <= me.x <= zone.x + zone.width
            if not on_zone:
                steer = direction(center - me.x) if abs(center - me.x) > 16 else Button.NONE
                if me.y > zone.y + zone.height + 6 and abs(center - me.x) < 124:
                    if (me.grounded or me.air_jumps and me.vertical_speed >= -2) and not self.previous & Button.JUMP:
                        self.jump_until = tick + 12
                    return steer | (Button.JUMP if tick < self.jump_until else Button.NONE)
                if me.grounded and me.y < zone.y and any(p.y == me.y for p in stage.floating):
                    return Button.DOWN | steer
                return steer
            if abs(foe.x - me.x) > 85 or abs(foe.y - me.y) > 58:
                return Button.NONE

        if sim.mode == "orb" and not sim.items.inventory[self.slot].awakening:
            orb = next((p for p in sim.items.pickups if p.kind == "shift"), None)
            if orb:
                delta = orb.x - me.x
                if abs(delta) > 38:
                    return direction(delta)
                if me.y < orb.y - 20 and me.grounded:
                    return Button.DOWN
                if abs(orb.y - (me.y - 37)) < 65:
                    return Button.NONE if self.previous & Button.ATTACK else direction(delta) | Button.ATTACK

        if tick < self.rethink:
            # Reuse movement and held defense, but don't fire an old attack on a later tick.
            return self.plan | (Button.JUMP if tick < self.jump_until else Button.NONE)
        self.rethink = tick + self.level.decision + self.random.randint(0, 3)
        aim = direction(foe.x - me.x) or direction(me.facing)
        facing_target = aim == direction(me.facing)
        distance = abs(foe.x - me.x)
        dy = foe.y - me.y
        style = STYLES[me.character.id]
        special = self.kit_choice(sim, me, foe, style, aim, distance, dy)
        action = move = Button.NONE
        guard = (me.grounded and me.combat.guard > 28 and self.threatened(sim, me, foe)
                 and self.random.random() < self.level.defense_chance)
        if special and special & Button.DOWN and style.counter in ("barrier", "reflect"):
            action = special
        elif guard:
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
            elif (foe.combat.action == Action.SHIELD and not foe.combat.grab_immunity and abs(dy) < 50
                  and distance < 51 and me.grounded and self.level.pressure >= .5):
                action = aim | Button.FIGHTER_GRAB
            elif special:
                action = special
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
                elif distance < style.reach:
                    action = aim | Button.SPECIAL
                else:
                    move = aim
            else:
                # Only back away while there's safe ground; otherwise engage instead of retreating offstage.
                spacing = style.spacing if self.level.pressure >= .5 else min(35, style.spacing)
                goal = foe.x - (1 if aim == Button.RIGHT else -1) * spacing
                if pickup and abs(pickup.x - me.x) < min(180, distance):
                    goal = pickup.x
                goal = max(main.x + 30, min(main.right - 30, goal))
                if abs(goal - me.x) > 12:
                    move = direction(goal - me.x)
                elif not foe.invincibility_ticks and abs(dy) < 60 and distance > 60:
                    action = aim | Button.SPECIAL if distance < style.reach else Button.SPECIAL if facing_target else aim
                elif dy < -39 and distance < 120 and me.grounded:
                    self.jump_until = tick + 13
                    move = aim
        self.plan = move
        return move | action | (Button.JUMP if tick < self.jump_until else Button.NONE)

    def kit_choice(self, sim, me, foe, style, aim, distance, dy):
        if foe.invincibility_ticks or me.combat.action != Action.READY or self.level.pressure < .5:
            return Button.NONE
        counter = style.counter
        owned = (p for p in sim.combat.projectiles if p.owner == self.slot)
        danger = counter in ("barrier", "reflect") and self.threatened(sim, me, foe, ranged_only=True)
        if danger and (counter != "barrier" or not me.combat.barrier_cooldown) and not sim.items.has(self.slot, "mirror"):
            return Button.DOWN | Button.SPECIAL
        if counter == "crossup" and 56 < distance < 190 and abs(dy) < 52 and any(p.definition.return_tick for p in owned):
            return aim | Button.SPECIAL
        if counter == "landing" and me.grounded and distance < 110 and -115 < dy < -14 and foe.vertical_speed > 2:
            return aim | Button.DOWN | Button.SPECIAL
        if counter == "aerial" and not me.grounded and 31 < dy < 110 and distance < 66:
            return aim | Button.DOWN | Button.SPECIAL
        if counter in ("mark", "frost", "mine", "snare") and 75 < distance < style.reach and abs(dy) < 48:
            if (me.grounded or counter in ("mark", "snare")) and self.random.random() < self.level.pressure * .43:
                return aim | Button.DOWN | Button.SPECIAL
        if counter == "punish" and me.grounded and abs(dy) < 36 and distance <= 78 and foe.combat.action in (Action.HITSTUN, Action.LANDING_LAG):
            return aim | Button.DOWN | Button.SPECIAL
        if counter == "barrier" and 65 < distance < style.reach and abs(dy) < 55:
            return aim | Button.SPECIAL
        return Button.NONE

    def recover(self, me, main, tick):
        left = me.x < (main.x + main.right) / 2
        edge = main.x if left else main.right
        # Below the lip, stay on the outside until we can clear the solid side.
        below = me.y > main.y + 3
        side = -1 if left else 1
        inside = (me.x - edge) * side < 0
        if below and not inside:
            # Brake before entering underneath the island. The rise can then follow its side.
            lane = edge + side * (me.stats.half_width + 16)
            predicted = me.x + me.horizontal_speed * 6
            aim = direction(lane - predicted) if abs(lane - predicted) > 12 else Button.NONE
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
            return (aim if below and inside else direction(-side)) | Button.UP | Button.SPECIAL
        return aim | (Button.JUMP if tick < self.jump_until and me.vertical_speed < -2 else Button.NONE)

    def threatened(self, sim, me, foe, *, ranged_only=False):
        attack = foe.combat.attack
        if not ranged_only and attack and attack.frame < attack.definition.startup + attack.definition.active:
            startup = attack.definition.startup - attack.frame
            if startup <= self.level.decision + 2:
                if any(box.at(foe.x, foe.y, attack.facing).overlaps(me.hurtbox) for box in attack.definition.hitboxes):
                    return True
        horizon = self.level.decision + 3
        return any(shot.owner != self.slot and sweep_time(shot.box, shot.facing * shot.definition.speed * horizon,
                     shot.vertical_speed * horizon, me.hurtbox) is not None for shot in sim.combat.projectiles)
