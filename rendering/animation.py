"""Pick and advance visual clips from read-only simulation poses."""

from dataclasses import dataclass

import pygame

from core.simulation import FighterPose
from gameplay.attacks import Action
from rendering.spritesheet import Clip, SpriteFrame

FALLBACKS = {
    "walk": ("run",), "run": ("walk",), "fast_fall": ("fall", "jump"), "fall": ("jump",),
    "hurt": ("knockback",), "knockback": ("hurt",), "shield_break": ("hurt",),
    "grab": ("attack",), "grab_hold": ("grab",), "grabbed": ("hurt",), "throw": ("attack",),
    "neutral_attack": ("attack",), "side_attack": ("attack", "neutral_attack"),
    "up_attack": ("attack",), "down_attack": ("attack",),
    "dash_attack": ("side_attack", "attack"), "neutral_air": ("attack",),
    "forward_air": ("side_attack", "attack"), "back_air": ("side_attack", "attack"),
    "up_air": ("up_attack", "attack"), "down_air": ("down_attack", "attack"),
    "neutral_special": ("special", "attack"),
    "side_special": ("special", "neutral_special"), "up_special": ("special", "neutral_special"),
    "down_special": ("special", "neutral_special"),
    "awakening": ("down_special", "special", "attack"),
}
MOVEMENT_SUBSTITUTES = {
    "land": "crouch", "shield": "crouch", "dodge": "crouch", "hurt": "fall", "knockback": "fall",
    "shield_break": "fall", "ledge_hang": "fall", "ledge_climb": "land", "down_attack": "crouch", "down_air": "fall", "up_attack": "jump",
}


@dataclass(frozen=True)
class AnimationSample:
    requested: str
    clip: str
    index: int
    sprite: SpriteFrame


class AnimationController:
    def __init__(self, custom: dict[str, Clip], bundled: dict[str, Clip], fallback: pygame.Surface) -> None:
        self.custom, self.bundled = custom, bundled
        width, height = fallback.get_size()
        left = -(width // 2)
        self.static = (SpriteFrame(fallback, (left, -height)),
                       SpriteFrame(pygame.transform.flip(fallback, True, False), (-width - left, -height)))
        self.sample = AnimationSample("idle", "static", 0, self.static[0])
        self.reset()

    def reset(self) -> None:
        self._key: tuple[str, int] | None = None
        self._age = 0

    def resolve(self, name: str) -> tuple[str, Clip | None]:
        aliases = FALLBACKS.get(name, ())
        if not aliases and name.endswith(("_attack", "_air")):
            aliases = ("attack",)
        elif not aliases and name.endswith("_special"):
            aliases = ("special", "neutral_special")
        # Prefer supplied alternatives (e.g. a generic attack) to bundled art.
        for choices, bank in (((name, *aliases), self.custom), ((name, *aliases), self.bundled)):
            for choice in choices:
                if choice in bank:
                    return choice, bank[choice]
        substitute = MOVEMENT_SUBSTITUTES.get(name)
        if substitute is None and name.endswith("_air"):
            substitute = "jump"
        elif substitute is None and name.endswith(("_attack", "_special")):
            substitute = "run"
        for choice in (substitute, "idle"):
            if choice is not None:
                for bank in (self.custom, self.bundled):
                    if choice in bank:
                        return choice, bank[choice]
        return "static", None

    def advance(self, pose: FighterPose, *, victory: bool = False) -> AnimationSample:
        """Sample every visual tick; motion and attacks use authoritative counters."""
        age = None
        timing = None
        if victory:
            name = "victory"
        elif pose.respawn_ticks:
            name = "respawn"
        elif pose.action == Action.ATTACK and pose.attack_animation:
            name, age, timing = pose.attack_animation, pose.attack_frame, pose.attack_timing
        elif pose.action == Action.HITSTUN:
            name = "hurt" if pose.hitlag else "knockback"
        elif pose.action == Action.LANDING_LAG:
            name = "land"
        elif pose.action != Action.READY:
            name = pose.action.value
        else:
            name, age = pose.motion.value, pose.motion_tick

        key = name, pose.reset_count
        if key != self._key:
            self._key, self._age = key, 0
        elif not pose.hitlag or victory:
            self._age += 1
        selected, clip = self.resolve(name)
        if clip is None:
            sample = AnimationSample(name, selected, 0, self.static[pose.facing < 0])
        else:
            index = clip.frame_index(self._age if age is None else age, timing)
            facing = pose.attack_facing if name == "back_air" and selected != name else pose.facing
            sample = AnimationSample(name, selected, index, clip.frame(index, facing))
        self.sample = sample
        return sample
