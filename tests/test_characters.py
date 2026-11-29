import unittest

from characters import FIRE, WATER
from controls.state import Button, InputState
from core.simulation import Simulation
from gameplay.attacks import Action

IDLE = InputState()
ATTACK = InputState(pressed=Button.ATTACK)


def special(direction: Button = Button.NONE) -> InputState:
    return InputState(held=direction | Button.SPECIAL, pressed=Button.SPECIAL)


def tick(sim: Simulation, left=IDLE, right=IDLE, count: int = 1) -> None:
    for _ in range(count):
        sim.step((left, right))


class ElementTests(unittest.TestCase):
    def test_fire_reaches_higher_ground_speed(self):
        sim = Simulation()
        tick(sim, InputState(held=Button.RIGHT), InputState(held=Button.LEFT), count=15)
        fire, water = sim.snapshot().fighters
        self.assertEqual((fire.character_id, water.character_id), ("fire", "water"))
        self.assertGreater(fire.velocity[0], -water.velocity[0])

    def test_water_can_jab_from_outside_fire_jab_range(self):
        sim = Simulation()
        sim.fighters[0].x, sim.fighters[1].x = 600.0, 676.0
        tick(sim, ATTACK, ATTACK)
        tick(sim, count=10)
        fire, water = sim.snapshot().fighters
        self.assertEqual((fire.damage, water.damage), (6, 0))

    def test_water_orb_reaches_past_fireball_range(self):
        sim = Simulation()
        sim.fighters[0].x, sim.fighters[1].x = 300.0, 945.0
        tick(sim, special(), special())
        tick(sim, count=105)
        fire, water = sim.snapshot().fighters
        self.assertEqual((fire.damage, water.damage), (6, 0))
        self.assertFalse(sim.snapshot().projectiles)

    def test_fire_dash_moves_and_hits_but_water_whip_does_not_lunge(self):
        sim = Simulation()
        sim.fighters[0].x, sim.fighters[1].x = 740.0, 685.0
        tick(sim, special(Button.LEFT))
        tick(sim, count=5)
        self.assertEqual(sim.snapshot().fighters[0].x, 740.0)
        tick(sim)
        fire, water = sim.snapshot().fighters
        self.assertLess(fire.x, 730.0)
        self.assertEqual(water.damage, 12)
        self.assertLess(water.velocity[0], 0)

        sim = Simulation()
        sim.fighters[0].x, sim.fighters[1].x = 739.0, 850.0
        tick(sim, right=special(Button.LEFT))
        tick(sim, count=11)
        fire, water = sim.snapshot().fighters
        self.assertEqual(water.x, 850.0)
        self.assertEqual(fire.damage, 10)

    def test_fire_eruption_is_ground_only_and_knocks_opponents_away(self):
        for offset in (-28, 28):
            with self.subTest(offset=offset):
                sim = Simulation()
                sim.fighters[0].x, sim.fighters[1].x = 640.0, 640.0 + offset
                tick(sim, special(Button.DOWN))
                tick(sim, count=15)
                self.assertEqual(sim.snapshot().fighters[1].damage, 0)
                tick(sim)
                target = sim.snapshot().fighters[1]
                self.assertEqual(target.damage, 16)
                self.assertGreater(target.velocity[0] * offset, 0)
                tick(sim, count=15)
                self.assertEqual(sim.snapshot().fighters[1].damage, 16)
        sim = Simulation()
        sim.fighters[0].grounded = False
        sim.fighters[0].y -= 40
        tick(sim, special(Button.DOWN))
        self.assertEqual(sim.snapshot().fighters[0].action, Action.READY)

    def test_both_up_specials_recover_from_offstage_only_once_before_landing(self):
        heights = []
        for index in (0, 1):
            with self.subTest(index=index):
                sim = Simulation()
                fighter = sim.fighters[index]
                fighter.x, fighter.y = 1097.0, 542.0
                fighter.grounded = False
                fighter.air_jumps = 0
                inputs = [IDLE, IDLE]
                inputs[index] = special(Button.UP | Button.LEFT)
                sim.step(tuple(inputs))
                for _ in range(30):
                    tick(sim)
                first = sim.snapshot().fighters[index]
                self.assertFalse(first.recovery_available)
                self.assertLess(first.y, 450)
                self.assertLess(first.x, sim.stage.main.right)
                heights.append(first.y)
                self.assertEqual(first.action, Action.READY)
                sim.step(tuple(inputs))
                self.assertEqual(sim.snapshot().fighters[index].action, Action.READY)
                tick(sim, count=60)
                landed = sim.snapshot().fighters[index]
                self.assertTrue(landed.recovery_available)
                self.assertEqual(landed.stocks, 3)
        self.assertLess(heights[1], heights[0])

    def test_water_barrier_absorbs_one_projectile_before_cooldown(self):
        sim = Simulation()
        sim.fighters[0].x, sim.fighters[1].x = 600.0, 770.0
        tick(sim, special(), special(Button.DOWN))
        tick(sim, count=9)
        self.assertGreater(sim.snapshot().fighters[1].barrier_ticks, 0)
        tick(sim, count=26)
        water = sim.snapshot().fighters[1]
        self.assertEqual((water.damage, water.barrier_ticks, water.shield), (0, 0, 100))
        self.assertGreater(water.barrier_cooldown, 0)
        tick(sim, special(), special(Button.DOWN))
        self.assertEqual(sim.snapshot().fighters[1].action, Action.READY)
        tick(sim, count=35)
        self.assertEqual(sim.snapshot().fighters[1].damage, 8)

    def test_water_barrier_reduces_melee_and_expires_without_holding_special(self):
        sim = Simulation()
        sim.fighters[0].x, sim.fighters[1].x = 600.0, 636.0
        tick(sim, right=special(Button.DOWN))
        tick(sim, count=28)
        tick(sim, left=ATTACK)
        tick(sim, count=5)
        water = sim.snapshot().fighters[1]
        self.assertEqual(water.damage, 3.5)
        self.assertGreater(water.barrier_ticks, 0)
        tick(sim, count=104)
        self.assertEqual(sim.snapshot().fighters[1].barrier_ticks, 0)
        self.assertGreater(sim.snapshot().fighters[1].barrier_cooldown, 0)
        tick(sim, count=130)
        tick(sim, right=special(Button.DOWN))
        tick(sim, count=9)
        self.assertGreater(sim.snapshot().fighters[1].barrier_ticks, 0)

    def test_custom_lineup_is_retained_on_restart_and_respawn_resets_abilities(self):
        sim = Simulation(lineup=(WATER, FIRE))
        tick(sim, left=special(Button.DOWN))
        tick(sim, count=9)
        self.assertGreater(sim.snapshot().fighters[0].barrier_cooldown, 0)
        sim.fighters[0].y = sim.stage.blast_bottom + 1
        tick(sim)
        tick(sim, count=sim.rules.respawn_ticks)
        first = sim.snapshot().fighters[0]
        self.assertEqual((first.stocks, first.barrier_cooldown), (2, 0))
        self.assertTrue(first.recovery_available)
        sim.restart()
        self.assertEqual([pose.character_id for pose in sim.snapshot().fighters], ["water", "fire"])
