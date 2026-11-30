"""Authoritative 60 Hz match state: no Pygame, clock, or devices required."""

from dataclasses import dataclass, replace
from random import Random

from characters import DEFAULT_LINEUP, ROSTER
from characters.base import Character
from controls.state import InputState
from core.config import SIMULATION_HZ
from core.game_modes import KING_ROTATION, KING_TARGET, MIRROR_ROUNDS, MIRROR_WINS, MODES, ORB_INTERVAL, ORB_TARGET
from core.match import MatchResult, MatchRules
from gameplay.attacks import Action
from gameplay.combat import Combat, Effect, ProjectilePose, dodge_invincible, shield_box
from gameplay.fighter import Fighter, Motion
from gameplay.hitboxes import Box
from gameplay.items import ItemPose, Items
from stages.base import Stage
from stages.battlefield import BATTLEFIELD
from stages.catalog import stage_for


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
    mode: str = "stock"
    scores: tuple[int, ...] = ()
    round_number: int = 1
    zone: Box | None = None
    zone_owner: int | None = None
    round_winner: int | None = None


class Simulation:
    def __init__(self, stage: Stage = BATTLEFIELD, rules: MatchRules = MatchRules(),
                 lineup: tuple[Character, ...] = DEFAULT_LINEUP) -> None:
        if not lineup or len(lineup) != len(stage.spawns):
            raise ValueError("Provide one character for each stage spawn")
        self.rules = rules.for_mode()
        self.mode = "stock" if rules.training else rules.mode
        if self.mode == "boss" and len(lineup) != 2:
            raise ValueError("Boss Bout needs one player and the boss")
        self.stage = stage_for(self.rules.stage_id, len(lineup)) if self.mode == "boss" else stage
        self.original_lineup = lineup
        self.random = Random(rules.item_seed)
        self.restart()

    def restart(self) -> None:
        self.tick = 0
        self.round_number = 1
        self.round_winner = None
        self.scores = [0] * len(self.original_lineup)
        self.lineup = self.original_lineup
        self.fighters = []
        self._start_round()

    def _start_round(self) -> None:
        old_fighters = self.fighters
        if self.mode == "mirror":
            previous = self.lineup[0].id if old_fighters else None
            fighter = self.random.choice(tuple(c for c in ROSTER.values() if c.id != previous))
            self.lineup = (fighter,) * len(self.original_lineup)
        elif self.mode == "boss":
            earth = ROSTER["earth"]
            self.lineup = (self.original_lineup[0], replace(earth, stats=replace(earth.stats, weight=earth.stats.weight * 1.55)))
        self.countdown_ticks = self.rules.countdown_ticks
        self.round_start = self.tick + self.countdown_ticks
        self.result: MatchResult | None = None
        self.remaining_ticks = self.rules.duration_seconds * SIMULATION_HZ or None
        self.combat = Combat()
        self.items = self.combat.items = Items(self.rules, len(self.lineup))
        self.eliminated_at: dict[int, int] = {}
        self.vent_hits: set[int] = set()
        self.fighters = [Fighter(x, y, self._spawn_facing(index), self.lineup[index], stocks=self.rules.stocks)
                         for index, (x, y) in enumerate(self.stage.spawns)]
        for before, after in zip(old_fighters, self.fighters):
            after.reset_count = before.reset_count + 1
            after.damage_dealt, after.damage_received = before.damage_dealt, before.damage_received
            after.falls, after.knockouts = before.falls, before.knockouts
        if self.mode == "sudden":
            for fighter in self.fighters:
                fighter.damage = 125.0
        self.zone = self._king_zone(0) if self.mode == "king" else None
        self.zone_owner = None
        self.next_orb = self.round_start
        self.orb_spawn = 0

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
        if self.mode == "orb":
            self._spawn_orb()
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
                if not MODES[self.mode].respawns:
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
        if self.mode == "king":
            self._score_zone()
        elif self.mode == "orb":
            self.scores[:] = self.items.awakening_scores
        self.tick += 1
        if self.remaining_ticks is not None:
            self.remaining_ticks -= 1
        self._check_result()

    def _king_zone(self, rotation: int) -> Box:
        # Start on the main platform, then call players up to the ledges before returning.
        platforms = sorted(self.stage.floating, key=lambda p: p.x)
        choices = (self.stage.main, *platforms)
        platform = choices[rotation % len(choices)]
        width = min(154, platform.width)
        return Box(platform.x + (platform.width - width) // 2, platform.y - 7, width, 7)

    def _score_zone(self) -> None:
        elapsed = self.rules.duration_seconds * SIMULATION_HZ - self.remaining_ticks
        zone = self.zone = self._king_zone(elapsed // KING_ROTATION)
        occupants = [i for i, f in enumerate(self.fighters) if f.stocks and not f.respawn_ticks and f.grounded
                     and abs(f.y - (zone.y + zone.height)) <= 1 and zone.x <= f.x <= zone.x + zone.width]
        self.zone_owner = occupants[0] if len(occupants) == 1 else None
        if self.zone_owner is not None:
            self.scores[self.zone_owner] += 1

    def _spawn_orb(self) -> None:
        if any(p.kind == "shift" for p in self.items.pickups):
            self.next_orb = self.tick + ORB_INTERVAL
        elif self.tick >= self.next_orb:
            main = self.stage.main
            offset = (0, -0.22, 0.22)[self.orb_spawn % 3]
            self.items.tick = self.tick
            self.items.spawn("shift", main.x + main.width * (0.5 + offset), main.y - 54)
            self.orb_spawn += 1

    def _hazard_phase(self) -> str:
        if self.rules.hazards and self.stage.vent and not self.countdown_ticks:
            return self.stage.vent.phase(self.tick - self.round_start)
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
        if MODES[self.mode].respawns:
            target = KING_TARGET if self.mode == "king" else ORB_TARGET
            if max(self.scores) >= target or self.remaining_ticks == 0:
                self.result = MatchResult(self._leader(self.scores), "objective" if max(self.scores) >= target else "time")
            return
        living = [index for index, fighter in enumerate(self.fighters) if fighter.stocks]
        result = None
        if len(living) <= 1 and len(self.fighters) > 1:
            winner = living[0] if living else 1 if self.mode == "boss" else None
            result = MatchResult(winner, "stocks")
        elif self.remaining_ticks == 0:
            scores = [(fighter.stocks, -fighter.damage) for fighter in self.fighters]
            result = MatchResult(1 if self.mode == "boss" else self._leader(scores), "time")
        if result and self.mode == "mirror":
            if result.winner is not None:
                self.scores[result.winner] += 1
            if max(self.scores) >= MIRROR_WINS or self.round_number >= MIRROR_ROUNDS:
                self.result = MatchResult(self._leader(self.scores), "set")
            else:
                self.round_winner = result.winner
                self.round_number += 1
                self._start_round()
        elif result:
            self.result = result

    @staticmethod
    def _leader(scores):
        best = max(scores)
        return scores.index(best) if scores.count(best) == 1 else None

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
                         tuple(self.combat.hitboxes), tuple(self.combat.effects), self.countdown_ticks, self._hazard_phase(), self.items.poses(),
                         self.mode, tuple(self.scores) if self.mode in ("king", "orb", "mirror") else (),
                         self.round_number, self.zone, self.zone_owner, self.round_winner)
