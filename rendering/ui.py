"""Shared arcade palette and small drawing primitives for the game's UI."""

from functools import lru_cache

import pygame
from pygame import draw

PAPER = (243, 236, 219)
WHITE = (255, 249, 234)
INK = (29, 29, 29)
DARK = (37, 36, 34)
MUTED = (99, 90, 78)
RULE = (195, 181, 160)
WASH = (232, 221, 200)
RUST = (175, 49, 28)
GOLD = (255, 197, 119)
GREEN = (51, 100, 67)


@lru_cache(maxsize=32)
def font(size, style=""):
    typeface = pygame.font.Font(None, size)
    typeface.set_bold("b" in style)
    typeface.set_italic("i" in style)
    return typeface


@lru_cache(maxsize=512)
def lettering(value, size, color, style="", width=0):
    typeface = font(size, style)
    if width and typeface.size(value)[0] > width:
        while value and typeface.size(value + "…")[0] > width:
            value = value[:-1]
        value += "…"
    return typeface.render(value, True, color)


def clear_text_cache():
    """Release fonts before pygame shuts down or restarts."""
    lettering.cache_clear()
    font.cache_clear()


def text(surface, value, pos, *, size=26, color=INK, style="", align="topleft", width=0):
    image = lettering(value, size, color, style, width)
    surface.blit(image, image.get_rect(**{align: pos}))


def button(surface, rect, label, *, primary=False, active=True, focus=False, hover=False):
    if not active:
        fill, color = WASH, MUTED
    elif primary:
        fill, color = (RUST if hover or focus else INK), WHITE
    else:
        fill, color = (WHITE if hover or focus else PAPER), INK
    draw.rect(surface, fill, rect)
    draw.rect(surface, RUST if focus else (INK if active else RULE), rect, 2 if focus else 1)
    if focus:
        draw.line(surface, GOLD if primary else RUST, rect.topleft, (rect.x, rect.bottom - 1), 4)
    text(surface, label, rect.center, size=22, color=color, style="b" if primary else "",
         align="center", width=rect.width - 16)


def element_tile(surface, bounds, color, portrait=None):
    """Keep pale and dark elements legible on every screen."""
    draw.rect(surface, DARK, bounds)
    pygame.draw.line(surface, color, (bounds.left, bounds.bottom - 2), (bounds.right - 1, bounds.bottom - 2), 3)
    if portrait:
        surface.blit(portrait, portrait.get_rect(center=(bounds.centerx, bounds.centery - 2)))
    else:
        x, y = bounds.center
        pygame.draw.polygon(surface, color, ((x, y - 9), (x + 8, y), (x, y + 9), (x - 8, y)), 2)
