import json
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import pygame

from controls.state import Button, InputState
from core.simulation import FighterPose, Simulation
from gameplay.attacks import Action
from gameplay.fighter import Motion
from rendering.animation import AnimationController
from rendering.spritesheet import SpriteLoader


class AnimationTests(unittest.TestCase):
    def setUp(self):
        temp = self.enterContext(TemporaryDirectory())
        self.directory = Path(temp)
        self.path = self.directory / "fighter.json"
        sheet = pygame.Surface((24, 16), pygame.SRCALPHA)
        sheet.set_at((8, 1), (180, 44, 41, 255))
        sheet.set_at((16, 1), (41, 70, 115, 255))
        sheet.set_at((0, 9), (78, 170, 89, 255))
        pygame.image.save(sheet, self.directory / "art.png")
        self.loader = SpriteLoader()
        self.fallback = pygame.Surface((12, 20), pygame.SRCALPHA)

    def load(self, animations, **defaults):
        config = {"sprite_sheet": "art.png", "frame_width": 8, "frame_height": 8, "animations": animations}
        self.path.write_text(json.dumps({**config, **defaults}), encoding="utf-8")
        return self.loader.load(self.path)

    def test_grid_wrap_extracts_requested_cells_and_looping_uses_clip_fps(self):
        clips = self.load({"run": {"column": 1, "frames": 3, "fps": 10}})
        run = clips["run"]
        self.assertEqual([run.frame(i, 1).surface.get_at((0, 1))[:3] for i in range(3)],
                         [(180, 44, 41), (41, 70, 115), (78, 170, 89)])
        self.assertEqual(run.frame_index(11), 1)
        self.assertEqual(run.frame_index(18), 0)

    def test_irregular_rectangles_and_offsets_stay_anchored_when_scaled_and_flipped(self):
        clips = self.load({"idle": {
            "frames": [[8, 0, 5, 4], [16, 0, 8, 6]], "offset": [1, -1], "loop": False,
            "frame_overrides": {"0": {"anchor": [2, 3], "offset": [1, 1]}},
        }}, scale=2)
        idle = clips["idle"]
        right, left = idle.frame(0, 1), idle.frame(0, -1)
        self.assertEqual(right.surface.get_size(), (10, 8))
        self.assertEqual(right.offset, (0, -6))
        self.assertEqual(left.offset, (-10, -6))
        self.assertEqual(left.surface.get_at((9, 2)), (180, 44, 41, 255))
        self.assertEqual(idle.frame_index(900), 1)
        self.assertEqual(idle.frame(1, 1).offset, (-6, -14))

    def test_bad_clips_are_isolated_and_missing_assets_fall_back(self):
        clips = self.load({
            "idle": {"frames": 1}, "shield": {"row": 99, "frames": 2},
            "hurt": {"frames": 1, "sprite_sheet": "absent.png"}, "walk": {"frames": True},
            "victory": {"frames": 1, "loop": "false"},
        })
        self.assertEqual(set(clips), {"idle"})
        self.assertEqual(len(self.loader.warnings), 4)
        pose = FighterPose(0, 0, 1, 0, action=Action.SHIELD)
        self.assertEqual(AnimationController(clips, {}, self.fallback).advance(pose).clip, "idle")
        static = AnimationController({}, {}, self.fallback)
        self.assertIs(static.advance(pose).sprite.surface, self.fallback)
        self.assertEqual(self.loader.load(self.directory / "absent.json"), {})

    def test_custom_alias_takes_priority_while_bundled_motion_remains_available(self):
        clips = self.load({"attack": {"frames": 3, "sync": "attack"}, "run": {"frames": 2}})
        animator = AnimationController({"attack": clips["attack"]}, {"run": clips["run"]}, self.fallback)
        pose = FighterPose(0, 0, 1, 0, motion=Motion.RUN, motion_tick=5)
        self.assertEqual(animator.advance(pose).clip, "run")
        attack = replace(pose, action=Action.ATTACK, attack_animation="neutral_air", attack_frame=7,
                         attack_timing=(2, 2, 6))
        sample = animator.advance(attack)
        self.assertEqual((sample.clip, sample.index), ("attack", 2))

        # A custom run is not a better combat pose than a bundled strike.
        animator = AnimationController({"run": clips["run"]}, {"attack": clips["attack"]}, self.fallback)
        self.assertEqual(animator.advance(replace(attack, attack_animation="neutral_attack")).clip, "attack")

    def test_combat_phase_drives_sprite_and_hitstun_interrupts_playback(self):
        clips = self.load({
            "neutral_attack": {"frames": 4, "phase_frames": {"startup": [0, 1], "active": [1, 2], "recovery": [3, 1]}},
            "hurt": {"frames": 2, "fps": 60}, "victory": {"frames": 2, "fps": 60},
        })
        animator = AnimationController(clips, {}, self.fallback)
        simulation = Simulation()
        idle = InputState()
        simulation.step((InputState(pressed=Button.ATTACK), idle))
        for _ in range(4):
            simulation.step((idle, idle))
        startup = simulation.snapshot().fighters[0]
        self.assertEqual(animator.advance(startup).index, 0)
        simulation.step((idle, idle))
        active = simulation.snapshot().fighters[0]
        self.assertEqual(animator.advance(active).index, 1)
        self.assertEqual(animator.advance(replace(active, attack_frame=7)).index, 2)
        self.assertEqual(animator.advance(replace(active, attack_frame=8)).index, 3)
        interrupted = replace(active, action=Action.HITSTUN, hitlag=3)
        self.assertEqual(animator.advance(interrupted).clip, "hurt")
        self.assertEqual(animator.advance(interrupted).index, 0)
        self.assertEqual(animator.advance(interrupted, victory=True).index, 0)
        self.assertEqual(animator.advance(interrupted, victory=True).index, 1)
        animator.reset()
        self.assertEqual(animator.advance(interrupted, victory=True).index, 0)

    def test_cached_surface_is_reused_when_only_alignment_differs(self):
        clips = self.load({"idle": {"frames": 1}, "shield": {"frames": 1, "offset": [1, 0]}})
        a, b = (clips[name].frame(0, 1) for name in ("idle", "shield"))
        self.assertIs(a.surface, b.surface)
        self.assertNotEqual(a.offset, b.offset)
