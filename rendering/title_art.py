"""Dress the menus with two treatments of the playable Battlefield."""

import pygame
from pygame import draw

from characters import ROSTER
from core.config import VIEW_SIZE
from rendering import ui
from rendering.stage_art import paint_stage
from stages.battlefield import BATTLEFIELD


def paint_title(assets=None) -> pygame.Surface:
    width, height = VIEW_SIZE
    title = pygame.Surface(VIEW_SIZE)
    offset = 205
    title.fill(ui.INK)
    title.blit(paint_stage(BATTLEFIELD), (offset, 0))
    if assets:
        ledge = BATTLEFIELD.floating[1]
        for fighter, x, y, flip in (("fire", 615, BATTLEFIELD.main.y, False),
                                    ("water", ledge.x + ledge.width // 2, ledge.y, True)):
            sprite = assets.portrait(ROSTER[fighter], 112)
            if flip:
                sprite = pygame.transform.flip(sprite, True, False)
            x += offset
            draw.ellipse(title, (20, 38, 50), (x - 24, y + 2, 48, 7))
            title.blit(sprite, sprite.get_rect(midbottom=(x, y + 4)))

    # Keep the arena full bleed, but put the controls on a quiet part of the image.
    fade = 790
    shade = pygame.Surface((fade, height), pygame.SRCALPHA)
    for x in range(fade):
        t = max(0, (x - offset) / (fade - offset))
        alpha = round(255 * (1 - t * t * (3 - 2 * t)))
        draw.line(shade, (*ui.INK, alpha), (x, 0), (x, height - 1))
    title.blit(shade, (0, 0))
    return title


def paint_menu() -> pygame.Surface:
    # Wide tables and forms use the same scene without fighters or bright detail behind type.
    backdrop = paint_title()
    width, height = VIEW_SIZE
    shade = pygame.Surface(VIEW_SIZE, pygame.SRCALPHA)
    for y in range(height):
        depth = min(1, max(0, (y - 190) / 290))
        draw.line(shade, (*ui.INK, 160 + round(52 * depth)), (0, y), (width - 1, y))
    backdrop.blit(shade, (0, 0))
    return backdrop
