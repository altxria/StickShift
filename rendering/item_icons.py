"""Hand-drawn item pictograms on a shared 64 px grid, scaled and cached on demand."""

from functools import lru_cache
from math import cos, sin, tau

import pygame
from pygame import draw

from gameplay.item_rules import ITEMS

RARITY = ((183, 238, 174), (126, 203, 255), (225, 172, 255), (255, 164, 108), (255, 221, 122))
BOARD = (29, 29, 30)
WHITE = (255, 247, 225)
FIRE = (255, 115, 71)
SUN = (255, 212, 113)
ICE = (132, 220, 255)
BLUE = (82, 140, 226)
MINT = (139, 231, 178)
GREEN = (75, 153, 109)
LILAC = (196, 152, 255)
PURPLE = (132, 91, 209)
PINK = (249, 145, 174)
SILVER = (201, 211, 217)
SLATE = (105, 125, 150)
WOOD = (197, 130, 86)


def _symbol(surface, kind):
    """All glyphs stay inside the badge. Use broad fills for HUD-size silhouettes."""
    def poly(color, *points):
        draw.polygon(surface, color, points)

    def line(color, *points, width=4):
        draw.lines(surface, color, False, points, width)

    def dot(color, x, y, radius):
        draw.circle(surface, color, (x, y), radius)

    def oval(color, x, y, w, h, width=0):
        draw.ellipse(surface, color, (x, y, w, h), width)

    def rect(color, x, y, w, h, radius=0):
        draw.rect(surface, color, (x, y, w, h), border_radius=radius)

    def bolt(color, x, y):
        poly(color, (x - 11, y + 3), (x + 1, y - 15), (x + 9, y - 15),
             (x + 3, y - 3), (x + 12, y - 3), (x - 4, y + 16), (x - 1, y + 3))

    def feather(color, tip):
        poly(color, (14, 47), (17, 29), (29, 17), (50, 12), (47, 29), (39, 39), (23, 45))
        poly(tip, (17, 43), (22, 27), (35, 17), (50, 12), (37, 28))
        line(WHITE, (15, 50), (36, 26), width=3)

    def diamond(color, x, y, w, h):
        poly(color, (x, y - h), (x + w, y), (x, y + h), (x - w, y))

    if kind == "inferno":
        poly(FIRE, (32, 12), (36, 25), (41, 19), (49, 34), (48, 43), (41, 51), (24, 51), (16, 42), (16, 31), (23, 34))
        poly(SUN, (32, 29), (41, 42), (38, 49), (27, 49), (24, 42))
        dot(WHITE, 33, 43, 4)
    elif kind == "glacial":
        poly(ICE, (30, 10), (47, 24), (43, 42), (28, 53), (16, 38), (18, 23))
        poly(BLUE, (31, 33), (47, 24), (43, 42), (28, 53))
        poly(WHITE, (30, 10), (31, 33), (18, 23))
    elif kind == "storm":
        poly(SLATE, (21, 15), (44, 15), (52, 32), (43, 49), (21, 49), (12, 32))
        bolt(SUN, 32, 31)
    elif kind == "gravity_stone":
        poly(SLATE, (24, 22), (36, 15), (46, 25), (44, 43), (27, 48), (18, 37))
        poly(SILVER, (24, 22), (36, 15), (40, 32), (25, 39))
        draw.arc(surface, LILAC, (12, 25, 40, 24), 1.05, 3.85, 4)
        draw.arc(surface, LILAC, (12, 20, 40, 25), 4.05, 6.88, 4)
    elif kind == "wind":
        feather(ICE, MINT)
    elif kind == "terra":
        poly(GREEN, (13, 28), (17, 18), (26, 17), (32, 24), (38, 17), (47, 18), (51, 28), (32, 51))
        poly(MINT, (13, 28), (17, 18), (25, 17), (32, 24), (31, 41))
        line(WHITE, (19, 31), (25, 28), (30, 33), (37, 29), (45, 31), width=3)
    elif kind == "blade":
        poly(ICE, (22, 35), (42, 14), (51, 12), (49, 23), (30, 43))
        line(WHITE, (27, 36), (47, 16), width=3)
        line(SUN, (18, 34), (31, 47), width=5)
        line(WOOD, (22, 42), (15, 50), width=6)
    elif kind == "hammer":
        line(WOOD, (32, 26), (32, 51), width=8)
        rect(SLATE, 12, 15, 40, 20, 3)
        rect(SILVER, 12, 15, 40, 8, 2)
        rect(SUN, 15, 16, 5, 18)
        rect(SUN, 44, 16, 5, 18)
    elif kind == "staff":
        line(WOOD, (18, 51), (37, 26), width=6)
        draw.circle(surface, SUN, (38, 23), 12, 4)
        diamond(LILAC, 38, 23, 6, 9)
        dot(WHITE, 45, 14, 3)
    elif kind == "boomerang":
        poly(WOOD, (12, 44), (22, 30), (40, 17), (51, 16), (48, 25), (31, 34), (21, 49), (15, 50))
        poly(SUN, (38, 18), (51, 16), (48, 25), (41, 29))
        poly(WHITE, (12, 44), (17, 37), (24, 44), (21, 49), (15, 50))
    elif kind == "gauntlet":
        poly(SLATE, (17, 30), (23, 21), (26, 29), (31, 14), (38, 16), (39, 21), (47, 19), (50, 28), (44, 42), (37, 48), (20, 45))
        poly(SILVER, (22, 35), (28, 29), (32, 19), (42, 23), (47, 26), (41, 36), (33, 41))
        line(ICE, (18, 45), (34, 50), width=5)
        dot(WHITE, 38, 30, 4)
    elif kind == "vortex":
        dot(PURPLE, 31, 35, 16)
        line(SUN, (34, 20), (41, 13), (47, 15), width=4)
        draw.arc(surface, WHITE, (20, 25, 24, 22), 0.12, 4.95, 4)
        dot(PINK, 32, 36, 4)
    elif kind == "lotus":
        poly(GREEN, (18, 43), (46, 43), (39, 50), (25, 50))
        poly(PINK, (32, 44), (18, 42), (12, 28), (23, 30), (32, 17), (41, 30), (52, 28), (46, 42))
        poly(WHITE, (32, 16), (39, 33), (32, 44), (25, 33))
    elif kind == "energy":
        rect(ICE, 20, 15, 24, 36, 4)
        rect(BLUE, 20, 21, 24, 24)
        line(SILVER, (23, 16), (41, 16), width=4)
        poly(SUN, (33, 23), (25, 34), (32, 34), (30, 44), (40, 31), (33, 31))
    elif kind == "spirit":
        poly(ICE, (14, 20), (32, 13), (50, 20), (47, 38), (32, 51), (17, 38))
        poly(BLUE, (20, 23), (32, 18), (44, 23), (41, 36), (32, 44), (23, 36))
        diamond(WHITE, 32, 30, 7, 10)
    elif kind == "phantom":
        poly(LILAC, (12, 49), (19, 34), (20, 24), (32, 13), (44, 24), (45, 35), (52, 50), (36, 47), (30, 51), (23, 46))
        poly(BOARD, (24, 29), (32, 21), (40, 29), (36, 36), (28, 36))
        line(WHITE, (28, 30), (36, 30), width=3)
    elif kind in ("giant", "mini"):
        large = kind == "giant"
        x, y, w, h = (12, 14, 40, 25) if large else (18, 23, 28, 17)
        rect(SILVER, 26, 32, 12, 18, 4)
        oval(FIRE if large else MINT, x, y, w, h)
        dot(WHITE, 31, y + 7, 4 if large else 3)
        dot(WHITE, x + 8, y + 15 if large else y + 11, 3)
        if large:
            dot(WHITE, 43, 28, 3)
        else:
            line(SUN, (28, 14), (32, 18), (36, 14), width=3)
    elif kind == "phoenix":
        feather(FIRE, SUN)
        diamond(SUN, 45, 42, 4, 6)
    elif kind == "hourglass":
        poly(SILVER, (20, 17), (44, 17), (42, 25), (35, 32), (42, 40), (44, 47), (20, 47), (22, 40), (29, 32), (22, 25))
        poly(SUN, (25, 22), (39, 22), (32, 30))
        poly(SUN, (25, 43), (32, 36), (39, 43))
        line(WOOD, (18, 16), (46, 16), width=4)
        line(WOOD, (18, 48), (46, 48), width=4)
    elif kind == "mirror":
        oval(SUN, 18, 11, 30, 37)
        oval(ICE, 23, 16, 20, 27)
        line(WOOD, (27, 45), (22, 52), width=5)
        line(WHITE, (27, 30), (36, 20), width=4)
    elif kind == "clone":
        dot(PURPLE, 42, 23, 7)
        oval(PURPLE, 34, 32, 16, 14)
        dot(LILAC, 26, 26, 9)
        oval(LILAC, 13, 35, 26, 14)
        line(WHITE, (22, 25), (30, 25), width=3)
    elif kind == "spring":
        poly(SILVER, (20, 15), (36, 15), (36, 24), (47, 25), (50, 30), (49, 34), (18, 34))
        line(MINT, (23, 36), (41, 39), (24, 43), (41, 47), (23, 50), width=4)
    elif kind == "berserker":
        poly(FIRE, (14, 20), (32, 13), (50, 20), (45, 44), (32, 51), (19, 44))
        line(WHITE, (24, 39), (24, 25), (32, 34), (40, 25), (40, 39), width=4)
    elif kind == "swap":
        poly(ICE, (15, 20), (38, 20), (38, 14), (51, 24), (38, 34), (38, 28), (15, 28))
        poly(PINK, (49, 37), (26, 37), (26, 31), (13, 41), (26, 51), (26, 45), (49, 45))
    elif kind == "portals":
        poly(SLATE, (12, 20), (32, 11), (52, 20), (52, 44), (32, 53), (12, 44))
        poly(LILAC, (12, 20), (32, 27), (32, 53), (12, 44))
        poly(SILVER, (12, 20), (32, 11), (52, 20), (32, 27))
        oval(BOARD, 17, 27, 10, 16)
        oval(ICE, 37, 27, 10, 16, 2)
    elif kind == "reverse":
        poly(LILAC, (12, 34), (24, 19), (24, 27), (42, 27), (42, 22), (49, 22), (49, 35), (24, 35), (24, 45))
        line(WHITE, (28, 43), (44, 43), width=3)
    elif kind == "invert":
        poly(MINT, (15, 28), (27, 15), (39, 28), (31, 28), (31, 42), (23, 42), (23, 28))
        poly(LILAC, (34, 37), (39, 37), (39, 23), (47, 23), (47, 37), (53, 37), (43, 49))
    elif kind == "black_hole":
        oval(PURPLE, 12, 18, 40, 30)
        oval(PINK, 13, 25, 38, 14, 3)
        dot(BOARD, 32, 32, 12)
        draw.arc(surface, WHITE, (11, 17, 43, 32), 3.25, 5.98, 3)
    elif kind == "roulette":
        for i, color in enumerate((FIRE, SUN, MINT, ICE, LILAC, PINK)):
            start = i * tau / 6
            points = [(32 + round(cos(a) * 18), 32 + round(sin(a) * 18)) for a in (start, start + tau / 12, start + tau / 6)]
            poly(color, (32, 32), *points)
        dot(BOARD, 32, 32, 6)
        dot(WHITE, 32, 32, 3)
    elif kind == "crate":
        rect(WOOD, 14, 16, 36, 34, 3)
        draw.rect(surface, SUN, (14, 16, 36, 34), 4, border_radius=3)
        line(BOARD, (28, 27), (30, 24), (36, 24), (39, 28), (32, 33), (32, 36), width=4)
        dot(BOARD, 32, 43, 2)
    elif kind == "meteor":
        poly(FIRE, (14, 15), (31, 20), (45, 25), (50, 36), (44, 46), (39, 50), (27, 47), (22, 38))
        poly(SUN, (16, 16), (39, 27), (31, 33))
        poly(SLATE, (27, 36), (34, 28), (44, 31), (49, 39), (42, 48), (31, 45))
        dot(SILVER, 39, 36, 4)
    elif kind == "decoy":
        dot(PINK, 32, 34, 16)
        line(FIRE, (34, 19), (41, 12), (49, 15), width=4)
        poly(BOARD, (23, 32), (29, 34), (32, 29), (35, 34), (41, 32), (37, 42), (27, 42))
    elif kind == "seed":
        line(WOOD, (14, 47), (50, 47), width=5)
        line(GREEN, (32, 44), (32, 29), width=4)
        poly(MINT, (31, 35), (20, 32), (14, 21), (26, 23), (32, 29), (37, 20), (50, 17), (46, 29), (37, 34))
    elif kind == "scramble":
        diamond(FIRE, 31, 23, 11, 11)
        diamond(ICE, 22, 39, 10, 11)
        diamond(MINT, 42, 38, 10, 11)
        diamond(WHITE, 31, 32, 5, 5)
    elif kind == "time_bomb":
        dot(FIRE, 32, 34, 16)
        rect(WOOD, 26, 13, 12, 9, 2)
        dot(WHITE, 32, 34, 11)
        line(BOARD, (32, 26), (32, 35), (38, 38), width=3)
    elif kind == "shift":
        draw.circle(surface, SUN, (32, 32), 18, 3)
        diamond(SUN, 32, 32, 13, 14)
        poly(BOARD, (35, 22), (37, 27), (31, 34), (36, 35), (28, 43), (26, 37), (31, 30), (27, 29))
        dot(WHITE, 46, 20, 3)
        dot(WHITE, 17, 43, 3)
    else:
        # Cosmetic payloads without a pickup (Metal's mine and Nature's seed).
        diamond(SUN if kind == "mine" else MINT, 32, 32, 14, 15)
        dot(BOARD, 32, 32, 5)


@lru_cache(maxsize=64)
def _badge(kind):
    surface = pygame.Surface((64, 64), pygame.SRCALPHA)
    rarity = ITEMS[kind].rarity if kind in ITEMS else 1
    draw.circle(surface, (15, 14, 14), (32, 33), 31)
    draw.circle(surface, BOARD, (32, 32), 29)
    draw.circle(surface, RARITY[rarity], (32, 32), 29, 2 if rarity < 4 else 3)
    _symbol(surface, kind)
    return surface


@lru_cache(maxsize=256)
def item_icon(kind: str, diameter: int) -> pygame.Surface:
    """Return a shared read-only icon surface for a specific context and size."""
    return pygame.transform.smoothscale(_badge(kind), (diameter, diameter))


def pickup_icon(surface, point, kind, size=15):
    icon = item_icon(kind, max(1, size * 2 + 2))
    surface.blit(icon, icon.get_rect(center=point))
