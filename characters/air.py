"""Air: light, quick in the air, and hard to edgeguard."""

from types import MappingProxyType

from characters.base import Character, MovementStats
from gameplay.attacks import BASE_NORMALS, Attack, Burst, ProjectileSpec, Strike, normal
from gameplay.hitboxes import Box

WIND = Strike(5, 6.6, 1.05, 24, 6, 3)
AIR = Character("air", "Air", (183, 250, 230),
    MovementStats(weight=0.79, run_speed=6.8, air_speed=7.55, air_acceleration=0.73, gravity=0.45,
                  fall_speed=14, fast_fall_speed=20, jump_speed=15.0, double_jump_speed=14.5),
    MappingProxyType({
        **BASE_NORMALS,
        "jab": normal("neutral_attack", (5, 3, 9), Strike(5, 4.9, 0.75, 32, 6, 3), Box(8, -47, 49, 31)),
        "side": normal("side_attack", (8, 4, 14), Strike(8, 7.0, 1.25, 35, 8, 4), Box(9, -49, 59, 38)),
        "forward_air": normal("forward_air", (5, 5, 10), Strike(7, 7.0, 1.25, 39, 8, 4), Box(6, -49, 60, 44), landing=6),
        "neutral_special": Attack("neutral_special", 9, 1, 17, WIND, (), landing_lag=5,
            projectile=ProjectileSpec(WIND, speed=8.5, lifetime=62, width=37, height=26)),
         "side_special": Attack("side_special", 7, 7, 17, Strike(6, 9.1, 1.38, 18, 8, 4),
             (Box(12, -58, 68, 48),), landing_lag=8, effect="gust", behavior="gust"),
        "up_special": Attack("up_special", 4, 8, 13, Strike(5, 6.0, 1.08, 81, 8, 3),
            (Box(-30, -75, 60, 89),), burst=Burst(x=5.7, y=-16.8, steerable=True), recovery_move=True, effect="wind_rise"),
        "down_special": Attack("down_special", 7, 13, 19, Strike(7, 7.2, 1.37, -39, 8, 4),
            (Box(-38, -11, 76, 59),), landing_lag=6, burst=Burst(x=2.8, y=-1.8, steerable=True, gravity_scale=0.16),
            effect="wind_drop"),
    }))
