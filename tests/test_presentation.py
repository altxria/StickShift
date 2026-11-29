import unittest

from controls.state import Button, InputState
from core.match import MatchRules
from core.simulation import Simulation
from rendering.camera import ArenaCamera


class PresentationTests(unittest.TestCase):
    def test_countdown_locks_movement_and_does_not_consume_match_time(self):
        sim = Simulation(rules=MatchRules(duration_seconds=30, countdown_ticks=3))
        spawn_x = sim.fighters[0].x
        moving = (InputState(held=Button.RIGHT), InputState())
        for remaining in (2, 1, 0):
            sim.step(moving)
            self.assertEqual(sim.snapshot().countdown_ticks, remaining)
            self.assertEqual(sim.snapshot().remaining_ticks, 1800)
            self.assertEqual(sim.fighters[0].x, spawn_x)
        sim.step(moving)
        self.assertGreater(sim.fighters[0].x, spawn_x)
        self.assertEqual(sim.snapshot().remaining_ticks, 1799)

    def test_training_kos_restore_spawn_without_losing_stocks(self):
        sim = Simulation(rules=MatchRules(stocks=1, training=True))
        sim.fighters[1].y = sim.stage.blast_bottom + 10
        sim.step((InputState(), InputState()))
        dummy = sim.fighters[1]
        self.assertEqual((dummy.x, dummy.y), sim.stage.spawns[1])
        self.assertEqual(dummy.stocks, 1)
        self.assertIsNone(sim.result)

    def test_camera_zooms_smoothly_stays_inside_arena_and_can_be_disabled(self):
        camera = ArenaCamera()
        first = camera.update([(625, 470), (655, 470)], 1 / 60, True)
        for _ in range(120):
            last = camera.update([(625, 470), (655, 470)], 1 / 60, True)
        self.assertLess(last[2], first[2])
        for _ in range(120):
            spread = camera.update([(-60, 400), (1375, 650)], 1 / 60, True)
        self.assertGreater(spread[2], last[2])
        x, y, w, h = spread
        self.assertTrue(0 <= x <= x + w <= 1280 and 0 <= y <= y + h <= 720)
        self.assertEqual(camera.update([], 0, False), (0, 0, 1280, 720))

    def test_camera_follows_a_low_recovery_and_returns_to_the_arena(self):
        camera = ArenaCamera()
        for _ in range(10):
            _, y, _, h = camera.update([(190, 800), (887, 480)], 1 / 60, True, world_bottom=995)
        self.assertGreater(y, 130)
        self.assertLess(835, y + h - 65)
        for _ in range(160):
            _, y, _, h = camera.update([(389, 480), (887, 480)], 1 / 60, True, world_bottom=995)
        self.assertLessEqual(y + h, 720)
