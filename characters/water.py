"""Water: ranged pressure, reach, and safer recovery."""

from types import MappingProxyType

from characters.base import Character, MovementStats
from gameplay.attacks import BASE_NORMALS, Attack, Barrier, Burst, ProjectileSpec, Strike, normal
from gameplay.hitboxes import Box

WATER_ORB = Strike(6, 5.2, 1.05, 34, 7, 4)

WATER = Character(
    "water", "Water", (91, 221, 248),
    MovementStats(walk_speed=3.25, run_speed=6.45, ground_acceleration=0.8, air_speed=5.65,
                  air_acceleration=0.53, gravity=0.53, jump_speed=14.7, double_jump_speed=14.0, weight=1.05),
    MappingProxyType({
        **BASE_NORMALS,
        "jab": normal("neutral_attack", (7, 4, 13), Strike(6, 5.2, 0.8, 35, 7, 4), Box(9, -46, 62, 31)),
        "side": normal("side_attack", (9, 5, 17), Strike(10, 7.5, 1.35, 37, 10, 5), Box(11, -48, 75, 38)),
        "up": normal("up_attack", (7, 5, 14), Strike(8, 7.1, 1.25, 80, 9, 5), Box(-27, -101, 59, 66)),
        "dash": normal("dash_attack", (8, 5, 19), Strike(9, 7.5, 1.35, 40, 10, 5),
                       Box(8, -43, 63, 41), impulse=7.8),
        "forward_air": normal("forward_air", (8, 5, 14), Strike(9, 7.8, 1.3, 41, 10, 5),
                              Box(8, -46, 67, 43), landing=9),
        "neutral_special": Attack("neutral_special", 14, 1, 16, WATER_ORB, (), landing_lag=6,
                                  projectile=ProjectileSpec(WATER_ORB, speed=8.6, lifetime=96, width=28, height=21)),
        "side_special": Attack("side_special", 11, 5, 19, Strike(10, 7.7, 1.5, 42, 10, 5),
                               (Box(17, -49, 95, 23), Box(25, -33, 70, 17)), landing_lag=8, effect="water_whip"),
         "up_special": Attack("up_special", 3, 10, 12, Strike(10, 7.7, 1.22, 83, 11, 4),
                              (Box(-30, -77, 60, 101),), burst=Burst(x=6.3, y=-19, steerable=True, steer=.66),
                              recovery_move=True, effect="geyser", behavior="wake"),
         "down_special": Attack("down_special", 5, 1, 11, Strike(0, 0, 0, 0, 0, 0), (),
                                barrier=Barrier(duration=108, cooldown=225), effect="barrier", behavior="water_stall"),
    }),
)
