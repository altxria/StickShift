"""Tick-based cosmetic drawing; no gameplay entity depends on these effects."""

from math import cos, sin, tau

import pygame
from pygame import draw

from characters.base import Character
from gameplay.combat import Effect, ProjectilePose
from gameplay.hitboxes import Box

Color = tuple[int, int, int]
WHITE = (239, 250, 250)
EMBER = (255, 177, 68)
HOT = (255, 232, 143)
RIPPLE = (168, 246, 255)


def box_rect(box: Box) -> pygame.Rect:
    return pygame.Rect(round(box.x), round(box.y), round(box.width), round(box.height))


def draw_slash(canvas: pygame.Surface, box: Box, color: Color) -> None:
    rect = box_rect(box)
    size = (max(6, rect.width), max(6, rect.height))
    orbit = pygame.Rect((0, 0), size)
    orbit.center = rect.center
    draw.arc(canvas, color, orbit, 0.32, 3.65, 4)
    draw.arc(canvas, WHITE, orbit.inflate(-8, -8), 0.66, 2.45, 2)


def draw_projectile(canvas: pygame.Surface, projectile: ProjectilePose, character: Character, tick: int) -> None:
    x, y = map(round, projectile.box.center)
    direction = projectile.facing
    color = character.color
    if character.id == "fire":
        tail = x - direction * 27
        draw.polygon(canvas, (143, 54, 62), ((tail, y + 5), (x - direction * 5, y - 10), (x + direction * 10, y - 3),
                                             (x + direction * 7, y + 8)))
        draw.circle(canvas, color, (x, y), 10)
        draw.circle(canvas, HOT, (x + direction * 3, y - 2), 5)
        for i in range(3):
            age = (tick + i * 5) % 13
            draw.circle(canvas, EMBER, (tail - direction * age, y + i * 5 - 5), 1 + int(age < 6))
        return
    if character.id == "water":
        draw.ellipse(canvas, (32, 97, 147), (x - 16, y - 12, 32, 24))
        draw.ellipse(canvas, color, (x - 14, y - 10, 28, 20), 2)
        draw.arc(canvas, RIPPLE, (x - 11, y - 8, 22, 16), 0.35, 2.7, 2)
        draw.circle(canvas, WHITE, (x + direction * 5, y - 3), 3)
        for i in range(3):
            dx = x - direction * (16 + i * 8 + tick % 3)
            draw.circle(canvas, color, (dx, y + (i - 1) * 5), 3 - i, 1)
        return
    for i in range(3, 0, -1):
        tail = (x - direction * (8 + i * 8), y + ((tick + 2 * i) % 5) - 2)
        tint = tuple(channel // (i + 1) + 23 for channel in color)
        draw.circle(canvas, tint, tail, 6 - i)
    glow = tuple(channel // 2 for channel in color)
    draw.ellipse(canvas, glow, (x - 16, y - 11, 32, 22))
    draw.ellipse(canvas, color, (x - 12, y - 8, 24, 16))
    draw.ellipse(canvas, WHITE, (x - 7, y - 3, 14, 6))


def draw_barrier(canvas: pygame.Surface, center: tuple[int, int], remaining: int, tick: int, color: Color) -> None:
    x, y = center
    if remaining < 18 and tick % 5 < 2:
        return
    draw.ellipse(canvas, (38, 109, 153), (x - 39, y - 39, 78, 78), 2)
    spin = tick * 0.09
    for arc in range(3):
        start = spin + arc * tau / 3
        draw.arc(canvas, color, (x - 37, y - 37, 74, 74), start, start + 1.3, 3)
        dot = x + round(cos(start) * 37), y - round(sin(start) * 37)
        draw.circle(canvas, RIPPLE, dot, 2)


def draw_special_trail(canvas: pygame.Surface, feet: tuple[int, int], facing: int, effect: str, tick: int,
                       color: Color) -> None:
    x, y = feet
    if effect == "flame_dash":
        center = y - 31
        draw.polygon(canvas, (146, 48, 60), ((x - 69 * facing, center + 17), (x - 30 * facing, center - 14),
                                             (x + 41 * facing, center - 10), (x + 49 * facing, center + 5)))
        draw.lines(canvas, EMBER, False, ((x - 52 * facing, center + 12), (x + 25 * facing, center - 9),
                                         (x + 42 * facing, center - 4)), 4)
    elif effect == "flame_rise":
        for i in range(3):
            base = x + i * 12 - 12
            draw.polygon(canvas, EMBER if i == 1 else color, ((base - 9, y - 20), (base + 7, y - 22),
                         (base + 3, y + 16 + (tick + i * 3) % 16)))
    elif effect == "eruption":
        for i, dx in enumerate((-34, -13, 10, 30, 44)):
            base = x + dx * facing
            peak = y - (72 if i in (2, 3) else 36) + (tick + i * 3) % 11
            draw.polygon(canvas, color, ((base - 12, y), (base - 10, peak + 23), (base + 4, peak), (base + 11, y)))
            draw.line(canvas, HOT, (base, y - 3), (base + 4, peak + 13), 2)
    elif effect == "water_whip":
        points = [(x + dx * facing, y + dy) for dx, dy in ((18, -27), (39, -40), (72, -45), (92, -43), (109, -33))]
        draw.lines(canvas, (38, 109, 153), False, points, 11)
        draw.lines(canvas, color, False, points, 6)
        draw.lines(canvas, RIPPLE, False, points[1:], 2)
        draw.circle(canvas, WHITE, points[-1], 4)
    elif effect == "geyser":
        for i in range(4):
            height = 36 + (tick + i * 4) % 14
            jet = x - 18 + i * 12
            draw.line(canvas, color, (jet - 5, y + 23), (jet, y - height), 4)
            draw.circle(canvas, RIPPLE, (jet, y - height - 8), 3, 1)
        draw.ellipse(canvas, RIPPLE, (x - 27, y + 13, 54, 18), 2)


class Effects:
    def __init__(self) -> None:
        self.bursts: list[tuple[int, Effect]] = []

    def record(self, tick: int, effects: tuple[Effect, ...]) -> None:
        self.bursts.extend((tick, effect) for effect in effects)
        del self.bursts[:-48]

    def draw(self, world: pygame.Surface, tick: int, alpha: float, lineup: tuple[Character, ...],
             particles: bool = True) -> None:
        self.bursts = [(start, event) for start, event in self.bursts if tick - start <= 18]
        for start, effect in self.bursts:
            if start > tick:
                continue  # An interpolating client may receive an event before it displays that tick.
            progress = min(1.0, (tick - start + alpha) / 18)
            if progress >= 1:
                continue
            character = lineup[effect.player]
            tint = character.color
            color = tuple(round(value * (1 - 0.64 * progress)) for value in tint)
            x, y = effect.x, effect.y
            if effect.kind == "ko":
                x = min(world.get_width() - 42, max(42, x))
                y = min(world.get_height() - 102, max(116, y))
            center = round(x), round(y)
            radius = round((8 + 28 * progress) * effect.strength)
            if effect.kind != "dodge":
                draw.circle(world, color, center, radius, 2)
            count = (11 if effect.kind in ("hit", "ko", "break") else 6) if particles else 0
            for index in range(count):
                angle = (index / count + start * 0.023) * tau
                distance = radius * (1.1 if index % 2 else 1.5)
                tip = (round(x + cos(angle) * distance), round(y + sin(angle) * distance))
                inner = (round(tip[0] - cos(angle) * (10 - 8 * progress)),
                         round(tip[1] - sin(angle) * (10 - 8 * progress)))
                if character.id == "water" and effect.kind not in ("dodge", "ko"):
                    draw.circle(world, RIPPLE if progress < 0.35 else color, tip, max(1, round(4 - 3 * progress)), 1)
                elif character.id == "fire" and effect.kind not in ("dodge", "ko"):
                    spark = HOT if progress < 0.33 else color
                    draw.line(world, spark, inner, (tip[0], tip[1] - round(progress * 9)), 2)
                else:
                    draw.line(world, WHITE if progress < 0.20 else color, inner, tip, 2)
