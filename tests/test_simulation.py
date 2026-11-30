import unittest

from controls.state import Button, InputState
from core.clock import BrowserFrameCap, FixedStepClock, FramePacer
from core.match import MatchResult, MatchRules
from core.simulation import Simulation
from gameplay.fighter import Motion, MovementStats
from gameplay.physics import move_body

IDLE = InputState()
JUMP = InputState(held=Button.JUMP, pressed=Button.JUMP)
HOLD_JUMP = InputState(held=Button.JUMP)
DOWN = InputState(held=Button.DOWN)


class ClockTests(unittest.TestCase):
    def test_browser_presents_at_most_sixty_frames_on_faster_displays(self):
        for refresh, expected in ((30, 30), (60, 60), (120, 60), (144, 60), (240, 60)):
            with self.subTest(refresh=refresh):
                cap = BrowserFrameCap()
                self.assertEqual(sum(cap.ready(frame / refresh) for frame in range(refresh * 3)), expected * 3)

    def test_browser_frame_cap_does_not_catch_up_after_tab_suspension(self):
        cap = BrowserFrameCap()
        self.assertTrue(cap.ready(0))
        self.assertTrue(cap.ready(20))
        self.assertFalse(cap.ready(20.005))
        self.assertTrue(cap.ready(20 + 1 / 60))

    def test_render_limiter_recovers_sleep_overshoot_instead_of_accumulating_it(self):
        pacer = FramePacer()
        now = 0.0
        for _ in range(120):
            delay = pacer.delay(60, now, now + 0.002)
            now += 0.002 + delay + 0.002
        self.assertAlmostEqual(now, 2.002, places=5)

    def test_different_render_schedules_produce_sixty_ticks_per_second(self):
        for frame_times in ([10_000_000] * 100, [25_000_000] * 40, [5_000_000, 35_000_000] * 25):
            with self.subTest(frame_time=frame_times[0]):
                clock = FixedStepClock()
                self.assertEqual(sum(clock.advance(elapsed) for elapsed in frame_times), 60)
                self.assertEqual(clock.alpha, 0.0)

    def test_fraction_and_bounded_catch_up(self):
        clock = FixedStepClock()
        self.assertEqual(clock.advance(10_000_000), 0)
        self.assertAlmostEqual(clock.alpha, 0.6)
        self.assertEqual(clock.advance(1_000_000_000), 6)
        self.assertAlmostEqual(clock.alpha, 0.6)


class SimulationTests(unittest.TestCase):
    def setUp(self):
        self.sim = Simulation()
        self.first, self.second = self.sim.fighters

    def test_two_fighters_move_independently_and_snapshots_are_stable(self):
        before = self.sim.snapshot()
        self.sim.step((InputState(held=Button.RIGHT), InputState(held=Button.LEFT)))
        self.assertGreater(self.first.x, before.fighters[0].x)
        self.assertLess(self.second.x, before.fighters[1].x)
        self.assertEqual(before.fighters[0].x, self.sim.stage.spawns[0][0])
        self.assertEqual(self.sim.snapshot().tick, 1)

    def test_opposing_inputs_cancel(self):
        spawn = self.first.x
        self.sim.step((InputState(held=Button.LEFT | Button.RIGHT), IDLE))
        self.assertEqual(self.first.x, spawn)

    def test_holding_down_drops_through_a_floating_platform_but_not_the_main_island(self):
        floating = self.sim.stage.floating[0]
        self.first.y = float(floating.y)
        self.sim.step((DOWN, IDLE))
        self.assertGreater(self.first.y, floating.y)
        for _ in range(45):
            self.sim.step((DOWN, IDLE))
        self.assertEqual(self.first.y, self.sim.stage.main.y)
        self.assertTrue(self.first.grounded)
        self.assertEqual(self.first.motion, Motion.CROUCH)

    def test_jump_passes_up_through_floating_platform_then_lands_on_it(self):
        platform = self.sim.stage.floating[0]
        self.sim.step((JUMP, IDLE))
        self.assertLess(self.first.y, self.sim.stage.main.y)
        self.assertFalse(self.first.grounded)
        passed_through = False
        for _ in range(70):
            self.sim.step((HOLD_JUMP, IDLE))
            passed_through |= self.first.y < platform.y and self.first.vertical_speed < 0
            if self.first.grounded:
                break
        self.assertTrue(passed_through)
        self.assertTrue(self.first.grounded)
        self.assertEqual(self.first.y, platform.y)

    def test_release_cuts_first_jump_but_holding_does_not_consume_the_double_jump(self):
        self.sim.step((JUMP, IDLE))
        speed = self.first.vertical_speed
        self.sim.step((HOLD_JUMP, IDLE))
        self.assertAlmostEqual(self.first.vertical_speed, speed + self.first.stats.gravity)
        self.assertEqual(self.first.air_jumps, 1)
        self.sim.step((InputState(released=Button.JUMP), IDLE))
        self.assertGreater(self.first.vertical_speed, -self.first.stats.short_hop_speed)

    def test_second_jump_restores_upward_velocity_and_no_third_jump(self):
        self.sim.step((JUMP, IDLE))
        self.sim.step((IDLE, IDLE))
        self.sim.step((JUMP, IDLE))
        self.assertAlmostEqual(self.first.vertical_speed, -self.first.stats.double_jump_speed + self.first.stats.gravity)
        self.assertEqual(self.first.air_jumps, 0)
        self.sim.step((IDLE, IDLE))
        speed = self.first.vertical_speed
        self.sim.step((JUMP, IDLE))
        self.assertAlmostEqual(self.first.vertical_speed, speed + self.first.stats.gravity)

    def test_air_control_preserves_momentum_and_ground_friction_stops(self):
        self.first.x = 640.0
        right = InputState(held=Button.RIGHT)
        self.sim.step((right, IDLE))
        self.assertEqual(self.first.motion, Motion.WALK)
        for _ in range(9):
            self.sim.step((right, IDLE))
        self.assertEqual(self.first.motion, Motion.RUN)
        self.assertEqual(self.first.horizontal_speed, self.first.stats.run_speed)
        self.sim.step((IDLE, IDLE))
        self.assertLess(self.first.horizontal_speed, self.first.stats.run_speed)
        for _ in range(10):
            self.sim.step((right, IDLE))
        self.sim.step((InputState(held=Button.RIGHT | Button.JUMP, pressed=Button.JUMP), IDLE))
        self.sim.step((right, IDLE))
        self.assertEqual(self.first.horizontal_speed, self.first.stats.run_speed)
        self.sim.step((InputState(held=Button.LEFT), IDLE))
        self.assertAlmostEqual(self.first.horizontal_speed, self.first.stats.run_speed - self.first.stats.air_acceleration)

    def test_fast_fall_commits_until_landing(self):
        self.first.y = 340.0
        self.first.grounded = False
        self.first.vertical_speed = 1.0
        self.sim.step((InputState(held=Button.DOWN, pressed=Button.DOWN), IDLE))
        self.assertEqual(self.first.motion, Motion.FAST_FALL)
        self.assertGreater(self.first.vertical_speed, 1 + self.first.stats.gravity)
        self.sim.step((IDLE, IDLE))
        self.assertTrue(self.first.fast_falling)
        for _ in range(15):
            self.sim.step((IDLE, IDLE))
            if self.first.grounded:
                break
        self.assertEqual(self.first.y, self.sim.stage.floating[0].y)
        self.assertFalse(self.first.fast_falling)

    def test_holding_down_into_offstage_recovery_does_not_fast_fall(self):
        self.first.x = self.sim.stage.main.x - 45
        self.first.y = self.sim.stage.main.y + 20
        self.first.grounded = False
        self.first.vertical_speed = 1
        for _ in range(8):
            self.sim.step((DOWN, IDLE))
        self.assertFalse(self.first.fast_falling)
        self.assertAlmostEqual(self.first.vertical_speed, 1 + 8 * self.first.stats.gravity)
        self.sim.step((InputState(held=Button.DOWN, released=Button.NONE, pressed=Button.JUMP), IDLE))
        self.assertLess(self.first.vertical_speed, 0)
        self.assertFalse(self.first.fast_falling)

    def test_tap_down_during_a_single_tick_also_drops(self):
        self.first.y = float(self.sim.stage.floating[0].y)
        tap = InputState(pressed=Button.DOWN, released=Button.DOWN)
        self.sim.step((tap, IDLE))
        self.sim.step((IDLE, IDLE))
        self.assertGreater(self.first.y, self.sim.stage.floating[0].y)

    def test_jump_can_buffer_just_before_landing(self):
        self.first.x = 640.0
        self.first.y = self.sim.stage.main.y - 2
        self.first.vertical_speed = 3.0
        self.first.grounded = False
        self.first.air_jumps = 0
        self.sim.step((JUMP, IDLE))
        self.assertTrue(self.first.grounded)
        self.sim.step((HOLD_JUMP, IDLE))
        self.assertFalse(self.first.grounded)
        self.assertAlmostEqual(self.first.vertical_speed, -self.first.stats.jump_speed + self.first.stats.gravity)

    def test_ground_jump_is_available_briefly_after_walking_off(self):
        self.first.x = self.sim.stage.main.x - self.first.stats.half_width + 0.25
        self.sim.step((InputState(held=Button.LEFT), IDLE))
        self.assertFalse(self.first.grounded)
        self.sim.step((JUMP, IDLE))
        self.assertEqual(self.first.air_jumps, 1)
        self.assertAlmostEqual(self.first.vertical_speed, -self.first.stats.jump_speed + self.first.stats.gravity)

    def test_vertical_sweep_lands_on_highest_platform_crossed(self):
        self.first.x = 640.0
        self.first.y = 200.0
        self.first.grounded = False
        self.first.stats = MovementStats(fall_speed=500.0)
        self.first.vertical_speed = 450.0
        self.sim.step((IDLE, IDLE))
        self.assertEqual(self.first.y, self.sim.stage.floating[2].y)

    def test_high_speed_sweep_blocks_solid_sides_and_underside(self):
        main = self.sim.stage.main
        from_left = move_body(main.x - 150, main.y + 35, 1200, 0, 11, 54, (main,))
        from_bottom = move_body(640, main.bottom + 140, 0, -300, 11, 54, (main,))
        diagonal = move_body(main.x - 80, main.bottom + 90, 1060, -200, 11, 54, (main,))
        self.assertTrue(from_left.hit_wall)
        self.assertEqual(from_left.x, main.x - 11)
        self.assertTrue(from_bottom.hit_ceiling)
        self.assertEqual(from_bottom.y, main.bottom + 54)
        self.assertTrue(diagonal.hit_ceiling)
        self.assertEqual(diagonal.y, main.bottom + 54)

    def test_walking_off_costs_one_stock_then_respawns(self):
        self.first.x = self.sim.stage.main.x
        self.first.damage = 75.0
        for _ in range(100):
            self.sim.step((InputState(held=Button.LEFT), IDLE))
            if self.first.respawn_ticks:
                break
        self.assertEqual(self.first.respawn_ticks, self.sim.rules.respawn_ticks)
        self.assertEqual(self.first.stocks, 2)
        self.assertEqual(self.second.stocks, 3)
        self.assertEqual(self.first.falls, 1)
        for _ in range(self.sim.rules.respawn_ticks):
            self.sim.step((InputState(held=Button.LEFT), IDLE))
        self.assertEqual(self.first.reset_count, 1)
        self.assertEqual((self.first.x, self.first.y), self.sim.stage.spawns[0])
        self.assertEqual(self.first.damage, 0.0)
        self.assertEqual(self.first.invincibility_ticks, self.sim.rules.invincibility_ticks)
        self.sim.step((IDLE, IDLE))
        self.assertEqual(self.first.invincibility_ticks, self.sim.rules.invincibility_ticks - 1)

    def test_wrong_input_count_fails_without_stepping(self):
        with self.assertRaises(ValueError):
            self.sim.step((IDLE,))
        self.assertEqual(self.sim.tick, 0)


class MatchTests(unittest.TestCase):
    def test_final_stock_ends_match_until_rematch(self):
        sim = Simulation(rules=MatchRules(stocks=1))
        sim.fighters[0].y = sim.stage.blast_bottom + 1
        sim.step((IDLE, IDLE))
        self.assertEqual(sim.result, MatchResult(winner=1, reason="stocks"))
        self.assertEqual(sim.fighters[0].respawn_ticks, 0)
        finished = sim.snapshot()
        sim.step((IDLE, IDLE))
        self.assertEqual(sim.snapshot(), finished)
        sim.restart()
        self.assertEqual(sim.tick, 0)
        self.assertIsNone(sim.result)
        self.assertEqual([fighter.stocks for fighter in sim.fighters], [1, 1])

    def test_simultaneous_last_stock_losses_draw(self):
        sim = Simulation(rules=MatchRules(stocks=1))
        sim.fighters[0].x = sim.stage.blast_left - 1
        sim.fighters[1].x = sim.stage.blast_right + 1
        sim.step((IDLE, IDLE))
        self.assertEqual(sim.result, MatchResult(winner=None, reason="stocks"))

    def test_crossing_top_bound_also_costs_stock(self):
        sim = Simulation()
        sim.fighters[0].y = sim.stage.blast_top - 2
        sim.step((IDLE, IDLE))
        self.assertEqual(sim.fighters[0].stocks, 2)

    def test_timeout_prefers_stocks_then_low_damage_and_draws_exact_ties(self):
        cases = ((2, 3, 0, 99, 1), (3, 3, 4, 6, 0), (3, 3, 7, 7, None))
        for first_stocks, second_stocks, first_damage, second_damage, winner in cases:
            with self.subTest(winner=winner):
                sim = Simulation(rules=MatchRules(duration_seconds=1))
                sim.fighters[0].stocks, sim.fighters[1].stocks = first_stocks, second_stocks
                sim.fighters[0].damage, sim.fighters[1].damage = first_damage, second_damage
                for _ in range(59):
                    sim.step((IDLE, IDLE))
                self.assertIsNone(sim.result)
                sim.step((IDLE, IDLE))
                self.assertEqual(sim.remaining_ticks, 0)
                self.assertEqual(sim.result, MatchResult(winner=winner, reason="time"))
