"""Paint the Battlefield once; none of this art defines collision geometry."""

from random import Random

import pygame
from pygame import draw

from core.config import VIEW_SIZE
from stages.base import Platform, Stage


def _gradient() -> pygame.Surface:
    width, height = VIEW_SIZE
    surface = pygame.Surface(VIEW_SIZE).convert()
    stops = (
        (0, (10, 19, 35)), (220, (23, 43, 66)), (455, (53, 83, 100)), (719, (12, 25, 41)),
    )
    for (top, start), (bottom, end) in zip(stops, stops[1:]):
        for y in range(top, bottom + 1):
            fraction = (y - top) / (bottom - top)
            color = tuple(round(a + (b - a) * fraction) for a, b in zip(start, end))
            draw.line(surface, color, (0, y), (width - 1, y))
    return surface


def _sky(surface: pygame.Surface) -> None:
    rng = Random(84)
    for _ in range(92):
        x, y = rng.randrange(20, 1260), rng.randrange(108, 446)
        brightness = rng.randrange(42, 86)
        draw.circle(surface, (brightness, brightness + 16, brightness + 29), (x, y), rng.choice((1, 1, 1, 2)))

    atmosphere = pygame.Surface(VIEW_SIZE, pygame.SRCALPHA)
    center = (640, 321)
    for radius, alpha in ((209, 4), (161, 7), (114, 9)):
        draw.circle(atmosphere, (134, 198, 202, alpha), center, radius)
        surface.blit(atmosphere, (0, 0))
        atmosphere.fill((0, 0, 0, 0))
    moon = (144, 195, 203, 43)
    draw.circle(atmosphere, moon, center, 185, 1)
    draw.circle(atmosphere, (144, 195, 203, 56), center, 138, 1)
    draw.circle(atmosphere, (175, 214, 207, 21), center, 94)
    draw.circle(atmosphere, (175, 214, 207, 36), center, 94, 2)
    for x, y in ((455, 321), (825, 321), (640, 136), (640, 506)):
        draw.polygon(atmosphere, (151, 211, 215, 86), ((x, y - 6), (x + 6, y), (x, y + 6), (x - 6, y)), 1)
    surface.blit(atmosphere, (0, 0))


def _landscape(surface: pygame.Surface) -> None:
    ridges = (
        ((38, 64, 84), ((0, 424), (105, 347), (143, 374), (251, 286), (401, 421), (474, 388),
                         (596, 468), (709, 400), (793, 430), (922, 308), (969, 357), (1067, 281), (1280, 434))),
        ((28, 51, 71), ((0, 466), (144, 402), (214, 446), (325, 369), (453, 472), (519, 440),
                         (659, 514), (762, 445), (838, 466), (954, 377), (1096, 439), (1192, 390), (1280, 424))),
        ((20, 38, 55), ((0, 545), (102, 480), (181, 513), (283, 460), (420, 552), (535, 560),
                         (629, 519), (741, 571), (856, 522), (985, 477), (1094, 525), (1188, 463), (1280, 493))),
    )
    for color, points in ridges:
        draw.polygon(surface, color, (*points, (1280, 720), (0, 720)))

    fog = pygame.Surface(VIEW_SIZE, pygame.SRCALPHA)
    for x, y, length in ((-50, 338, 277), (156, 474, 300), (526, 389, 253),
                         (1011, 327, 319), (935, 474, 388), (-52, 585, 613), (631, 580, 698)):
        draw.ellipse(fog, (155, 211, 218, 15), (x, y, length, 24))
        draw.ellipse(fog, (155, 211, 218, 21), (x + 22, y + 7, length - 44, 9))
    surface.blit(fog, (0, 0))

    # Distant hanging ruins frame the actual platforms without competing with them.
    for x, y, width in ((72, 358, 106), (1114, 361, 99), (1234, 432, 59), (38, 449, 47)):
        draw.polygon(surface, (19, 38, 56), ((x, y), (x + width, y), (x + width - 13, y + 18),
                     (x + width // 2, y + 43), (x + 17, y + 19)))
        draw.line(surface, (62, 95, 111), (x + 2, y), (x + width - 2, y), 2)
        for column in (x + width // 4, x + width // 2):
            draw.rect(surface, (27, 48, 64), (column, y - 21, 8, 21))
            draw.rect(surface, (46, 77, 92), (column - 2, y - 24, 12, 3))


def _slab(surface: pygame.Surface, platform: Platform, main: bool = False) -> None:
    left, y, width, height = platform.x, platform.y, platform.width, platform.height
    right = platform.right
    center = left + width // 2
    depth = 108 if main else 45
    thickness = 20 if main else 10
    inset = 54 if main else 18

    draw.polygon(surface, (12, 24, 37), ((left - 5, y), (right + 5, y), (right - 4, y + thickness),
                 (right - inset, y + height), (center + width // 4, y + depth - 17), (center + 30, y + depth),
                 (left + inset, y + height), (left + 4, y + thickness)))
    draw.polygon(surface, (26, 44, 57), ((left + 9, y + thickness), (center + width // 8, y + thickness),
                 (center + 30, y + depth - 7), (left + inset, y + height - 5)))
    draw.polygon(surface, (20, 34, 50), ((right - 9, y + thickness), (right - inset, y + height - 4),
                 (center + width // 4, y + depth - 23), (center + width // 5, y + thickness)))

    draw.polygon(surface, (49, 73, 84), ((left, y), (right, y), (right - 10, y + thickness), (left + 10, y + thickness)))
    draw.line(surface, (120, 176, 182), (left, y), (right, y), 3)
    draw.line(surface, (71, 113, 128), (left + 4, y + 5), (right - 4, y + 5), 1)
    draw.line(surface, (17, 33, 47), (left + 10, y + thickness), (right - 10, y + thickness), 2)
    for x in range(left + 27, right - 12, 48 if main else 35):
        draw.line(surface, (28, 49, 63), (x, y + 6), (x + 4, y + thickness - 1), 2)
        draw.line(surface, (57, 83, 95), (x + 2, y + 6), (x + 6, y + thickness - 1), 1)

    for x in (left + inset, center, right - inset):
        badge_y = y + thickness + (17 if main else 8)
        radius = 9 if main else 4
        diamond = ((x, badge_y - radius), (x + radius, badge_y), (x, badge_y + radius), (x - radius, badge_y))
        draw.polygon(surface, (24, 48, 63), diamond)
        draw.polygon(surface, (97, 160, 163), diamond, 1)
        draw.circle(surface, (167, 214, 202), (x, badge_y), 2 if main else 1)

    if main:
        for offset in (-1, 1):
            x = center + offset * 145
            draw.lines(surface, (52, 101, 113), False,
                       ((x - 92, y + 40), (x - 30, y + 40), (x - 12, y + 56), (x + 77, y + 56)), 2)


def paint_battlefield(stage: Stage) -> pygame.Surface:
    surface = _gradient()
    _sky(surface)
    _landscape(surface)
    for platform in stage.floating:
        _slab(surface, platform)
    _slab(surface, stage.main, main=True)
    return surface
