from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from controls.gamepad import Gamepads
from controls.state import Button, InputState


class GamepadTests(unittest.TestCase):
    def test_two_pads_join_and_emit_remapped_tick_inputs_and_disconnect_edges(self):
        with TemporaryDirectory() as folder, patch("controls.gamepad.IS_BROWSER", True):
            file = Path(folder) / "gamepad.json"
            file.write_text('{"deadzone":0.4,"buttons":{"attack":"rt"}}', encoding="utf-8")
            pads = Gamepads(file)
        empty = (InputState(),) * 4
        with patch.object(pads, "read", return_value={4: ({"a"}, 0, 0), 6: ({"start"}, 0, 0)}):
            pads.sample(menus=True, local_setup=True)
        with patch.object(pads, "read", return_value={4: ({"rt"}, 0.6, -0.15), 6: ({"a", "left"}, 0, 0)}):
            pads.sample(menus=False)
        first, second, *_ = pads.take_inputs(empty)
        self.assertEqual(first.pressed, Button.RIGHT | Button.ATTACK)
        self.assertEqual(second.pressed, Button.LEFT | Button.JUMP)
        self.assertFalse(pads.take_inputs(empty)[0].pressed)
        with patch.object(pads, "read", return_value={4: ({"rt"}, 0.6, 0)}):
            pads.sample(menus=False)
        self.assertEqual(pads.take_inputs(empty)[1].released, Button.LEFT | Button.JUMP)
