"""Shared arcade palette and small drawing primitives for the game's UI."""

from functools import lru_cache

import pygame
from pygame import draw

INK = (9, 16, 29)
PANEL = (16, 29, 45)
WHITE = (255, 249, 234)
MUTED = (182, 195, 205)
DISABLED = (117, 135, 150)
RULE = (53, 74, 93)
GOLD = (255, 197, 119)
GREEN = (147, 229, 175)
ALERT = (255, 154, 143)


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


def text(surface, value, pos, *, size=26, color=WHITE, style="", align="topleft", width=0):
    image = lettering(value, size, color, style, width)
    surface.blit(image, image.get_rect(**{align: pos}))


def rule(surface, x, y, width, color=RULE, *, weight=1):
    draw.line(surface, color, (x, y), (x + width - 1, y), weight)


def scrim(size, opacity=205):
    surface = pygame.Surface(size, pygame.SRCALPHA)
    surface.fill((*INK, opacity))
    return surface


def pointer(surface, x, y, color=GOLD):
    draw.polygon(surface, color, ((x, y - 6), (x + 9, y), (x, y + 6)))


def button(surface, rect, label, *, primary=False, active=True, focus=False, hover=False, leading=False, icon=None):
    """A flat text action; keep its full hit area and mark focus separately from selection."""
    color = DISABLED if not active else GOLD if primary or focus or hover else WHITE
    inset = 54 if icon else 20 if leading else 8
    size = 32 if label in ("‹", "›", "+", "−") else 23
    image = lettering(label, size, color, "b" if primary else "", max(1, rect.width - inset - 8))
    bounds = image.get_rect(midleft=(rect.x + inset, rect.centery)) if leading or icon else image.get_rect(center=rect.center)
    if icon:
        surface.blit(icon, icon.get_rect(midleft=(rect.x + 13, rect.centery)))
    surface.blit(image, bounds)
    if active and focus and not icon and bounds.x - rect.x >= 18:
        pointer(surface, bounds.x - 16, rect.centery)
    if active and (focus or hover or primary):
        rule(surface, bounds.x, min(rect.bottom - 3, bounds.bottom + 4), bounds.width, GOLD, weight=2 if focus else 1)


def keycap(surface, value, x, y, *, strong=False):
    """Draw a compact physical-key hint. Return the next free horizontal position."""
    arrows = {"←": (-1, 0), "→": (1, 0), "↑": (0, -1), "↓": (0, 1)}
    width = 33 if value in arrows else max(33, font(20, "b").size(value)[0] + 16)
    rect = pygame.Rect(x, y, width, 30)
    draw.rect(surface, PANEL, rect, border_radius=3)
    draw.rect(surface, GOLD if strong else RULE, rect, 1, border_radius=3)
    foreground = GOLD if strong else WHITE
    if value in arrows:
        dx, dy = arrows[value]
        cx, cy = rect.center
        tip = (cx + dx * 6, cy + dy * 6)
        draw.line(surface, foreground, (cx - dx * 7, cy - dy * 7), tip, 2)
        for side in (-1, 1):
            draw.line(surface, foreground, tip, (cx + dx - side * dy * 5, cy + dy + side * dx * 5), 2)
    else:
        text(surface, value, rect.center, size=20, color=foreground, style="b", align="center")
    return rect.right + 7


def element_tile(surface, bounds, color, portrait=None):
    """Keep pale and dark elements legible on every screen."""
    pygame.draw.line(surface, color, (bounds.left, bounds.bottom - 2), (bounds.right - 1, bounds.bottom - 2), 3)
    if portrait:
        surface.blit(portrait, portrait.get_rect(center=(bounds.centerx, bounds.centery - 2)))
    else:
        x, y = bounds.center
        pygame.draw.polygon(surface, color, ((x, y - 9), (x + 8, y), (x, y + 9), (x - 8, y)), 2)
