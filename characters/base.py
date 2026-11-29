"""Data for a fighter that uses the shared movement and combat systems."""

from dataclasses import dataclass
from typing import Mapping

from gameplay.attacks import Attack


@dataclass(frozen=True)
class MovementStats:
    """Velocity in world pixels per tick, acceleration in pixels per tick squared."""

    walk_speed: float = 3.4
    run_speed: float = 6.8
    ground_acceleration: float = 0.82
    ground_friction: float = 0.98
    air_speed: float = 5.6
    air_acceleration: float = 0.48
    air_drag: float = 0.035
    gravity: float = 0.55
    jump_speed: float = 14.4
    double_jump_speed: float = 13.3
    short_hop_speed: float = 8.8
    fall_speed: float = 16.0
    fast_fall_speed: float = 22.0
    fast_fall_start: float = 9.0
    drop_speed: float = 3.5
    max_jumps: int = 2
    buffer_ticks: int = 5
    coyote_ticks: int = 4
    half_width: float = 11.0
    body_height: float = 54.0
    weight: float = 1.0


@dataclass(frozen=True)
class Character:
    id: str
    name: str
    color: tuple[int, int, int]
    stats: MovementStats
    attacks: Mapping[str, Attack]
