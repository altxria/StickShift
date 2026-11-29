"""Four distinct kits: ricochets, traps, evasive pressure and counters."""

from types import MappingProxyType

from characters.base import Character, MovementStats
from gameplay.attacks import BASE_NORMALS, Attack, Burst, ProjectileSpec, Strike, normal
from gameplay.hitboxes import Box


def fighter(key, name, color, stats, **moves):
    return Character(key, name, color, stats, MappingProxyType(BASE_NORMALS | moves))


def shot(slot, strike, startup=10, **spec):
    return Attack(slot, startup, 1, 20, strike, (), projectile=ProjectileSpec(strike, **spec))


def move(slot, timing, strike, *boxes, **options):
    return Attack(slot, *timing, strike, boxes, **options)


TAP = Strike(5, 4.8, 0.65, 44, 7, 3)
SLAM = Strike(14, 9.4, 1.55, 36, 13, 6)
LIFT = Strike(8, 7.2, 1.10, 78, 9, 4)
PULL = Strike(6, 7.0, .58, 28, 10, 4, pull=True)

METAL = fighter("metal", "Metal", (220, 174, 131), MovementStats(weight=1.22, run_speed=5.7, gravity=.65),
    jab=normal("neutral_attack", (8, 4, 13), SLAM, Box(16, -48, 57, 34)),
    down=normal("down_attack", (11, 5, 19), SLAM, Box(-44, -19, 88, 23)),
    neutral_special=shot("neutral_special", TAP, speed=9, gravity=.46, vertical_speed=-6.0, lifetime=110, bounces=3),
    side_special=move("side_special", (13, 7, 21), SLAM, Box(7, -56, 77, 48), burst=Burst(x=10), armor=11),
    up_special=move("up_special", (5, 8, 17), SLAM, Box(-30, -89, 60, 105), burst=Burst(y=-18.6, x=4.4, steerable=True, steer=.42), recovery_move=True, armor=11, effect="pillar"),
    down_special=shot("down_special", SLAM, startup=8, speed=5, gravity=.54, vertical_speed=-2, lifetime=35, payload="mine"))

NATURE = fighter("nature", "Nature", (154, 236, 125), MovementStats(weight=1.04, run_speed=6.2, air_acceleration=.53),
    side=normal("side_attack", (12, 5, 15), TAP, Box(21, -43, 82, 22)),
    up=normal("up_attack", (10, 6, 17), LIFT, Box(-23, -107, 46, 76)),
    neutral_special=shot("neutral_special", TAP, speed=7.7, gravity=.43, vertical_speed=-5.5, lifetime=36, payload="vines"),
    side_special=move("side_special", (10, 5, 22), PULL, Box(29, -49, 114, 34)),
    up_special=move("up_special", (5, 8, 15), LIFT, Box(-28, -96, 56, 88), burst=Burst(y=-18.2, x=5.8, steerable=True, steer=.6),
                    recovery_move=True, behavior="tether", effect="wind_rise"),
    down_special=move("down_special", (11, 1, 15), Strike(12, 7.2, 1.12, 75, 12, 4, frost_ticks=105), behavior="snare"))

SHADOW = fighter("shadow", "Shadow", (199, 150, 255), MovementStats(weight=.84, run_speed=7.9, air_speed=6.3, gravity=.50),
    jab=normal("neutral_attack", (4, 3, 8), TAP, Box(7, -43, 35, 28)),
    back_air=normal("back_air", (5, 5, 9), SLAM, Box(9, -43, 50, 39), landing=5),
    neutral_special=shot("neutral_special", TAP, speed=8.0, piercing=True, lifetime=87, return_tick=25),
    side_special=move("side_special", (10, 4, 22), SLAM, Box(-47, -53, 61, 50), burst=Burst(blink=(126, -3), x=2.8), behavior="vanish"),
    up_special=move("up_special", (5, 6, 16), LIFT, Box(-32, -75, 64, 84), burst=Burst(blink=(79, -158), x=4.8, y=-12.4, steerable=True, steer=.56), recovery_move=True, effect="blink"),
    down_special=move("down_special", (7, 8, 12), Strike(11, 7.6, .68, 19, 14, 4, pull=True),
                      Box(-68, -57, 136, 63), behavior="fade", radial=True))

LIGHT = fighter("light", "Light", (255, 234, 173), MovementStats(weight=.95, run_speed=6.8, jump_speed=15.2),
    jab=normal("neutral_attack", (5, 3, 11), TAP, Box(10, -48, 56, 29)),
    forward_air=normal("forward_air", (9, 5, 12), LIFT, Box(12, -52, 72, 32), landing=10),
    neutral_special=shot("neutral_special", TAP, startup=15, speed=19, lifetime=24, piercing=True, width=37, height=11),
    side_special=move("side_special", (11, 1, 18), PULL, behavior="lens"),
    up_special=move("up_special", (4, 9, 15), LIFT, Box(-43, -95, 86, 102), burst=Burst(y=-19.1, x=5.6, steerable=True, steer=.55), recovery_move=True, effect="wind_rise"),
    down_special=move("down_special", (3, 8, 17), Strike(9, 6.8, 1.1, 39, 9, 4), Box(-42, -65, 84, 67), radial=True, behavior="reflect"))
