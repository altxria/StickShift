import unittest

from controls.state import Button, InputState
from core.match import MatchResult, MatchRules
from core.simulation import Simulation
from gameplay.attacks import Action
from gameplay.hitboxes import Box, sweep_time

IDLE = InputState()
ATTACK = InputState(pressed=Button.ATTACK)
SPECIAL = InputState(pressed=Button.SPECIAL)
SHIELD = InputState(held=Button.SHIELD, pressed=Button.SHIELD)
HOLD_SHIELD = InputState(held=Button.SHIELD)


class CombatTests(unittest.TestCase):
    def setUp(self):
        self.sim = Simulation()
        self.left, self.right = self.sim.fighters
        self.left.x, self.right.x = 600.0, 636.0

    def step(self, left=IDLE, right=IDLE, count=1):
        for _ in range(count):
            self.sim.step((left, right))

    def test_jab_has_startup_then_hits_once_per_activation(self):
        self.step(ATTACK)
        self.step(count=4)
        self.assertEqual(self.sim.snapshot().fighters[1].damage, 0)
        self.assertFalse(self.sim.snapshot().hitboxes)
        self.step()
        self.assertEqual(self.sim.snapshot().fighters[1].damage, 7)
        self.assertTrue(self.sim.snapshot().hitboxes)
        self.step(count=23)
        self.assertEqual(self.sim.snapshot().fighters[1].damage, 7)

    def test_simultaneous_jabs_trade_even_if_one_fighter_is_processed_first(self):
        self.step(right=ATTACK)
        self.step()
        self.step(left=ATTACK)
        self.step(count=5)
        left, right = self.sim.snapshot().fighters
        self.assertEqual((left.damage, right.damage), (6, 7))
        self.assertLess(left.velocity[0], 0)
        self.assertGreater(right.velocity[0], 0)
        self.assertEqual(left.action, Action.HITSTUN)
        self.assertEqual(right.action, Action.HITSTUN)

    def test_attack_does_not_hit_behind_the_user(self):
        self.left.facing = -1
        self.step(ATTACK)
        self.step(count=7)
        self.assertEqual(self.right.damage, 0)

    def test_hitlag_freezes_motion_and_hitstun_keeps_new_actions_from_starting(self):
        self.step(ATTACK)
        self.step(count=5)
        before = self.sim.snapshot().fighters[1]
        for _ in range(4):
            self.step(right=ATTACK)
            pose = self.sim.snapshot().fighters[1]
            self.assertEqual((pose.x, pose.y), (before.x, before.y))
        self.step(right=ATTACK)
        pose = self.sim.snapshot().fighters[1]
        self.assertGreater(pose.x, before.x)
        self.assertEqual(pose.action, Action.HITSTUN)

    def test_launch_grows_with_damage_and_can_take_a_final_stock(self):
        sim = Simulation(rules=MatchRules(stocks=1))
        sim.fighters[0].x, sim.fighters[1].x = 970.0, 1010.0
        sim.fighters[1].damage = 160.0
        sim.step((InputState(held=Button.RIGHT, pressed=Button.ATTACK), IDLE))
        for _ in range(8):
            sim.step((IDLE, IDLE))
        hit = sim.snapshot().fighters[1]
        self.assertEqual(hit.damage, 172)
        self.assertGreater(hit.velocity[0], 22)
        for _ in range(80):
            sim.step((IDLE, IDLE))
            if sim.result:
                break
        self.assertEqual(sim.result, MatchResult(0, "stocks"))
        self.assertEqual(sim.snapshot().fighters[0].knockouts, 1)

    def test_respawn_protection_ignores_melee(self):
        self.right.invincibility_ticks = 90
        self.step(ATTACK)
        self.step(count=10)
        self.assertEqual(self.right.damage, 0)

    def test_shield_absorbs_damage_and_recovers_after_release(self):
        self.step(ATTACK, SHIELD)
        self.step(right=HOLD_SHIELD, count=7)
        blocked = self.sim.snapshot().fighters[1]
        self.assertEqual(blocked.damage, 0)
        self.assertLess(blocked.shield, 85)
        self.step(count=80)
        healed = self.sim.snapshot().fighters[1]
        self.assertEqual(healed.shield, 100)
        self.assertEqual(healed.action, Action.READY)

    def test_shield_break_is_vulnerable_then_returns_to_play(self):
        self.right.combat.guard = 5.0
        self.step(ATTACK, SHIELD)
        self.step(right=HOLD_SHIELD, count=5)
        broken = self.sim.snapshot().fighters[1]
        self.assertEqual(broken.action, Action.SHIELD_BREAK)
        self.assertEqual(broken.shield, 0)
        self.assertEqual(broken.damage, 0)
        self.step(right=HOLD_SHIELD, count=75)
        recovered = self.sim.snapshot().fighters[1]
        self.assertEqual(recovered.action, Action.SHIELD)
        self.assertGreater(recovered.shield, 0)

    def test_ground_spot_dodge_avoids_a_well_timed_attack(self):
        self.step(ATTACK)
        self.step(count=2)
        self.step(right=InputState(held=Button.SHIELD | Button.DOWN, pressed=Button.SHIELD))
        self.step(count=2)
        dodged = self.sim.snapshot().fighters[1]
        self.assertTrue(dodged.dodge_invincible)
        self.assertEqual(dodged.damage, 0)
        self.step(count=17)
        self.assertEqual(self.sim.snapshot().fighters[1].action, Action.READY)

    def test_aerial_attack_on_landing_enters_landing_lag(self):
        self.left.y -= 2
        self.left.grounded = False
        self.left.vertical_speed = 4
        self.step(ATTACK)
        self.assertEqual(self.sim.snapshot().fighters[0].action, Action.LANDING_LAG)

    def test_air_dodge_is_available_once_per_airtime(self):
        self.left.y = 190
        self.left.grounded = False
        self.step(SHIELD)
        self.assertEqual(self.sim.snapshot().fighters[0].action, Action.DODGE)
        self.step(count=18)
        self.step(SHIELD)
        self.assertEqual(self.sim.snapshot().fighters[0].action, Action.READY)
        self.step(count=80)
        self.step(InputState(held=Button.JUMP, pressed=Button.JUMP))
        self.step(SHIELD)
        self.assertEqual(self.sim.snapshot().fighters[0].action, Action.DODGE)

    def test_special_spawns_after_windup_then_hits_at_range_once(self):
        self.right.x = 840.0
        self.step(SPECIAL)
        self.step(count=11)
        self.assertFalse(self.sim.snapshot().projectiles)
        self.step()
        self.assertEqual(len(self.sim.snapshot().projectiles), 1)
        self.step(count=30)
        final = self.sim.snapshot()
        self.assertEqual(final.fighters[1].damage, 8)
        self.assertEqual(final.fighters[0].damage, 0)
        self.assertFalse(final.projectiles)

    def test_projectile_is_stopped_by_the_solid_island(self):
        self.left.x, self.left.y = 175.0, 576.0
        self.left.grounded = False
        self.left.stats = type(self.left.stats)(gravity=0)
        self.right.x = 900.0
        self.step(SPECIAL)
        self.step(count=16)
        self.assertFalse(self.sim.snapshot().projectiles)
        self.assertEqual(self.right.damage, 0)

    def test_projectile_sweep_does_not_tunnel_through_thin_geometry(self):
        self.assertAlmostEqual(sweep_time(Box(0, 5, 10, 10), 100, 0, Box(60, 0, 3, 25)), 0.5)
