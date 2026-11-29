"""Lightning: light-footed pressure and a short directional blink."""

from types import MappingProxyType

from characters.base import Character, MovementStats
from gameplay.attacks import BASE_NORMALS, Attack, Burst, ProjectileSpec, Strike, normal
from gameplay.hitboxes import Box

SPARK = Strike(6, 5.4, 0.94, 32, 7, 3)
LIGHTNING = Character("lightning", "Lightning", (255, 218, 83),
    MovementStats(weight=0.83, walk_speed=4.15, run_speed=8.35, ground_acceleration=1.17,
                  air_speed=6.5, air_acceleration=0.56, gravity=0.60, jump_speed=15.0, double_jump_speed=13.5),
    MappingProxyType({
        **BASE_NORMALS,
        "jab": normal("neutral_attack", (4, 3, 7), Strike(5, 4.7, 0.78, 35, 8, 3), Box(8, -47, 43, 33)),
        "side": normal("side_attack", (6, 4, 14), Strike(9, 7.3, 1.2, 36, 9, 4), Box(8, -49, 56, 37)),
        "dash": normal("dash_attack", (4, 4, 14), Strike(8, 7.1, 1.3, 40, 9, 4), Box(6, -46, 51, 39), impulse=10.5),
        "neutral_special": Attack("neutral_special", 9, 1, 19, SPARK, (), landing_lag=6,
            projectile=ProjectileSpec(SPARK, speed=15.0, lifetime=35, width=29, height=12)),
        "side_special": Attack("side_special", 5, 6, 21, Strike(9, 7.8, 1.45, 35, 10, 4),
            (Box(-12, -52, 65, 44),), landing_lag=10, burst=Burst(x=17.0, recovery_drag=0.68), effect="bolt_dash"),
        "up_special": Attack("up_special", 5, 4, 21, Strike(8, 7.2, 1.3, 76, 9, 4),
            (Box(-27, -64, 54, 58),), recovery_move=True,
            burst=Burst(x=2.1, y=-5.5, steerable=True, blink=(82, -117)), effect="blink"),
        "down_special": Attack("down_special", 11, 6, 20, Strike(12, 8.6, 1.45, 67, 11, 5),
            (Box(-54, -65, 108, 65),), landing_lag=7, radial=True, effect="discharge"),
    }))
