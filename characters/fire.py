"""Fire: quick close-range openings and strong finishers."""

from types import MappingProxyType

from characters.base import Character, MovementStats
from gameplay.attacks import BASE_NORMALS, Attack, Burst, ProjectileSpec, Strike, normal
from gameplay.hitboxes import Box

FIREBALL = Strike(8, 6.9, 1.2, 29, 7, 4)

FIRE = Character(
    "fire", "Fire", (255, 138, 91),
    MovementStats(walk_speed=3.55, run_speed=7.35, ground_acceleration=0.96, air_speed=5.8, weight=0.98),
    MappingProxyType({
        **BASE_NORMALS,
        "jab": normal("neutral_attack", (5, 3, 8), Strike(7, 5.6, 0.8, 28, 7, 4), Box(9, -46, 37, 31)),
        "side": normal("side_attack", (8, 4, 16), Strike(12, 9.4, 1.6, 31, 11, 6), Box(11, -48, 50, 38)),
        "dash": normal("dash_attack", (5, 5, 17), Strike(11, 8.3, 1.4, 39, 10, 5),
                       Box(8, -43, 48, 41), impulse=8.7),
        "forward_air": normal("forward_air", (6, 4, 13), Strike(11, 8.7, 1.45, 36, 10, 5),
                              Box(8, -48, 43, 45), landing=8),
        "neutral_special": Attack("neutral_special", 12, 1, 17, FIREBALL, (), landing_lag=6,
                                  projectile=ProjectileSpec(FIREBALL, speed=10.6, lifetime=42)),
        "side_special": Attack("side_special", 6, 8, 19, Strike(12, 8.9, 1.45, 34, 11, 5),
                               (Box(-9, -53, 63, 46),), landing_lag=9,
                               burst=Burst(x=13, recovery_drag=0.77), effect="flame_dash"),
        "up_special": Attack("up_special", 4, 8, 14, Strike(9, 7.1, 1.1, 77, 10, 4),
                             (Box(-22, -71, 44, 54),), burst=Burst(x=4.1, y=-14.0, steerable=True),
                             recovery_move=True, effect="flame_rise"),
        "down_special": Attack("down_special", 16, 5, 28, Strike(16, 9.8, 1.5, 67, 13, 6),
                               (Box(-47, -43, 94, 43), Box(6, -86, 44, 58)),
                               ground_only=True, effect="eruption", radial=True),
    }),
)
