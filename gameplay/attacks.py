"""Shared frame-data types and baseline normal attacks."""

from dataclasses import dataclass, field
from enum import StrEnum

from gameplay.hitboxes import Box


@dataclass(frozen=True)
class Strike:
    damage: float
    base_knockback: float
    scaling: float
    angle: float
    hitstun: int
    hitlag: int
    frost_ticks: int = 0
    freeze_ticks: int = 0
    pull: bool = False


@dataclass(frozen=True)
class ProjectileSpec:
    strike: Strike
    speed: float = 9.7
    gravity: float = 0.0
    lifetime: int = 86
    width: float = 24.0
    height: float = 18.0
    piercing: bool = False
    vertical_speed: float = 0.0
    ground_wave: bool = False
    return_tick: int = 0
    bounces: int = 0
    payload: str = ""


@dataclass(frozen=True)
class Burst:
    """A velocity change on the first active frame; None keeps that axis."""

    x: float | None = None
    y: float | None = None
    steerable: bool = False  # Use held left/right instead of the attack facing.
    recovery_drag: float = 1.0
    blink: tuple[float, float] | None = None
    gravity_scale: float = 1.0
    steer: float = 0.0  # Additional horizontal air control while launching.


@dataclass(frozen=True)
class Barrier:
    duration: int
    cooldown: int
    melee_damage: float = 0.5
    melee_knockback: float = 0.65


@dataclass(frozen=True)
class Attack:
    animation: str
    startup: int
    active: int
    recovery: int
    strike: Strike
    hitboxes: tuple[Box, ...]
    landing_lag: int = 0
    projectile: ProjectileSpec | None = None
    impulse: float = 0.0
    burst: Burst | None = None
    recovery_move: bool = False
    ground_only: bool = False
    barrier: Barrier | None = None
    effect: str = ""
    radial: bool = False
    armor: float = 0.0  # Maximum incoming launch power resisted during active frames.
    behavior: str = ""

    @property
    def total_frames(self) -> int:
        return self.startup + self.active + self.recovery

    def phase(self, frame: int) -> str:
        if frame < self.startup:
            return "startup"
        return "active" if frame < self.startup + self.active else "recovery"


def normal(animation: str, timing: tuple[int, int, int], strike: Strike, *boxes: Box,
           landing: int = 0, impulse: float = 0.0) -> Attack:
    return Attack(animation, *timing, strike, boxes, landing_lag=landing, impulse=impulse)


BASE_NORMALS = {
    "jab": normal("neutral_attack", (5, 3, 10), Strike(7, 5.6, 0.8, 28, 7, 4), Box(9, -46, 43, 31)),
    "side": normal("side_attack", (8, 4, 16), Strike(12, 8.7, 1.55, 31, 11, 6), Box(11, -48, 58, 38)),
    "up": normal("up_attack", (6, 5, 13), Strike(9, 7.5, 1.35, 78, 9, 5), Box(-26, -88, 55, 53)),
    "down": normal("down_attack", (6, 4, 12), Strike(8, 6.6, 0.95, 48, 8, 4), Box(5, -24, 60, 25)),
    "dash": normal("dash_attack", (6, 5, 19), Strike(11, 8.1, 1.4, 39, 10, 5), Box(8, -43, 52, 41), impulse=8.2),
    "neutral_air": normal("neutral_air", (5, 6, 11), Strike(8, 6.5, 1.05, 38, 8, 4),
                          Box(-34, -50, 68, 47), landing=6),
    "forward_air": normal("forward_air", (7, 4, 14), Strike(10, 8.3, 1.35, 39, 10, 5),
                          Box(8, -48, 53, 45), landing=9),
    "back_air": normal("back_air", (6, 3, 15), Strike(11, 8.7, 1.45, 27, 10, 5),
                       Box(7, -48, 53, 42), landing=9),
    "up_air": normal("up_air", (5, 4, 11), Strike(8, 7.0, 1.25, 80, 9, 4),
                     Box(-27, -83, 55, 47), landing=7),
    "down_air": normal("down_air", (9, 5, 16), Strike(12, 8.8, 1.35, -55, 11, 5),
                       Box(-24, -17, 48, 53), landing=12),
}


class Action(StrEnum):
    READY = "ready"
    ATTACK = "attack"
    SHIELD = "shield"
    DODGE = "dodge"
    HITSTUN = "hitstun"
    SHIELD_BREAK = "shield_break"
    LANDING_LAG = "landing_lag"
    LEDGE_HANG = "ledge_hang"
    LEDGE_CLIMB = "ledge_climb"
    GRAB = "grab"
    HOLD = "grab_hold"
    GRABBED = "grabbed"
    THROW = "throw"


@dataclass
class AttackAction:
    definition: Attack
    facing: int
    direction: int = 0
    frame: int = -1
    hit_targets: set[int] = field(default_factory=set)
    hit_items: set[int] = field(default_factory=set)


@dataclass
class CombatState:
    action: Action = Action.READY
    remaining: int = 0
    attack: AttackAction | None = None
    hitlag: int = 0
    guard: float = 100.0
    guard_delay: int = 0
    air_dodge_available: bool = True
    recovery_available: bool = True
    barrier: Barrier | None = None
    barrier_ticks: int = 0
    barrier_cooldown: int = 0
    last_hitter: int | None = None
    last_hit_tick: int = -1
    shield_age: int = 0
    parry_cooldown: int = 0
    frost_ticks: int = 0
    frost_immunity: int = 0
    freeze_ticks: int = 0
    recovery_buffer: int = 0
    grab_immunity: int = 0

    def enter(self, action: Action, remaining: int = 0) -> None:
        self.action, self.remaining, self.attack = action, remaining, None
