import unittest

from controls.state import Button, InputState
from core.simulation import Simulation
from gameplay.attacks import Action
from multiplayer.protocol import client_message, encode, input_fields, unpack_input, pack_snapshot, unpack_snapshot

IDLE = InputState()
GRAB = InputState(held=Button.FIGHTER_GRAB, pressed=Button.FIGHTER_GRAB)
SHIELD = InputState(held=Button.SHIELD)


class GrappleTests(unittest.TestCase):
    def setUp(self):
        self.sim = Simulation()
        self.a, self.b = self.sim.fighters
        self.a.x, self.b.x = 600, 635

    def catch(self):
        self.sim.step((GRAB, SHIELD))
        for _ in range(8):
            self.sim.step((IDLE, SHIELD))
        self.assertEqual(self.a.combat.action, Action.HOLD)
        self.assertEqual(self.b.combat.action, Action.GRABBED)

    def test_shield_loses_to_grab_and_back_throw_launches_backward(self):
        self.catch()
        self.sim.step((InputState(Button.LEFT, Button.LEFT), SHIELD))
        for _ in range(9):
            self.sim.step((IDLE, SHIELD))
        self.assertEqual(self.b.damage, 12)
        self.assertLess(self.b.horizontal_speed, 0)
        self.assertEqual(self.a.combat.action, Action.THROW)

    def test_up_throw_goes_steeper_than_forward_throw(self):
        velocities = []
        for button in (Button.UP, Button.RIGHT):
            self.setUp()
            self.catch()
            self.sim.step((InputState(button, button), IDLE))
            for _ in range(5):
                self.sim.step((IDLE, IDLE))
            velocities.append(abs(self.b.vertical_speed / self.b.horizontal_speed))
        self.assertGreater(velocities[0], velocities[1])

    def test_defender_can_escape_a_delayed_throw_and_dodge_beats_grab(self):
        self.catch()
        for _ in range(9):
            self.sim.step((IDLE, IDLE))
        self.sim.step((IDLE, InputState(pressed=Button.JUMP)))
        self.assertEqual(self.b.combat.action, Action.READY)
        self.assertGreater(self.b.combat.grab_immunity, 0)
        self.assertEqual(self.b.damage, 0)
        self.setUp()
        dodge = InputState(Button.SHIELD | Button.DOWN, Button.SHIELD)
        self.sim.step((GRAB, dodge))
        for _ in range(8):
            self.sim.step((IDLE, IDLE))
        self.assertNotEqual(self.b.combat.action, Action.GRABBED)

    def test_grab_input_and_held_states_roundtrip_over_the_wire(self):
        wire = encode("input", match=1, seq=5, **input_fields(GRAB))
        self.assertEqual(unpack_input(client_message(wire)), GRAB)
        self.catch()
        snap = self.sim.snapshot()
        self.assertEqual(unpack_snapshot(pack_snapshot(snap)), snap)
