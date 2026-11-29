"""Built-in layout for the disposable prototype sheets."""

from pathlib import Path

from core.config import SIMULATION_HZ
from gameplay.fighter import Motion
from rendering.spritesheet import Clip, SpriteLoader

CELL_SIZE = (64, 72)
COLUMNS = 6
# Sheet rows in order: motion, used columns, ticks per frame, looping.
LAYOUT = (
    (Motion.IDLE, 2, 21, True),
    (Motion.WALK, 6, 5, True),
    (Motion.RUN, 6, 4, True),
    (Motion.CROUCH, 1, 1, False),
    (Motion.JUMP, 2, 9, False),
    (Motion.FALL, 2, 8, False),
    (Motion.FAST_FALL, 2, 4, True),
    (Motion.LAND, 2, 2, False),
)


COMBAT_CELL_SIZE = (100, 88)
COMBAT_ROWS = ("attack", "up_attack", "down_attack", "neutral_special", "shield", "dodge", "hurt", "victory")


def load_placeholders(loader: SpriteLoader, directory: Path) -> dict[str, Clip]:
    animations = {}
    if (directory / "placeholder.png").is_file():
        for row, (motion, count, ticks, loop) in enumerate(LAYOUT):
            animations[motion.value] = {"row": row, "frames": count, "fps": SIMULATION_HZ / ticks, "loop": loop}
    if (directory / "placeholder_combat.png").is_file():
        for row, name in enumerate(COMBAT_ROWS):
            spec = {
                "sprite_sheet": "placeholder_combat.png", "row": row, "frames": 3,
                "frame_width": COMBAT_CELL_SIZE[0], "frame_height": COMBAT_CELL_SIZE[1],
                "fps": 10, "loop": False,
            }
            if row < 4:
                spec["phase_frames"] = {"startup": [0, 1], "active": [1, 1], "recovery": [2, 1]}
            animations[name] = spec
        for name, substitute in (("side_special", "attack"), ("up_special", "up_attack"),
                                  ("down_special", "shield" if directory.name == "water" else "down_attack")):
            animations[name] = {**animations[substitute], "loop": False,
                                "phase_frames": {"startup": [0, 1], "active": [1, 1], "recovery": [2, 1]}}
    width, height = CELL_SIZE
    return loader.load_config({
        "sprite_sheet": "placeholder.png", "frame_width": width, "frame_height": height,
        "animations": animations,
    }, directory, f"{directory} placeholders")
