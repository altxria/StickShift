"""Advance actions, collect all attack contacts, then resolve them together."""

from dataclasses import dataclass
from math import cos, radians, sin

from controls.state import Button, InputState
from gameplay.attacks import Action, AttackAction, Strike
from gameplay.fighter import Fighter
from gameplay.grapples import Grapples, WHIFF_END
from gameplay.hitboxes import Box, sweep_time
from gameplay.ledge import tick_ledge, try_grab
from gameplay.physics import move_body
from gameplay.projectiles import Projectile
from stages.base import Stage

DODGE_TICKS = 17
BREAK_TICKS = 65
PARRY_WINDOW = 2
TIMED = {Action.DODGE, Action.HITSTUN, Action.SHIELD_BREAK, Action.LANDING_LAG, Action.LEDGE_HANG,
         Action.LEDGE_CLIMB, Action.GRAB, Action.THROW}


@dataclass(frozen=True)
class Effect:
    kind: str
    x: float
    y: float
    player: int
    strength: float = 1.0


@dataclass(frozen=True)
class ProjectilePose:
    owner: int
    box: Box
    facing: int
    kind: str = ""


@dataclass
class AwakeningCast:
    landed: bool = False


@dataclass(frozen=True)
class Contact:
    source: int
    target: int
    strike: Strike
    facing: int
    shielded: bool
    position: tuple[float, float]
    melee: bool
    area: bool = False
    awakening: AwakeningCast | None = None


def dodge_invincible(fighter: Fighter) -> bool:
    return fighter.combat.action == Action.DODGE and 3 <= DODGE_TICKS - fighter.combat.remaining <= 11


def shield_box(fighter: Fighter) -> Box:
    return Box(fighter.x - 28, fighter.y - 64, 56, 64)


def _pick_attack(fighter: Fighter, controls: InputState) -> tuple[str, int]:
    direction = controls.horizontal
    if controls.just_pressed(Button.SPECIAL):
        if controls.is_held(Button.UP):
            return "up_special", direction or fighter.facing
        if controls.is_held(Button.DOWN):
            return "down_special", direction or fighter.facing
        return ("side_special" if direction else "neutral_special"), direction or fighter.facing
    if controls.is_held(Button.DOWN):
        return ("down" if fighter.grounded else "down_air"), direction or fighter.facing
    if controls.is_held(Button.UP):
        return ("up" if fighter.grounded else "up_air"), direction or fighter.facing
    if not fighter.grounded:
        if not direction:
            return "neutral_air", fighter.facing
        return ("forward_air" if direction == fighter.facing else "back_air"), direction
    if direction:
        running = fighter.horizontal_speed * direction >= fighter.stats.run_speed * 0.84
        return ("dash" if running else "side"), direction
    return "jab", fighter.facing


class Combat:
    def __init__(self) -> None:
        self.projectiles: list[Projectile] = []
        self.hitboxes: list[tuple[int, Box]] = []
        self.effects: list[Effect] = []
        self.items = None
        self.grapples = Grapples()

    def step(self, fighters: list[Fighter], inputs: tuple[InputState, ...], active: list[int], stage: Stage,
             tick: int, damage_multiplier: float, knockback_multiplier: float) -> None:
        self.effects.clear()
        self.hitboxes.clear()
        if self.items:
            inputs, stage = self.items.prepare(self, fighters, inputs, active, stage, tick)
        locked, throws = self.grapples.update(fighters, inputs, active) if self.grapples.holds else (set(), [])
        frozen = {i for i in active if fighters[i].combat.hitlag > 0 or fighters[i].combat.freeze_ticks > 0}
        for index in active:
            fighter = fighters[index]
            state = fighter.combat
            state.grab_immunity = max(0, state.grab_immunity - 1)
            if not fighter.grounded and inputs[index].is_held(Button.UP) and inputs[index].just_pressed(Button.SPECIAL):
                state.recovery_buffer = 14
            else:
                state.recovery_buffer = max(0, state.recovery_buffer - 1)
            state.frost_ticks = max(0, state.frost_ticks - 1)
            state.frost_immunity = max(0, state.frost_immunity - 1)
            state.freeze_ticks = max(0, state.freeze_ticks - 1)
            state.parry_cooldown = max(0, state.parry_cooldown - 1)
            state.barrier_cooldown = max(0, state.barrier_cooldown - 1)
            if state.barrier_ticks:
                state.barrier_ticks -= 1
                if not state.barrier_ticks:
                    state.barrier = None
            if index in frozen:
                state.hitlag = max(0, state.hitlag - 1)
            elif index not in locked:
                self._move_fighter(index, fighter, inputs[index], stage, fighters, active)

        for index in active:
            state = fighters[index].combat
            if index not in frozen and index not in locked and state.action in TIMED:
                state.remaining = max(0, state.remaining - 1)

        # Snapshot defenses for this tick before applying any hit, including trades.
        targets = {
            i: (shield_box(fighters[i]) if fighters[i].combat.action == Action.SHIELD else fighters[i].hurtbox,
                fighters[i].combat.action == Action.SHIELD)
            for i in active if not fighters[i].invincibility_ticks and not dodge_invincible(fighters[i])
        }
        contacts = self._melee_contacts(fighters, active, frozen, targets)
        contacts.extend(self._move_projectiles(stage, targets, fighters, active))
        if self.items:
            contacts.extend(self.items.area_contacts(fighters, active, targets, self.hitboxes, self.projectiles))
        if any(fighters[i].combat.action == Action.GRAB for i in active):
            blocked = locked | {contact.target for contact in contacts}
            for index, x, y in self.grapples.catch(fighters, inputs, active, frozen, stage, blocked):
                self.effects.append(Effect("grab", x, y, index))
        contacts.extend(throws)

        self._resolve(fighters, contacts, tick, damage_multiplier, knockback_multiplier)
        if self.items:
            self.effects.extend(Effect(*event) for event in self.items.events)
            self.items.events.clear()

    def _move_fighter(self, index: int, fighter: Fighter, controls: InputState, stage: Stage, fighters, active) -> None:
        state = fighter.combat
        if tick_ledge(fighter, controls, stage.main):
            return
        if state.action in TIMED and state.remaining == 0:
            if state.action == Action.SHIELD_BREAK:
                state.guard = max(state.guard, 35.0)
            state.enter(Action.READY)
        if state.attack and state.attack.frame == state.attack.definition.total_frames - 1:
            state.enter(Action.READY)
        if state.action == Action.READY and state.recovery_buffer and not fighter.grounded and state.recovery_available:
            controls = InputState(controls.held | Button.UP, controls.pressed | Button.SPECIAL, controls.released)
        shield_held = controls.is_held(Button.SHIELD)
        if state.action == Action.SHIELD and (not shield_held or not fighter.grounded):
            state.enter(Action.READY)
        if state.action in (Action.READY, Action.SHIELD) and controls.just_pressed(Button.SHIELD):
            direction = controls.horizontal
            if fighter.grounded and (direction or controls.is_held(Button.DOWN)):
                state.enter(Action.DODGE, DODGE_TICKS)
                fighter.horizontal_speed = direction * 8.0
                self.effects.append(Effect("dodge", fighter.x, fighter.y - 22, index))
            elif not fighter.grounded and state.air_dodge_available:
                state.enter(Action.DODGE, DODGE_TICKS)
                state.air_dodge_available = False
                vertical = int(controls.is_held(Button.DOWN)) - int(controls.is_held(Button.UP))
                fighter.horizontal_speed = direction * 8.5
                fighter.vertical_speed = vertical * 7.0
                fighter.variable_jump = False
                self.effects.append(Effect("dodge", fighter.x, fighter.y - 22, index))
        if state.action in (Action.READY, Action.SHIELD) and fighter.grounded and controls.just_pressed(Button.FIGHTER_GRAB):
            fighter.facing = controls.horizontal or fighter.facing
            fighter.invincibility_ticks = 0
            state.enter(Action.GRAB, WHIFF_END)
            self.effects.append(Effect("attack", fighter.x, fighter.y - 30, index))
        if state.action == Action.READY:
            if shield_held and fighter.grounded:
                state.enter(Action.SHIELD)
                state.shield_age = 0 if controls.just_pressed(Button.SHIELD) else PARRY_WINDOW
            elif controls.just_pressed(Button.ATTACK | Button.SPECIAL) or (
                self.items and controls.just_pressed(Button.AWAKEN) and self.items.inventory[index].awakening
            ):
                key, facing = _pick_attack(fighter, controls)
                special = controls.just_pressed(Button.SPECIAL)
                definition = (self.items.choose_attack(index, fighter, key, controls.just_pressed(Button.AWAKEN), special)
                              if self.items else fighter.character.attacks[key])
                if ((not definition.ground_only or fighter.grounded)
                        and (not definition.recovery_move or state.recovery_available)
                        and (not definition.barrier or not state.barrier_cooldown)):
                    if key != "back_air":
                        fighter.facing = facing
                    state.enter(Action.ATTACK)
                    state.attack = AttackAction(definition, facing, controls.horizontal)
                    if definition.recovery_move:
                        state.recovery_buffer = 0
                        if not fighter.grounded:
                            fighter.vertical_speed = min(fighter.vertical_speed, 1.0)
                            fighter.fast_falling = False
                    if self.items:
                        self.items.commit_attack(index, definition, special)
                    fighter.invincibility_ticks = 0  # Spawn protection ends when you attack.
                    fighter.jump_buffer = 0

        if state.action == Action.SHIELD:
            state.shield_age += 1
            state.guard_delay = 24
            state.guard -= 0.42
            fighter.horizontal_speed = 0.0
            if state.guard <= 0:
                self._break_shield(index, fighter)
        elif state.guard_delay:
            state.guard_delay -= 1
        elif state.action != Action.SHIELD_BREAK:
            state.guard = min(100.0, state.guard + 0.67)

        attack = state.attack
        gravity_scale = 1.0
        if attack is not None:
            attack.frame += 1
            move = attack.definition
            burst = move.burst
            if burst and attack.frame >= move.startup:
                if move.phase(attack.frame) == "active":
                    gravity_scale = burst.gravity_scale
                if attack.frame == move.startup:
                    direction = attack.direction if burst.steerable else attack.facing
                    if burst.blink:
                        dx, dy = burst.blink
                        dx *= direction
                        edge = stage.main
                        margin = fighter.stats.half_width + 1
                        if move.recovery_move and fighter.y + dy > edge.y:
                            if fighter.x <= edge.x - margin and dx > 0:
                                dx = min(dx, edge.x - margin - fighter.x)
                            elif fighter.x >= edge.right + margin and dx < 0:
                                dx = max(dx, edge.right + margin - fighter.x)
                        self.effects.append(Effect("blink", fighter.x, fighter.y - 33, index))
                        warp = move_body(fighter.x, fighter.y, dx, dy, fighter.stats.half_width,
                                         fighter.stats.body_height, stage.platforms)
                        fighter.x, fighter.y = warp.x, warp.y
                        fighter.grounded = warp.support is not None
                    if burst.x is not None:
                        fighter.horizontal_speed = burst.x * direction
                    if burst.y is not None:
                        edge = stage.main
                        deep = move.recovery_move and fighter.y > edge.y + 80
                        boost = 1 + min(.32, (fighter.y - edge.y - 80) / 520) if deep else 1
                        fighter.vertical_speed = burst.y * boost
                        fighter.variable_jump = fighter.fast_falling = False
                        fighter.coyote_left = 0
                    if move.recovery_move:
                        state.recovery_available = False
                elif move.phase(attack.frame) == "recovery":
                    drag = min(0.78, burst.recovery_drag) if fighter.grounded else burst.recovery_drag
                    fighter.horizontal_speed *= drag
                if burst.steer and not fighter.grounded and controls.horizontal:
                    cap = max(fighter.stats.air_speed * 1.3, abs(fighter.horizontal_speed))
                    fighter.horizontal_speed = max(-cap, min(cap, fighter.horizontal_speed + burst.steer * controls.horizontal))
            elif attack.frame == 0 and move.impulse:
                fighter.horizontal_speed = move.impulse * attack.facing
            elif fighter.grounded:
                fighter.horizontal_speed *= 0.78
        elif state.action == Action.HITSTUN:
            fighter.horizontal_speed = fighter.horizontal_speed * 0.966 + controls.horizontal * 0.14
        elif state.action == Action.DODGE:
            fighter.horizontal_speed *= 0.91
        elif state.action in (Action.SHIELD_BREAK, Action.LANDING_LAG, Action.GRAB, Action.THROW):
            fighter.horizontal_speed *= 0.8

        was_grounded = fighter.grounded
        fighter.move(controls, stage, locked=state.action != Action.READY, gravity_scale=gravity_scale)
        edge = stage.main
        if (not fighter.grounded and not fighter.ledge_used and (fighter.x < edge.x or fighter.x > edge.right)
                and edge.y + 3 <= fighter.y <= edge.y + 83):
            occupied = {fighters[i].ledge_side for i in active if i != index and fighters[i].combat.action in (Action.LEDGE_HANG, Action.LEDGE_CLIMB)}
            if try_grab(fighter, controls, edge, occupied):
                self.effects.append(Effect("land_dust", fighter.x, edge.y + 2, index))
                return
        if fighter.grounded:
            state.air_dodge_available = True
            state.recovery_available = True
            if not was_grounded and attack and attack.definition.landing_lag:
                state.enter(Action.LANDING_LAG, attack.definition.landing_lag)
        if state.action == Action.SHIELD and not fighter.grounded:
            state.enter(Action.READY)

        attack = state.attack
        if attack and attack.frame == attack.definition.startup:
            self._activate(index, fighter, attack, stage, fighters, active)

    def _activate(self, index: int, fighter: Fighter, attack: AttackAction, stage: Stage, fighters, active) -> None:
        move = attack.definition
        if move.ground_only and not fighter.grounded:
            return
        if self.items and move.behavior:
            self.items.activate(index, fighter, attack, stage, fighters, active)
        cue = ("special" if move.animation.endswith("special") else "air_attack" if move.animation.endswith("air")
               else "heavy" if move.startup >= 8 or move.strike.damage >= 12 else "attack")
        if move.behavior != "awakening" and not move.projectile:
            self.effects.append(Effect(cue, fighter.x, fighter.y - 30, index))
        if move.barrier:
            fighter.combat.barrier = move.barrier
            fighter.combat.barrier_ticks = move.barrier.duration
            fighter.combat.barrier_cooldown = move.barrier.cooldown
        if move.projectile:
            spec = move.projectile
            x, y = fighter.x + 24 * attack.facing, fighter.y - 36
            edge = None
            if spec.ground_wave:
                platform = next((p for p in stage.platforms if p.y == fighter.y and p.x < x < p.right), None)
                if platform is None:
                    return
                y = platform.y - spec.height / 2 - 1
                edge = platform.right if attack.facing > 0 else platform.x
            self.projectiles.append(Projectile(index, x, y, attack.facing, spec, spec.lifetime, spec.vertical_speed, edge))
            self.effects.append(Effect("cast", x, y, index))
        if move.effect:
            y = fighter.y if move.effect in ("eruption", "flame_rise", "geyser", "quake", "pillar", "ice_spikes") else fighter.y - 33
            self.effects.append(Effect(move.effect, fighter.x, y, index, 1.25))

    def _melee_contacts(self, fighters: list[Fighter], active: list[int], frozen: set[int],
                        targets: dict[int, tuple[Box, bool]]) -> list[Contact]:
        contacts = []
        attacks = []
        for index in active:
            fighter = fighters[index]
            attack = fighter.combat.attack
            if index in frozen or not attack or attack.definition.phase(attack.frame) != "active":
                continue
            if attack.definition.ground_only and not fighter.grounded:
                continue
            boxes = tuple(box.at(fighter.x, fighter.y, attack.facing) for box in attack.definition.hitboxes)
            if self.items and self.items.pickups:
                attacks.append((index, attack, boxes))
            self.hitboxes.extend((index, box) for box in boxes)
            for target, (hurtbox, shielded) in targets.items():
                if target == index or target in attack.hit_targets:
                    continue
                if any(box.overlaps(hurtbox) for box in boxes):
                    attack.hit_targets.add(target)
                    facing = attack.facing
                    if attack.definition.radial and hurtbox.center[0] != fighter.x:
                        facing = 1 if hurtbox.center[0] > fighter.x else -1
                    contacts.append(Contact(index, target, attack.definition.strike, facing, shielded,
                                            hurtbox.center, True))
        if attacks:
            self.items.hit_pickups(attacks, (), active)
        return contacts

    def _move_projectiles(self, stage: Stage, targets: dict[int, tuple[Box, bool]], fighters, active) -> list[Contact]:
        contacts = []
        surviving = []
        for projectile in self.projectiles:
            dx = projectile.definition.speed * projectile.facing
            spec = projectile.definition
            age = spec.lifetime - projectile.remaining
            if spec.return_tick and age >= spec.return_tick:
                owner = fighters[projectile.owner]
                if age == spec.return_tick:
                    projectile.hit_targets.clear()
                if abs(owner.x - projectile.x) < 16 and abs(owner.y - 32 - projectile.y) < 22:
                    continue
                projectile.facing = 1 if owner.x >= projectile.x else -1
                dx = max(-spec.speed, min(spec.speed, owner.x - projectile.x))
                projectile.vertical_speed = max(-8, min(8, (owner.y - 32 - projectile.y) / 5))
            projectile.vertical_speed += projectile.definition.gravity
            dy = projectile.vertical_speed
            wall = projectile.stage_contact(stage, dx, dy)
            potential = []
            for index, (hurtbox, shielded) in targets.items():
                if index == projectile.owner or index in projectile.hit_targets:
                    continue
                time = sweep_time(projectile.box, dx, dy, hurtbox)
                if time is not None and (wall is None or time < wall):
                    potential.append((time, index, shielded))
            for time, target, shielded in sorted(potential):
                point = (projectile.x + dx * time, projectile.y + dy * time)
                if self.items and self.items.has(target, "mirror") and projectile.reflected < 3:
                    projectile.owner = target
                    projectile.reflected += 1
                    projectile.facing *= -1
                    projectile.ground_edge = None
                    projectile.hit_targets.clear()
                    projectile.x, projectile.y = point
                    projectile.remaining -= 1
                    if projectile.remaining:
                        surviving.append(projectile)
                    break
                if self.items and spec.payload:
                    self.items.project_impact(projectile, *point, target if not shielded else None)
                    if spec.payload != "glacial":
                        break
                contacts.append(Contact(projectile.owner, target, projectile.definition.strike, projectile.facing,
                                        shielded, point, False))
                projectile.hit_targets.add(target)
                if not projectile.definition.piercing:
                    break
            if self.items and self.items.pickups:
                reach = min([1.0] + ([wall] if wall is not None else []) + ([potential[0][0]] if potential and not spec.piercing else []))
                self.items.hit_pickups((), ((projectile, dx * reach, dy * reach),), active)
            if potential and (not spec.piercing or surviving and surviving[-1] is projectile):
                continue
            if wall is not None:
                self.effects.append(Effect("impact", projectile.x + dx * wall, projectile.y + dy * wall,
                                           projectile.owner, 0.65))
                if spec.bounces > projectile.bounced and dy > 0:
                    projectile.bounced += 1
                    projectile.x += dx * max(0, wall - .01)
                    projectile.y += dy * max(0, wall - .01)
                    projectile.vertical_speed = -max(4, dy * .65)
                    projectile.remaining -= 1
                    if projectile.remaining:
                        surviving.append(projectile)
                elif self.items and spec.payload:
                    self.items.project_impact(projectile, projectile.x + dx * wall, projectile.y + dy * wall)
                continue
            projectile.x, projectile.y = projectile.x + dx, projectile.y + dy
            projectile.remaining -= 1
            if projectile.remaining > 0 and not stage.outside_blast_zone(projectile.x, projectile.y):
                surviving.append(projectile)
            elif self.items and spec.payload and not stage.outside_blast_zone(projectile.x, projectile.y):
                self.items.project_impact(projectile, projectile.x, projectile.y)
        self.projectiles = surviving
        return contacts

    def _resolve(self, fighters: list[Fighter], contacts: list[Contact], tick: int,
                 damage_multiplier: float, knockback_multiplier: float) -> None:
        by_target: dict[int, list[Contact]] = {}
        for contact in contacts:
            by_target.setdefault(contact.target, []).append(contact)
            if contact.melee:
                attacker = fighters[contact.source].combat
                attacker.hitlag = max(attacker.hitlag, contact.strike.hitlag if not contact.shielded else 3)

        parries = {index for index, hits in by_target.items() if hits[0].shielded
                   and fighters[index].combat.shield_age <= PARRY_WINDOW and not fighters[index].combat.parry_cooldown}
        for index, hits in by_target.items():
            target = fighters[index]
            state = target.combat
            if hits[0].shielded:
                if index in parries:
                    state.parry_cooldown = 36
                    state.guard = min(100.0, state.guard + 8)
                    self.effects.append(Effect("parry", *hits[0].position, index, 1.5))
                    for hit in hits:
                        if hit.melee:
                            attacker = fighters[hit.source].combat
                            attacker.hitlag = max(attacker.hitlag, 9)
                    continue
                state.guard -= sum(hit.strike.damage for hit in hits) * 2.65 * damage_multiplier
                state.guard_delay = 24
                state.hitlag = max(state.hitlag, 3)
                self.effects.append(Effect("block", *hits[0].position, index))
                if state.guard <= 0:
                    self._break_shield(index, target)
                continue

            barrier = state.barrier
            if self.items and self.items.has(index, "spirit"):
                del self.items.inventory[index].buffs["spirit"]
                self.effects.append(Effect("barrier_block", *hits[0].position, index, 1.4))
                hits = hits[1:]
                if not hits:
                    continue
            if barrier:
                # A barrier stops the first projectile to connect. Only regular shield drains guard.
                absorbed = next((hit for hit in hits if not hit.melee and not hit.area), None)
                if absorbed is not None:
                    state.barrier = None
                    state.barrier_ticks = 0
                    self.effects.append(Effect("barrier_block", *absorbed.position, index, 1.5))
                    hits = [hit for hit in hits if hit is not absorbed]
                    if not hits:
                        continue
            for hit in hits:
                if self.items and hit.awakening:
                    self.items.awakening_hits[hit.source] += 1
                    if not hit.awakening.landed:
                        hit.awakening.landed = True
                        self.items.awakening_scores[hit.source] += 1
                damage = hit.strike.damage * damage_multiplier
                if self.items:
                    damage *= (1.36 if self.items.has(hit.source, "berserker") else 1) * (1.28 if self.items.has(index, "berserker") else 1)
                if barrier and hit.melee:
                    damage *= barrier.melee_damage
                target.damage += damage
                target.damage_received += damage
                fighters[hit.source].damage_dealt += damage
            freeze = max(hit.strike.freeze_ticks for hit in hits) if not state.frost_immunity else 0
            state.freeze_ticks = freeze
            frost = max(freeze, *(hit.strike.frost_ticks for hit in hits))
            if frost and not state.frost_immunity:
                state.frost_ticks = frost
                state.frost_immunity = frost + 75
                self.effects.append(Effect("frost", target.x, target.y - 32, index))

            def launch_power(hit: Contact) -> float:
                strike = hit.strike
                power = strike.base_knockback * (1 + target.damage * strike.scaling / 100)
                return power * barrier.melee_knockback if barrier and hit.melee else power

            hit = max(hits, key=lambda contact: (launch_power(contact), -contact.source))
            power = launch_power(hit) / target.stats.weight * knockback_multiplier
            armor = state.attack
            if (armor and armor.definition.phase(armor.frame) == "active" and 0 < power <= armor.definition.armor):
                self.effects.append(Effect("armor", target.x, target.y - 33, index))
                continue
            angle = radians(hit.strike.angle)
            target.horizontal_speed = cos(angle) * power * hit.facing * (-1 if hit.strike.pull else 1) if not freeze else 0
            target.vertical_speed = -sin(angle) * power if not freeze else 0
            if target.grounded and target.vertical_speed > 0:
                target.vertical_speed *= -0.45  # Bounce grounded targets instead of burying them.
            target.variable_jump = target.fast_falling = False
            target.coyote_left = target.jump_buffer = target.land_ticks = 0
            stun = max(impact.strike.hitstun for impact in hits) + min(42, round(power * 0.8))
            state.enter(Action.HITSTUN, 2 if freeze else stun)
            state.hitlag = max(state.hitlag, *(impact.strike.hitlag for impact in hits))
            state.last_hitter, state.last_hit_tick = hit.source, tick
            self.effects.append(Effect("hit", *hit.position, hit.source, min(2.5, 0.7 + power / 17)))

    def _break_shield(self, index: int, fighter: Fighter) -> None:
        fighter.combat.enter(Action.SHIELD_BREAK, BREAK_TICKS)
        fighter.combat.guard = 0.0
        fighter.combat.guard_delay = 26
        fighter.vertical_speed = -8.5
        fighter.variable_jump = False
        self.effects.append(Effect("break", fighter.x, fighter.y - 34, index, 1.65))
