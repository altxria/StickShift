"""Generate the disposable fighter PNGs: python -m tools.make_placeholder_sheets."""

import argparse
from math import sin, tau

import pygame
from pygame import draw

from core.config import ASSET_DIR
from gameplay.fighter import Motion
from rendering.placeholder_sprites import CELL_SIZE, COLUMNS, COMBAT_CELL_SIZE, COMBAT_ROWS, LAYOUT

INK = (10, 20, 32)
PALETTES = {
    "fire": ((255, 133, 82), (254, 215, 142), (167, 64, 63)),
    "water": ((84, 218, 249), (195, 255, 246), (44, 114, 157)),
    "earth": ((201, 167, 103), (252, 224, 164), (102, 112, 72)),
    "air": ((183, 250, 230), (239, 255, 248), (78, 154, 153)),
    "lightning": ((255, 218, 83), (255, 245, 165), (169, 120, 52)),
    "ice": ((153, 208, 255), (226, 251, 255), (74, 117, 194)),
    "metal": ((220, 174, 131), (254, 235, 207), (127, 74, 52)),
    "nature": ((154, 236, 125), (226, 255, 193), (63, 128, 62)),
    "shadow": ((199, 150, 255), (238, 211, 255), (94, 56, 141)),
    "light": ((255, 234, 173), (255, 252, 225), (146, 108, 62)),
}

# Phases/poses in order: head, hip, rear hand, lead hand, rear foot, lead foot.
COMBAT_POSES = {
    "attack": (
        ((46, 33), (48, 62), (36, 48), (51, 43), (37, 83), (63, 83)),
        ((58, 35), (48, 61), (34, 51), (84, 47), (32, 83), (65, 83)),
        ((52, 35), (48, 61), (38, 58), (66, 56), (36, 83), (64, 83)),
    ),
    "up_attack": (
        ((52, 39), (49, 65), (36, 62), (59, 62), (40, 83), (62, 83)),
        ((49, 29), (51, 60), (34, 53), (58, 8), (39, 83), (62, 83)),
        ((51, 34), (51, 62), (37, 53), (61, 39), (39, 83), (62, 83)),
    ),
    "down_attack": (
        ((54, 48), (44, 68), (36, 62), (62, 62), (35, 83), (60, 83)),
        ((58, 50), (46, 69), (31, 66), (82, 75), (34, 83), (65, 83)),
        ((55, 45), (47, 68), (34, 64), (70, 69), (35, 83), (64, 83)),
    ),
    "neutral_special": (
        ((47, 34), (48, 61), (38, 50), (57, 50), (37, 83), (62, 83)),
        ((56, 35), (49, 61), (75, 55), (82, 49), (36, 83), (63, 83)),
        ((52, 34), (49, 61), (61, 56), (70, 54), (37, 83), (62, 83)),
    ),
    "shield": (
        ((51, 38), (46, 65), (63, 51), (65, 41), (36, 83), (58, 83)),
        ((51, 41), (46, 68), (62, 54), (65, 45), (36, 83), (58, 83)),
        ((50, 42), (47, 69), (60, 55), (61, 42), (36, 83), (58, 83)),
    ),
    "dodge": (
        ((52, 43), (47, 66), (30, 63), (61, 58), (34, 83), (58, 83)),
        ((56, 57), (42, 67), (33, 51), (65, 69), (33, 83), (50, 70)),
        ((51, 47), (48, 69), (35, 63), (67, 62), (39, 83), (62, 83)),
    ),
    "hurt": (
        ((41, 34), (51, 60), (28, 42), (66, 44), (41, 83), (65, 79)),
        ((39, 38), (52, 61), (27, 43), (67, 48), (44, 81), (64, 70)),
        ((45, 39), (53, 63), (34, 50), (64, 54), (46, 82), (67, 78)),
    ),
    "victory": (
        ((50, 33), (49, 61), (36, 55), (66, 43), (38, 83), (61, 83)),
        ((50, 32), (49, 61), (34, 33), (65, 18), (38, 83), (61, 83)),
        ((50, 33), (49, 61), (35, 22), (65, 19), (38, 83), (61, 83)),
    ),
}

def pose(motion: Motion, frame: int):
    """Head, hip, rear hand, lead hand, rear foot, lead foot; right-facing."""
    if motion in (Motion.WALK, Motion.RUN):
        swing = sin(tau * frame / 6)
        bob = 2 * (frame % 3 == 1)
        lean, stride = (7, 17) if motion == Motion.RUN else (2, 12)
        return ((32 + lean, 17 + bob), (31, 47 + bob), (30 - round(13 * swing), 45),
                (35 + round(13 * swing), 43), (31 - round(stride * swing), 67 - round(max(0, swing) * 7)),
                (35 + round(stride * swing), 67 - round(max(0, -swing) * 7)))
    return {
        Motion.IDLE: ((32, 17 + frame), (31, 45 + frame), (19, 43), (44, 41 - frame), (24, 67), (40, 67)),
        Motion.CROUCH: ((39, 30), (29, 52), (18, 48), (47, 49), (23, 67), (44, 67)),
        Motion.JUMP: ((36, 14 + frame * 3), (31, 42), (17, 32), (49, 25 + frame * 9), (19, 66), (43, 57)),
        Motion.FALL: ((34, 19), (31, 45), (16, 32 + frame * 3), (49, 30 + frame * 4), (24, 64), (43, 66)),
        Motion.FAST_FALL: ((37, 22 + frame), (30, 47), (16, 31), (48, 30 + frame * 2), (24, 64), (43, 67)),
        Motion.LAND: ((38 - frame * 2, 29 - frame * 5), (31, 51 - frame * 3), (19, 48), (49, 45), (23, 67), (44, 67)),
    }[motion]


def paint_frame(motion: Motion, frame: int, element: str) -> pygame.Surface:
    return paint_pose(CELL_SIZE, pose(motion, frame), element, frame)


def paint_pose(size, points, element, frame) -> pygame.Surface:
    sprite = pygame.Surface(size, pygame.SRCALPHA)
    body, light, shadow = PALETTES[element]
    (hx, hy), hip, rear_hand, hand, rear_foot, foot = points
    shoulder = (hx - 2, hy + 13)

    def limb(start, end, color, offset):
        bend = ((start[0] + end[0]) // 2 + offset, (start[1] + end[1]) // 2)
        for tint, width in ((INK, 9), (color, 5)):
            draw.lines(sprite, tint, False, (start, bend, end), width)
            for joint in (start, bend, end):
                draw.circle(sprite, tint, joint, width // 2)

    limb(hip, rear_foot, shadow, -2)
    limb(shoulder, rear_hand, shadow, -3)
    limb(shoulder, hip, body, 0)
    limb(hip, foot, body, 2)
    limb(shoulder, hand, body, 2)
    draw.line(sprite, light, (foot[0], foot[1] - 1), (foot[0] + 2, foot[1] - 1), 2)

    if element == "fire":
        tail = ((hx - 7, hy + 9), (hx - 20, hy + 10 + frame % 3), (hx - 16, hy + 17), (hx - 3, hy + 14))
        draw.polygon(sprite, INK, tail)
        draw.line(sprite, light, tail[1], tail[3], 2)
    elif element == "water":
        draw.arc(sprite, light, (hx - 18, hy - 10, 20, 27), 1.6, 4.7, 2)
    elif element == "air":
        draw.arc(sprite, light, (hx - 28, hy - 8, 22, 14), 0.15, 4.6, 2)
    elif element == "lightning":
        draw.lines(sprite, light, False, ((hx - 8, hy - 4), (hx - 14, hy - 10), (hx - 18, hy - 3), (hx - 25, hy - 7)), 2)
    elif element == "ice":
        draw.polygon(sprite, shadow, ((hx - 4, hy - 8), (hx - 16, hy - 13), (hx - 16, hy + 4), (hx - 6, hy + 5)))
    else:
        draw.polygon(sprite, shadow, ((hx - 7, hy + 3), (hx - 20, hy + 11), (hx - 18, hy + 24), (hx, hy + 17)))

    draw.circle(sprite, INK, (hx, hy), 14)
    draw.circle(sprite, body, (hx, hy), 11)
    draw.arc(sprite, light, (hx - 8, hy - 8, 15, 15), 1.05, 2.8, 2)
    draw.line(sprite, INK, (hx + 2, hy + 2), (hx + 9, hy + 2), 2)
    return sprite


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--combat-only", action="store_true", help="leave the existing movement sheets alone")
    parser.add_argument("fighters", nargs="*", metavar="FIGHTER", help="only regenerate the named fighters")
    args = parser.parse_args()
    if any(fighter not in PALETTES for fighter in args.fighters):
        parser.error("valid fighters: " + ", ".join(PALETTES))
    width, height = CELL_SIZE
    combat_width, combat_height = COMBAT_CELL_SIZE
    for element in args.fighters or PALETTES:
        directory = ASSET_DIR / "characters" / element
        directory.mkdir(parents=True, exist_ok=True)
        if not args.combat_only:
            sheet = pygame.Surface((width * COLUMNS, height * len(LAYOUT)), pygame.SRCALPHA)
            for row, (motion, count, _, _) in enumerate(LAYOUT):
                for column in range(count):
                    sheet.blit(paint_frame(motion, column, element), (column * width, row * height))
            pygame.image.save(sheet, directory / "placeholder.png")
        combat = pygame.Surface((3 * combat_width, len(COMBAT_ROWS) * combat_height), pygame.SRCALPHA)
        for row, name in enumerate(COMBAT_ROWS):
            for column, points in enumerate(COMBAT_POSES[name]):
                frame = paint_pose(COMBAT_CELL_SIZE, points, element, column)
                combat.blit(frame, (column * combat_width, row * combat_height))
        pygame.image.save(combat, directory / "placeholder_combat.png")
        print(directory)


if __name__ == "__main__":
    main()
