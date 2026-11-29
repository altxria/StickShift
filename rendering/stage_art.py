"""Cached backdrop and surfaces for the four themed arenas."""

from dataclasses import dataclass
from functools import lru_cache
from math import sin
from random import Random

import pygame
from pygame import draw

from core.config import VIEW_SIZE
from rendering.battlefield_art import paint_battlefield
from stages.base import Platform, Stage

Color = tuple[int, int, int]


@dataclass(frozen=True)
class Palette:
    sky: Color
    horizon: Color
    far: Color
    near: Color
    core: Color
    surface: Color
    trim: Color


PALETTES = {
    "volcanic": Palette((25, 15, 35), (116, 53, 54), (89, 42, 54), (47, 28, 44), (39, 29, 41), (83, 51, 59), (254, 145, 83)),
    "frozen": Palette((26, 46, 79), (115, 160, 188), (71, 117, 154), (45, 84, 128), (36, 73, 116), (80, 133, 172), (206, 243, 249)),
    "sky": Palette((31, 48, 88), (146, 122, 114), (128, 91, 111), (70, 64, 100), (69, 57, 80), (141, 102, 90), (255, 217, 143)),
    "forest": Palette((11, 33, 37), (55, 105, 86), (35, 77, 75), (23, 58, 57), (32, 45, 45), (63, 66, 50), (154, 208, 131)),
}


def mix(first: Color, second: Color, amount: float) -> Color:
    return tuple(round(a + (b - a) * amount) for a, b in zip(first, second))


def _gradient(world, palette):
    width, height = VIEW_SIZE
    for y in range(height):
        color = mix(palette.sky, palette.horizon, y / 455) if y < 455 else mix(palette.horizon, palette.sky, (y - 455) / 310)
        draw.line(world, color, (0, y), (width, y))


def _mountains(world, rng, palette, *, snow):
    for layer, color in ((0, palette.far), (1, palette.near)):
        for index in range(8):
            x = 10 + index * 189 - layer * 73
            peak = rng.randint(193, 356) + 41 * layer
            draw.polygon(world, color, ((x - 145, 573), (x, peak), (x + 39, peak + 47), (x + 175, 573)))
            draw.polygon(world, mix(color, palette.sky, 0.33), ((x, peak), (x + 39, peak + 47), (x + 175, 573), (x + 24, 488)))
            if snow and layer == 0:
                cap = ((x, peak), (x + 53, peak + 67), (x + 24, peak + 58), (x + 8, peak + 71),
                       (x - 10, peak + 48), (x - 28, peak + 68))
                draw.polygon(world, mix(palette.trim, color, 0.48), cap)


def _volcano(world, rng, palette):
    _mountains(world, rng, palette, snow=False)
    draw.polygon(world, (59, 35, 48), ((420, 580), (622, 302), (709, 312), (860, 580)))
    draw.lines(world, (169, 65, 58), False, ((632, 309), (648, 381), (636, 403), (672, 456), (680, 580)), 6)
    draw.lines(world, (235, 101, 63), False, ((632, 313), (648, 381), (636, 403), (672, 456)), 2)
    for index in range(7):
        x, y = 651 + index * 20, 296 - index * 15
        draw.ellipse(world, mix(palette.far, palette.sky, index / 12), (x - 34, y - 13, 76 + index * 7, 25 + index * 3))
    for y in range(597, 720):
        draw.line(world, mix((139, 45, 54), (61, 27, 43), (y - 597) / 123), (0, y), (1280, y))
    for _ in range(48):
        x, y = rng.randrange(1280), rng.randrange(600, 719)
        draw.line(world, rng.choice(((214, 78, 60), (115, 53, 55), (242, 115, 63))), (x, y), (x + rng.randrange(11, 77), y), 1)


def _clouds(world, rng, palette):
    draw.circle(world, (238, 183, 121), (922, 216), 66)
    draw.circle(world, (252, 207, 147), (922, 216), 55)
    for layer, base in ((0, 330), (1, 454), (2, 586)):
        tone = mix(palette.far, palette.horizon, (2 - layer) * 0.22)
        for x in range(-150, 1280, 150):
            y = base + rng.randrange(-35, 31)
            draw.ellipse(world, tone, (x, y, rng.randrange(190, 360), rng.randrange(30, 80)))
            draw.line(world, mix(tone, palette.trim, 0.22), (x + 32, y + 19), (x + 135, y + 19), 2)
    for x, y in ((106, 395), (1110, 365), (67, 529), (1188, 515)):
        draw.polygon(world, palette.near, ((x - 10, y), (x + 79, y), (x + 63, y + 37), (x + 12, y + 26)))
        for dx in (6, 36, 60):
            draw.rect(world, palette.near, (x + dx, y - 41, 8, 41))
        draw.line(world, palette.surface, (x - 5, y - 42), (x + 73, y - 42), 5)


def _woods(world, rng, palette):
    for layer in range(3):
        color = mix(palette.far, palette.sky, layer * 0.33)
        for x in range(-55 + layer * 53, 1340, 115):
            top = rng.randrange(135, 305)
            bend = rng.randrange(-44, 44)
            width = 18 + layer * 8
            draw.polygon(world, color, ((x, 720), (x + bend, top), (x + bend + width, top), (x + width + 58, 720)))
            draw.ellipse(world, color, (x + bend - 75, top - 48, 165, 85))
            for side in (-1, 1):
                draw.line(world, color, (x + width // 2, top + 125), (x + side * 60, top + 62), 9 + layer * 4)
    for x, y in ((99, 488), (1123, 429), (1220, 512)):
        draw.polygon(world, palette.near, ((x - 36, y), (x + 36, y - 5), (x + 11, y + 35), (x - 15, y + 25)))
        for dx in (-20, 0, 19):
            draw.line(world, (95, 142, 106), (x + dx, y), (x + dx, y - 20), 2)
            draw.ellipse(world, palette.trim, (x + dx - 9, y - 23, 18, 6))
    for _ in range(55):
        draw.circle(world, mix(palette.far, palette.trim, rng.random() * 0.7), (rng.randrange(1280), rng.randrange(186, 607)), 1)


def _platform(world, platform: Platform, key, palette, rng, main):
    x, right, y = platform.x, platform.right, platform.y
    center = (x + right) // 2
    depth = 91 if main else 47
    points = ((x, y), (right, y), (right - 13, y + 14), (right - 48, y + depth // 2),
              (center + 37, y + depth), (center - 49, y + depth - 8), (x + 36, y + depth // 2), (x + 14, y + 16))
    draw.polygon(world, palette.core, points)
    draw.polygon(world, mix(palette.core, palette.near, 0.66), ((center - 81, y + 10), (right - 38, y + 10),
                 (right - 48, y + depth // 2), (center + 37, y + depth), (center - 17, y + depth // 2)))
    draw.polygon(world, palette.surface, ((x, y), (right, y), (right - 13, y + 17), (x + 14, y + 17)))
    draw.line(world, palette.trim, (x, y), (right, y), 3)
    for px in range(x + 30, right - 20, 47):
        if key == "volcanic":
            draw.lines(world, mix(palette.trim, palette.core, 0.24), False,
                       ((px, y + 10), (px + 5, y + 19), (px - 4, y + 25), (px + 9, y + 31)), 2)
        elif key == "frozen":
            length = rng.randrange(18, 49)
            draw.polygon(world, mix(palette.trim, palette.surface, 0.42), ((px - 7, y + 10), (px + 8, y + 9), (px + 2, y + length)))
        elif key == "sky":
            draw.rect(world, mix(palette.trim, palette.core, 0.46), (px - 4, y + 9, 8, 19))
            draw.rect(world, palette.trim, (px - 7, y + 10, 14, 2))
        elif key == "forest":
            draw.lines(world, (98, 112, 66), False, ((px + 11, y + 5), (px - 1, y + 21), (px - 7, y + 32)), 3)
            draw.ellipse(world, palette.trim, (px - 11, y + 9, 13, 5))


@lru_cache(maxsize=8)
def paint_stage(stage: Stage) -> pygame.Surface:
    """Return shared, read-only arena art. Draw dynamic objects on a separate surface."""
    if stage.id not in PALETTES:
        return paint_battlefield(stage)
    palette = PALETTES[stage.id]
    world = pygame.Surface(VIEW_SIZE).convert()
    _gradient(world, palette)
    rng = Random(stage.id)
    if stage.id == "volcanic":
        _volcano(world, rng, palette)
    elif stage.id == "frozen":
        _mountains(world, rng, palette, snow=True)
        draw.circle(world, (171, 209, 224), (873, 194), 47, 2)
        for _ in range(95):
            draw.circle(world, mix(palette.far, palette.trim, 0.4), (rng.randrange(1280), rng.randrange(110, 635)), 1)
    elif stage.id == "sky":
        _clouds(world, rng, palette)
    elif stage.id == "forest":
        _woods(world, rng, palette)
    for platform in (*stage.floating, stage.main):
        _platform(world, platform, stage.id, palette, rng, platform is stage.main)
    return world


def paint_vent(world: pygame.Surface, stage: Stage, phase: str, tick: int) -> None:
    vent = stage.vent
    if not vent or not phase:
        return
    x, y, width = vent.x, stage.main.y, vent.width
    if phase == "warning":
        pulse = 0.35 + 0.3 * sin(tick / 4)
        color = mix((120, 50, 58), (255, 170, 77), pulse)
        for offset in range(0, width, 15):
            draw.line(world, color, (x + offset, y - 4), (x + offset + 8, y - 12), 3)
    else:
        for offset in range(0, width, 13):
            height = vent.height - (tick + offset) % 27
            color = (255, 166, 75) if offset % 2 else (230, 79, 58)
            draw.polygon(world, color, ((x + offset - 4, y), (x + offset + 8, y - height), (x + offset + 13, y)))
