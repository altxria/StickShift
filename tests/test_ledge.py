import unittest

from characters import ROSTER
from controls.cpu import CPU
from controls.state import Button, InputState
from core.simulation import Simulation
from core.match import MatchRules
from core.training import TrainingOptions
from gameplay.attacks import Action

IDLE = InputState()


class LedgeTests(unittest.TestCase):
    def setUp(self):
        self.sim = Simulation()
        self.fighter, self.other = self.sim.fighters
        self.stage = self.sim.stage
        self.near_edge(self.fighter)

    def near_edge(self, fighter):
        fighter.x = self.stage.main.x - fighter.stats.half_width - 5
        fighter.y = self.stage.main.y + 18
        fighter.grounded = False
        fighter.horizontal_speed = 0
        fighter.vertical_speed = 2

    def tick(self, held=Button.NONE, pressed=Button.NONE):
        self.sim.step((InputState(held=held, pressed=pressed), IDLE))

    def catch(self):
        self.tick(Button.RIGHT | Button.DOWN)
        self.assertEqual(self.fighter.combat.action, Action.LEDGE_HANG)
        self.assertTrue(self.fighter.invincibility_ticks)

    def test_held_down_does_not_block_a_grab_and_a_fresh_inward_press_climbs(self):
        self.catch()
        self.tick(Button.RIGHT)
        self.assertEqual(self.fighter.combat.action, Action.LEDGE_HANG)
        self.tick(Button.RIGHT, Button.RIGHT)
        self.assertEqual(self.fighter.combat.action, Action.LEDGE_CLIMB)
        for _ in range(19):
            self.tick()
        self.assertEqual(self.fighter.combat.action, Action.READY)
        self.assertTrue(self.fighter.grounded)
        self.assertGreater(self.fighter.x, self.stage.main.x)

    def test_ledge_jump_moves_up_without_spending_midair_jump(self):
        self.catch()
        jumps = self.fighter.air_jumps
        y = self.fighter.y
        self.tick(Button.JUMP, Button.JUMP)
        self.tick(Button.RIGHT)
        self.assertEqual(self.fighter.combat.action, Action.READY)
        self.assertLess(self.fighter.y, y)
        self.assertEqual(self.fighter.air_jumps, jumps)

    def test_drop_cannot_immediately_regrab_and_an_occupied_ledge_does_not_stack(self):
        self.catch()
        self.near_edge(self.other)
        self.sim.step((IDLE, InputState(held=Button.RIGHT)))
        self.assertNotEqual(self.other.combat.action, Action.LEDGE_HANG)
        self.tick(Button.DOWN, Button.DOWN)
        self.near_edge(self.fighter)
        self.tick(Button.RIGHT)
        self.assertNotEqual(self.fighter.combat.action, Action.LEDGE_HANG)

    def test_recovery_drill_alternates_sides_without_spending_stocks(self):
        training = Simulation(rules=MatchRules(training=True))
        options = TrainingOptions()
        options.start_recovery(training)
        self.assertLess(training.fighters[0].x, training.stage.main.x)
        self.assertFalse(training.fighters[0].grounded)
        options.start_recovery(training)
        self.assertGreater(training.fighters[0].x, training.stage.main.right)
        self.assertEqual(training.tick, 0)
        self.assertEqual(training.fighters[0].stocks, training.rules.stocks)

    def test_all_fighters_can_recover_from_the_deep_drill_after_15_idle_frames(self):
        for character in ROSTER.values():
            with self.subTest(character=character.id):
                training = Simulation(rules=MatchRules(training=True), lineup=(character, ROSTER["water"]))
                options = TrainingOptions()
                options.start_drill(training, 0)
                fighter = training.fighters[0]
                for _ in range(15):
                    training.step((IDLE, IDLE))
                self.assertGreater(fighter.y, 820)
                cpu = CPU(0, dummy="Recover")
                for _ in range(170):
                    training.step((cpu.controls(training), IDLE))
                    options.update_drill(training)
                    if options.drill_feedback:
                        break
                self.assertTrue(options.drill_feedback.startswith("Back onstage"), options.drill_feedback)
