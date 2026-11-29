"""Authoritative 60 Hz match state: no Pygame, clock, or devices required."""

from dataclasses import dataclass

from characters import DEFAULT_LINEUP
from characters.base import Character
from controls.state import InputState
from core.config import SIMULATION_HZ
from core.match import MatchResult, MatchRules
from gameplay.attacks import Action
from gameplay.combat import Combat, Effect, ProjectilePose, dodge_invincible, shield_box
from gameplay.fighter import Fighter, Motion
from gameplay.hitboxes import Box
from gameplay.items import ItemPose, Items
from stages.base import Stage
from stages.battlefield import BATTLEFIELD


@dataclass(frozen=True)
class FighterPose:
    x: float
    y: float
    facing: int
    reset_count: int
    motion: Motion = Motion.IDLE
    motion_tick: int = 0
    stocks: int = 3
    falls: int = 0
    damage: float = 0.0
    respawn_ticks: int = 0
    invincibility_ticks: int = 0
    action: Action = Action.READY
    action_ticks: int = 0
    attack_animation: str = ""
    attack_phase: str = ""
    attack_frame: int = 0
    attack_facing: int = 1
    hitlag: int = 0
    shield: float = 100.0
    hurtbox: Box | None = None
    guard_box: Box | None = None
    dodge_invincible: bool = False
    velocity: tuple[float, float] = (0.0, 0.0)
    damage_dealt: float = 0.0
    damage_received: float = 0.0
    knockouts: int = 0
    attack_timing: tuple[int, int, int] | None = None
    attack_effect: str = ""
    character_id: str = ""
    recovery_available: bool = True
    barrier_ticks: int = 0
    barrier_cooldown: int = 0
    eliminated_tick: int | None = None
    frost_ticks: int = 0
    held_item: str = ""
    item_charges: int = 0
    item_buffs: tuple[str, ...] = ()
    awakening: bool = False
    item_size: float = 1.0


@dataclass(frozen=True)
class Snapshot:
    tick: int
    fighters: tuple[FighterPose, ...]
    remaining_ticks: int | None = None
    result: MatchResult | None = None
    projectiles: tuple[ProjectilePose, ...] = ()
    hitboxes: tuple[tuple[int, Box], ...] = ()
    effects: tuple[Effect, ...] = ()
    countdown_ticks: int = 0
    hazard_phase: str = ""
    items: tuple[ItemPose, ...] = ()


class Simulation:
    def __init__(self, stage: Stage = BATTLEFIELD, rules: MatchRules = MatchRules(),
                 lineup: tuple[Character, ...] = DEFAULT_LINEUP) -> None:
        if not lineup or len(lineup) != len(stage.spawns):
            raise ValueError("Provide one character for each stage spawn")
        self.stage = stage
        self.rules = rules
        self.lineup = lineup
        self.restart()

    def restart(self) -> None:
        self.tick = 0
        self.countdown_ticks = self.rules.countdown_ticks
        self.result: MatchResult | None = None
        self.remaining_ticks = self.rules.duration_seconds * SIMULATION_HZ or None
        self.combat = Combat()
        self.items = self.combat.items = Items(self.rules, len(self.lineup))
        self.eliminated_at: dict[int, int] = {}
        self.vent_hits: set[int] = set()
        self.fighters = [Fighter(x, y, self._spawn_facing(index), self.lineup[index], stocks=self.rules.stocks)
                         for index, (x, y) in enumerate(self.stage.spawns)]

    @staticmethod
    def _spawn_facing(index: int) -> int:
        return 1 if index % 2 == 0 else -1

    def step(self, inputs: tuple[InputState, ...]) -> None:
        if len(inputs) != len(self.fighters):
            raise ValueError("Provide exactly one input state per fighter")
        if self.result is not None:
            return
        if self.countdown_ticks:
            self.countdown_ticks -= 1
            self.tick += 1
            return
        active = []
        for index, fighter in enumerate(self.fighters):
            if not fighter.stocks:
                continue
            if fighter.respawn_ticks:
                fighter.respawn_ticks -= 1
                if fighter.respawn_ticks == 0:
                    self._respawn(index)
                continue
            fighter.invincibility_ticks = max(0, fighter.invincibility_ticks - 1)
            active.append(index)
        self.combat.step(self.fighters, inputs, active, self.stage, self.tick,
                         self.rules.damage_multiplier, self.rules.knockback_multiplier)
        self._stage_hazard(active)
        for index in active:
            fighter = self.fighters[index]
            if self.stage.outside_blast_zone(fighter.x, fighter.y):
                if self.items.protect_stock(index):
                    damage = fighter.damage
                    self._respawn(index)
                    fighter.damage = damage
                    self.combat.effects.append(Effect("item", fighter.x, fighter.y - 32, index))
                    continue
                if self.rules.training:
                    self._respawn(index)
                    continue
                hitter = fighter.combat.last_hitter
                if hitter is not None and self.tick - fighter.combat.last_hit_tick <= 180:
                    self.fighters[hitter].knockouts += 1
                self.combat.effects.append(Effect("ko", fighter.x, fighter.y - 30, index, 2.0))
                fighter.stocks -= 1
                fighter.falls += 1
                fighter.invincibility_ticks = 0
                fighter.damage = 0.0
                self.items.clear(index)
                if fighter.stocks:
                    fighter.respawn_ticks = self.rules.respawn_ticks
                    if not fighter.respawn_ticks:
                        self._respawn(index)
                else:
                    self.eliminated_at[index] = self.tick
        self.tick += 1
        if self.remaining_ticks is not None:
            self.remaining_ticks -= 1
        self._check_result()

    def _hazard_phase(self) -> str:
        if self.rules.hazards and self.stage.vent and not self.countdown_ticks:
            return self.stage.vent.phase(self.tick - self.rules.countdown_ticks)
        return ""

    def _stage_hazard(self, active: list[int]) -> None:
        vent = self.stage.vent
        if not vent or self._hazard_phase() != "active":
            self.vent_hits.clear()
            return
        zone = Box(vent.x, self.stage.main.y - vent.height, vent.width, vent.height + 1)
        for index in active:
            fighter = self.fighters[index]
            if (index in self.vent_hits or fighter.invincibility_ticks or dodge_invincible(fighter)
                    or not zone.overlaps(fighter.hurtbox)):
                continue
            self.vent_hits.add(index)
            if fighter.combat.action == Action.SHIELD:
                fighter.combat.guard = max(0.0, fighter.combat.guard - 20)
                continue
            damage = 9 * self.rules.damage_multiplier
            fighter.damage += damage
            fighter.damage_received += damage
            fighter.horizontal_speed = 1.4 if fighter.x > zone.center[0] else -1.4
            fighter.vertical_speed = -9.5 * self.rules.knockback_multiplier
            fighter.variable_jump = fighter.fast_falling = False
            fighter.jump_buffer = fighter.coyote_left = 0
            fighter.combat.enter(Action.HITSTUN, 17)
            self.combat.effects.append(Effect("vent_hit", fighter.x, fighter.y - 25, index))

    def _respawn(self, index: int) -> None:
        self.items.clear(index)
        self.fighters[index].respawn(self.stage.spawns[index], self._spawn_facing(index), self.rules.invincibility_ticks)

    def _check_result(self) -> None:
        if self.rules.training:
            return
        living = [index for index, fighter in enumerate(self.fighters) if fighter.stocks]
        if len(living) <= 1 and len(self.fighters) > 1:
            self.result = MatchResult(living[0] if living else None, "stocks")
        elif self.remaining_ticks == 0:
            scores = [(fighter.stocks, -fighter.damage) for fighter in self.fighters]
            best = max(scores)
            self.result = MatchResult(scores.index(best) if scores.count(best) == 1 else None, "time")

    def snapshot(self) -> Snapshot:
        poses = []
        for index, fighter in enumerate(self.fighters):
            state = fighter.combat
            inventory = self.items.inventory[index]
            attack = state.attack
            onstage = fighter.stocks and not fighter.respawn_ticks
            poses.append(FighterPose(
                fighter.x, fighter.y, fighter.facing, fighter.reset_count, fighter.motion, fighter.motion_tick,
                fighter.stocks, fighter.falls, fighter.damage, fighter.respawn_ticks, fighter.invincibility_ticks,
                action=state.action, action_ticks=state.remaining, hitlag=state.hitlag, shield=state.guard,
                attack_animation=attack.definition.animation if attack else "",
                attack_phase=attack.definition.phase(attack.frame) if attack else "",
                attack_frame=attack.frame if attack else 0,
                attack_facing=attack.facing if attack else fighter.facing,
                attack_timing=(attack.definition.startup, attack.definition.active, attack.definition.recovery)
                if attack else None,
                attack_effect=attack.definition.effect if attack and (not attack.definition.ground_only or fighter.grounded)
                else "",
                character_id=fighter.character.id, recovery_available=state.recovery_available,
                barrier_ticks=state.barrier_ticks, barrier_cooldown=state.barrier_cooldown,
                eliminated_tick=self.eliminated_at.get(index),
                frost_ticks=state.frost_ticks,
                held_item=inventory.held, item_charges=inventory.charges, item_buffs=tuple(inventory.buffs),
                awakening=inventory.awakening, item_size=fighter.item_size,
                hurtbox=fighter.hurtbox if onstage else None,
                guard_box=shield_box(fighter) if onstage and state.action == Action.SHIELD else None,
                dodge_invincible=dodge_invincible(fighter), velocity=(fighter.horizontal_speed, fighter.vertical_speed),
                damage_dealt=fighter.damage_dealt, damage_received=fighter.damage_received, knockouts=fighter.knockouts,
            ))
        projectiles = tuple(ProjectilePose(shot.owner, shot.box, shot.facing, shot.definition.payload) for shot in self.combat.projectiles)
        return Snapshot(self.tick, tuple(poses), self.remaining_ticks, self.result, projectiles,
                        tuple(self.combat.hitboxes), tuple(self.combat.effects), self.countdown_ticks, self._hazard_phase(), self.items.poses())
