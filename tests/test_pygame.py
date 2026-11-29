import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import pygame

from controls.keyboard import Keyboard, load_bindings
from controls.state import Button
from core.config import ASSET_DIR
from core.game import Game
from core.settings import Settings
from core.simulation import FighterPose
from rendering.audio import Audio
from rendering.placeholder_sprites import CELL_SIZE, load_placeholders
from rendering.renderer import fit_view, pose_position
from rendering.spritesheet import SpriteLoader
from rendering.stage_art import paint_stage
from stages.catalog import STAGES


def key_event(event_type, key):
    return pygame.event.Event(event_type, key=key)


class PygameTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.settings_path = Path(directory.name) / "settings.json"
        self.controls_path = Path(directory.name) / "controls.json"
        self.enterContext(patch.dict(os.environ, {"SDL_VIDEODRIVER": "dummy"}))
        pygame.display.init()
        self.addCleanup(pygame.quit)
        self.keyboard = Keyboard(load_bindings(self.controls_path))

    def test_taps_between_ticks_emit_both_edges_once(self):
        self.keyboard.handle_event(key_event(pygame.KEYDOWN, pygame.K_w))
        self.keyboard.handle_event(key_event(pygame.KEYUP, pygame.K_w))
        first, second = self.keyboard.take_inputs()
        self.assertTrue(first.just_pressed(Button.JUMP))
        self.assertTrue(first.just_released(Button.JUMP))
        self.assertFalse(first.is_held(Button.JUMP))
        self.assertFalse(second.just_pressed(Button.JUMP))
        first, _ = self.keyboard.take_inputs()
        self.assertFalse(first.just_pressed(Button.JUMP))
        self.assertFalse(first.just_released(Button.JUMP))

    def test_holds_survive_subsequent_ticks_without_repeating_press(self):
        self.keyboard.handle_event(key_event(pygame.KEYDOWN, pygame.K_RIGHT))
        self.keyboard.take_inputs()
        self.keyboard.handle_event(key_event(pygame.KEYDOWN, pygame.K_RIGHT))
        first, second = self.keyboard.take_inputs()
        self.assertEqual(first.horizontal, 0)
        self.assertEqual(second.horizontal, 1)
        self.assertFalse(second.just_pressed(Button.RIGHT))

    def test_focus_loss_releases_held_keys(self):
        self.keyboard.handle_event(key_event(pygame.KEYDOWN, pygame.K_a))
        self.keyboard.handle_event(pygame.event.Event(pygame.WINDOWFOCUSLOST))
        first, _ = self.keyboard.take_inputs()
        self.assertFalse(first.is_held(Button.LEFT))
        self.assertFalse(first.just_pressed(Button.LEFT))
        self.assertTrue(first.just_released(Button.LEFT))

    def test_key_overrides_preserve_defaults_for_invalid_and_reserved_keys(self):
        self.controls_path.write_text(
            '{"player1": {"jump": "space", "left": "not a key", "right": "escape"}}', encoding="utf-8"
        )
        first, second = load_bindings(self.controls_path)
        self.assertEqual(first[Button.JUMP], pygame.K_SPACE)
        self.assertEqual(first[Button.LEFT], pygame.K_a)
        self.assertEqual(first[Button.RIGHT], pygame.K_d)
        self.assertEqual(second[Button.JUMP], pygame.K_UP)

    def test_canvas_letterboxes_and_interpolation_does_not_smear_resets(self):
        self.assertEqual(fit_view((1024, 768)), pygame.Rect(0, 96, 1024, 576))
        self.assertEqual(fit_view((1600, 720)), pygame.Rect(160, 0, 1280, 720))
        previous = FighterPose(20.0, 40.0, 1, 0)
        self.assertEqual(pose_position(previous, FighterPose(40.0, 60.0, 1, 0), 0.5), (30, 50))
        self.assertEqual(pose_position(previous, FighterPose(40.0, 60.0, 1, 1), 0.5), (40, 60))

    def test_each_stage_draws_different_art(self):
        pygame.display.set_mode((640, 360))
        signatures = set()
        for stage in STAGES.values():
            art = paint_stage(stage)
            self.assertEqual(art.get_size(), (1280, 720))
            signatures.add(tuple(art.get_at((x, y))[:3] for x, y in ((100, 190), (645, 270), (1160, 615))))
        self.assertEqual(len(signatures), len(STAGES))

    def test_audio_missing_assets_never_opens_the_mixer(self):
        with patch("pygame.mixer.init") as init:
            Audio(self.settings_path.parent / "missing-assets").start(Settings())
        init.assert_not_called()

    def test_asset_free_game_loop_delivers_two_inputs_and_saves_fps_setting(self):
        Settings(resolution=(900, 600), render_fps=0).save(self.settings_path)
        game = Game(self.settings_path, self.controls_path, self.settings_path.with_name("match.json"))
        before = game.simulation.snapshot()
        open_display = game._open_display

        def open_display_with_input():
            open_display()
            pygame.event.post(key_event(pygame.KEYDOWN, pygame.K_d))
            pygame.event.post(key_event(pygame.KEYDOWN, pygame.K_UP))
            pygame.event.post(key_event(pygame.KEYDOWN, pygame.K_F3))

        with (patch.object(game, "_open_display", open_display_with_input),
              patch("core.game.perf_counter_ns", side_effect=(0, 20_000_000, 40_000_000)),
              patch("rendering.renderer.ASSET_DIR", self.settings_path.parent / "missing-assets"),
              patch("rendering.renderer.DATA_DIR", self.settings_path.parent / "missing-data")):
            game.run(frame_limit=2)

        after = game.simulation.snapshot()
        self.assertEqual(after.tick, 2)
        self.assertGreater(after.fighters[0].x, before.fighters[0].x)
        self.assertLess(after.fighters[1].y, before.fighters[1].y)
        self.assertTrue(Settings.load(self.settings_path).show_fps)
        self.assertFalse(pygame.display.get_init())

    def test_both_down_keys_drop_through_platforms_with_held_only_input(self):
        game = Game(self.settings_path, self.controls_path, self.settings_path.with_name("match.json"))
        for index, fighter in enumerate(game.simulation.fighters):
            fighter.y = float(game.simulation.stage.floating[index].y)
        for key in (pygame.K_s, pygame.K_DOWN):
            self.keyboard.handle_event(key_event(pygame.KEYDOWN, key))
        self.keyboard.take_inputs()  # Only held buttons remain for the simulation.
        game.simulation.step(self.keyboard.take_inputs())
        for index, fighter in enumerate(game.simulation.fighters):
            self.assertGreater(fighter.y, game.simulation.stage.floating[index].y)

    def test_default_keyboard_special_chords_reach_both_fighters(self):
        game = Game(self.settings_path, self.controls_path, self.settings_path.with_name("match.json"))
        for key in (pygame.K_w, pygame.K_g, pygame.K_DOWN, pygame.K_k):
            self.keyboard.handle_event(key_event(pygame.KEYDOWN, key))
        game.simulation.step(self.keyboard.take_inputs())
        fire, water = game.simulation.snapshot().fighters
        self.assertEqual((fire.attack_animation, water.attack_animation), ("up_special", "down_special"))

    def test_local_four_player_selection_and_distinct_keyboard_bindings(self):
        Settings(render_fps=0).save(self.settings_path)
        game = Game(self.settings_path, self.controls_path, self.settings_path.with_name("match.json"))
        reported = []

        def click(x, y):
            pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(x, y)))

        def advance_display():
            reported.append(game.simulation.snapshot())
            if len(reported) == 1:
                pygame.event.post(key_event(pygame.KEYDOWN, pygame.K_F4))
            elif len(reported) == 2:
                click(365, 246)  # Local match setup.
            elif len(reported) == 3:
                click(490, 252)  # Four players, still in setup.
                click(710, 252)  # Four stocks.
                click(900, 252)  # One minute.
            elif len(reported) == 4:
                click(372, 315)  # Switch P1 to Water.
                click(900, 550)  # Start the configured match.
            elif len(reported) == 5:
                pygame.event.post(key_event(pygame.KEYDOWN, pygame.K_c))
                pygame.event.post(key_event(pygame.KEYDOWN, pygame.K_KP4))

        with (patch("core.game.perf_counter_ns", side_effect=range(0, 140_000_000, 20_000_000)),
              patch("core.game.MATCH_COUNTDOWN", 1),
              patch("pygame.display.flip", side_effect=advance_display)):
            game.run(frame_limit=6)

        self.assertEqual(len(reported[3].fighters), 2)
        self.assertEqual(len(reported[-1].fighters), 4)
        self.assertEqual([p.stocks for p in reported[-1].fighters], [4] * 4)
        self.assertEqual(reported[-1].fighters[0].character_id, "water")
        self.assertGreater(reported[-1].remaining_ticks, 3500)
        self.assertGreater(reported[-1].fighters[2].x, reported[-2].fighters[2].x)
        self.assertLess(reported[-1].fighters[3].x, reported[-2].fighters[3].x)

    def test_keyboard_starts_combat_and_f2_persists_collision_debug(self):
        Settings(render_fps=0).save(self.settings_path)
        game = Game(self.settings_path, self.controls_path, self.settings_path.with_name("match.json"))
        game.simulation.fighters[0].x = 600
        game.simulation.fighters[1].x = 636
        open_display = game._open_display

        def open_display_with_controls():
            open_display()
            pygame.event.post(key_event(pygame.KEYDOWN, pygame.K_f))
            pygame.event.post(key_event(pygame.KEYDOWN, pygame.K_F2))

        with (patch.object(game, "_open_display", open_display_with_controls),
              patch("core.game.perf_counter_ns", side_effect=range(0, 140_000_000, 20_000_000))):
            game.run(frame_limit=6)

        self.assertEqual(game.simulation.snapshot().fighters[1].damage, 7)
        self.assertTrue(Settings.load(self.settings_path).show_hitboxes)

    def test_pause_stops_simulation_and_can_resume_with_keyboard(self):
        Settings(render_fps=0).save(self.settings_path)
        game = Game(self.settings_path, self.controls_path, self.settings_path.with_name("match.json"))
        ticks = []

        def flip():
            ticks.append(game.simulation.tick)
            if len(ticks) in (1, 3):
                pygame.event.post(key_event(pygame.KEYDOWN, pygame.K_ESCAPE))

        with (patch("core.game.perf_counter_ns", side_effect=range(0, 100_000_000, 20_000_000)),
              patch("pygame.display.flip", side_effect=flip)):
            game.run(frame_limit=4)
        self.assertEqual(ticks[:3], [1, 1, 1])
        self.assertGreater(ticks[3], ticks[2])

    def test_training_from_menu_uses_selected_damage_and_ignores_p2_input(self):
        Settings(render_fps=0).save(self.settings_path)
        game = Game(self.settings_path, self.controls_path, self.settings_path.with_name("match.json"), start_in_menu=True)
        reported = []

        def flip():
            reported.append(game.simulation.snapshot())
            points = {1: (900, 246), 2: (533, 385), 3: (894, 550)}
            if len(reported) in points:
                pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=points[len(reported)]))
            elif len(reported) == 4:
                pygame.event.post(key_event(pygame.KEYDOWN, pygame.K_RIGHT))

        with (patch("core.game.perf_counter_ns", side_effect=range(0, 120_000_000, 20_000_000)),
              patch("pygame.display.flip", side_effect=flip)):
            game.run(frame_limit=5)

        self.assertTrue(game.simulation.rules.training)
        self.assertEqual(reported[-1].fighters[1].damage, 25)
        self.assertEqual(reported[-1].fighters[1].x, reported[-2].fighters[1].x)

    def test_enter_rematches_after_drawing_results(self):
        settings = Settings(resolution=(960, 540), render_fps=0)
        settings.save(self.settings_path)
        match_path = self.settings_path.with_name("match.json")
        match_path.write_text('{"stocks": 1}', encoding="utf-8")
        game = Game(self.settings_path, self.controls_path, match_path)
        game.simulation.fighters[0].y = game.simulation.stage.blast_bottom + 1
        draws = []

        def flip_and_continue():
            draws.append(game.simulation.result)
            if len(draws) == 1:
                pygame.event.post(key_event(pygame.KEYDOWN, pygame.K_RETURN))

        with (patch("core.game.perf_counter_ns", side_effect=(0, 20_000_000, 40_000_000)),
              patch("pygame.display.flip", side_effect=flip_and_continue)):
            game.run(frame_limit=2)

        self.assertEqual(draws[0].winner, 1)
        self.assertIsNone(draws[1])
        self.assertEqual([fighter.stocks for fighter in game.simulation.fighters], [1, 1])

    def test_bundled_sheets_loop_and_flip(self):
        pygame.display.set_mode((640, 360))
        loader = SpriteLoader()
        for character in ("fire", "water"):
            with self.subTest(character=character):
                clips = load_placeholders(loader, ASSET_DIR / "characters" / character)
                run, land = clips["run"], clips["land"]
                right = run.frame(0, 1).surface
                left = run.frame(0, -1).surface
                self.assertEqual(right.get_size(), CELL_SIZE)
                self.assertEqual(run.frame_index(4), 1)
                self.assertEqual(run.frame_index(24), 0)
                self.assertEqual(land.frame_index(60), 1)
                self.assertEqual(pygame.image.tobytes(left, "RGBA"),
                                 pygame.image.tobytes(pygame.transform.flip(right, True, False), "RGBA"))
                self.assertEqual(right.get_at((0, 0)).a, 0)
                attack = clips["attack"]
                self.assertNotEqual(pygame.image.tobytes(attack.frame(0, 1).surface, "RGBA"),
                                    pygame.image.tobytes(attack.frame(1, 1).surface, "RGBA"))
        self.assertFalse(loader.warnings)

    def test_game_draws_custom_art_from_character_config(self):
        data_dir = self.settings_path.parent
        animations = data_dir / "animations"
        animations.mkdir()
        sprite = pygame.Surface((12, 10), pygame.SRCALPHA)
        sprite.fill((221, 80, 240, 255))
        pygame.image.save(sprite, data_dir / "custom.png")
        (animations / "fire.json").write_text(
            '{"sprite_sheet":"../custom.png","animations":{"idle":{"frames":[[0,0,12,10]]}}}', encoding="utf-8",
        )
        game = Game(self.settings_path, self.controls_path, data_dir / "match.json")
        x, y = map(round, game.simulation.stage.spawns[0])
        drawn_colors = []

        def capture_display():
            drawn_colors.append(pygame.display.get_surface().get_at((x, y - 5)))

        with (patch("rendering.renderer.DATA_DIR", data_dir), patch("pygame.display.flip", side_effect=capture_display)):
            game.run(frame_limit=1)
        self.assertEqual(drawn_colors, [(221, 80, 240, 255)])
