"""Earth: heavyweight control, short mobility, and active armor."""

from types import MappingProxyType

from characters.base import Character, MovementStats
from gameplay.attacks import BASE_NORMALS, Attack, Burst, ProjectileSpec, Strike, normal
from gameplay.hitboxes import Box

ROCK = Strike(11, 8.4, 1.35, 43, 10, 5)
EARTH = Character("earth", "Earth", (201, 167, 103),
    MovementStats(weight=1.32, walk_speed=2.6, run_speed=5.25, ground_acceleration=0.67, air_speed=4.1,
                  air_acceleration=0.34, gravity=0.63, jump_speed=15.0, double_jump_speed=12.5),
    MappingProxyType({
        **BASE_NORMALS,
        "jab": normal("neutral_attack", (8, 4, 13), Strike(10, 7.0, 1.0, 35, 9, 5), Box(7, -50, 52, 38)),
        "side": normal("side_attack", (12, 5, 22), Strike(16, 10.1, 1.55, 36, 13, 6), Box(8, -52, 69, 42)),
        "down": normal("down_attack", (8, 4, 14), Strike(10, 6.7, 1.2, 58, 9, 4), Box(3, -22, 70, 24)),
        "neutral_special": Attack("neutral_special", 15, 1, 20, ROCK, (), landing_lag=7,
            projectile=ProjectileSpec(ROCK, speed=7.8, gravity=0.24, lifetime=70, width=34, height=32, vertical_speed=-4.3)),
        "side_special": Attack("side_special", 11, 8, 24, Strike(15, 10.0, 1.4, 36, 12, 6),
            (Box(-10, -53, 65, 48),), landing_lag=10, burst=Burst(x=11.2, recovery_drag=0.74),
            effect="stone_charge", armor=7.5),
         "up_special": Attack("up_special", 5, 8, 16, Strike(15, 10.9, 1.38, 81, 13, 6),
             (Box(-41, -82, 82, 121),), burst=Burst(x=4.6, y=-18.4, steerable=True, steer=.42),
             recovery_move=True, effect="pillar", armor=14),
        "down_special": Attack("down_special", 13, 7, 23, Strike(14, 8.9, 1.4, 64, 11, 5),
             (Box(-108, -26, 216, 28),), ground_only=True, radial=True, armor=12.5, effect="quake", behavior="faultline"),
    }))
