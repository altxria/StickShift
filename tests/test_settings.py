import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from core.settings import Settings


class SettingsTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "data" / "settings.json"

    def test_missing_and_malformed_config_use_defaults(self):
        self.assertEqual(Settings.load(self.path), Settings())
        self.path.parent.mkdir()
        self.path.write_text("not JSON", encoding="utf-8")
        with self.assertLogs("core.settings", "WARNING"):
            self.assertEqual(Settings.load(self.path), Settings())

    def test_settings_round_trip(self):
        settings = Settings((1600, 900), fullscreen=True, render_fps=0, show_fps=True, screen_shake=False, solo_keyboard="classic")
        settings.save(self.path)
        self.assertEqual(Settings.load(self.path), settings)

    def test_legacy_arrow_layout_uses_the_new_solo_defaults(self):
        self.path.parent.mkdir()
        self.path.write_text('{"solo_keyboard": "split", "show_hitboxes": true}', encoding="utf-8")
        self.assertEqual(Settings.load(self.path), Settings(solo_keyboard="punctuation", show_hitboxes=True))

    def test_invalid_fields_do_not_discard_valid_ones(self):
        self.path.parent.mkdir()
        self.path.write_text('{"resolution": [99, 200], "render_fps": true, "show_fps": true}', encoding="utf-8")
        self.assertEqual(Settings.load(self.path), Settings(show_fps=True))

    def test_browser_debug_flags_are_session_only(self):
        with (patch("core.settings.IS_BROWSER", True),
              patch("core.settings.stored", return_value='{"show_hitboxes": true, "show_fps": true, "screen_shake": false}'),
              patch("core.settings.store") as store):
            self.assertEqual(Settings.load(self.path), Settings(screen_shake=False))
            Settings(show_hitboxes=True, show_fps=True, screen_shake=False).save(self.path)
        key, saved = store.call_args.args
        self.assertEqual(key, "settings")
        values = json.loads(saved)
        self.assertTrue({"show_fps", "show_hitboxes"}.isdisjoint(values))
        self.assertIs(values["screen_shake"], False)
