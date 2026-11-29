"""Ice: slower space control with short, non-stacking frost."""

from types import MappingProxyType

from characters.base import Character, MovementStats
from gameplay.attacks import BASE_NORMALS, Attack, Burst, ProjectileSpec, Strike, normal
from gameplay.hitboxes import Box

SHARD = Strike(7, 6.1, 1.15, 29, 8, 4, frost_ticks=42)
WAVE = Strike(10, 7.8, 1.25, 41, 9, 5, frost_ticks=50)
ICE = Character("ice", "Ice", (153, 208, 255),
    MovementStats(weight=1.07, walk_speed=2.85, run_speed=5.85, ground_acceleration=0.72,
                  ground_friction=0.74, air_speed=5.15, gravity=0.56, jump_speed=14.5, double_jump_speed=13.2),
    MappingProxyType({
        **BASE_NORMALS,
        "jab": normal("neutral_attack", (8, 3, 13), Strike(7, 5.4, 0.93, 33, 7, 4), Box(8, -48, 63, 33)),
        "side": normal("side_attack", (11, 5, 17), Strike(11, 8.0, 1.35, 35, 11, 5), Box(10, -48, 79, 40)),
        "down": normal("down_attack", (8, 5, 14), Strike(8, 6.5, 1.1, 49, 8, 4), Box(5, -24, 70, 25)),
        "neutral_special": Attack("neutral_special", 13, 1, 21, SHARD, (), landing_lag=7,
            projectile=ProjectileSpec(SHARD, speed=10.9, lifetime=64, width=30, height=13)),
        "side_special": Attack("side_special", 12, 1, 24, WAVE, (), ground_only=True, effect="ice_wave",
            projectile=ProjectileSpec(WAVE, speed=8.0, width=38, height=23, lifetime=90, ground_wave=True)),
        "up_special": Attack("up_special", 5, 8, 16, Strike(8, 7.0, 1.12, 81, 9, 4),
            (Box(-24, -63, 48, 83),), burst=Burst(x=3.9, y=-15.0, steerable=True), recovery_move=True, effect="ice_rise"),
        "down_special": Attack("down_special", 16, 7, 25, Strike(13, 8.7, 1.42, 68, 12, 5, frost_ticks=55),
            (Box(-13, -60, 49, 60), Box(35, -46, 63, 46)), ground_only=True, effect="ice_spikes"),
    }))
