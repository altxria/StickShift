"""Render a fighter's special move reference from real frame data."""

import pygame

from characters.move_cards import MOVE_CARDS
from gameplay.items import AWAKENINGS
from rendering import ui

SLOTS = (("Neutral · Special", "neutral_special"), ("Side + Special", "side_special"),
         ("Up + Special", "up_special"), ("Down + Special", "down_special"))


def draw_move_card(surface, character, role, portrait):
    card = MOVE_CARDS[character.id]
    pygame.draw.rect(surface, ui.INK, (72, 191, 332, 434))
    pygame.draw.rect(surface, character.color, (72, 191, 332, 4))
    if portrait:
        surface.blit(portrait, portrait.get_rect(center=(238, 308)))
    ui.text(surface, character.name, (238, 401), size=46, style="b", color=ui.WHITE, align="midtop")
    ui.text(surface, role, (238, 451), size=24, color=character.color, align="midtop")
    ui.text(surface, "AWAKENING", (238, 526), size=17, style="b", color=ui.GOLD, align="midtop")
    ui.text(surface, AWAKENINGS[character.id], (238, 555), size=29, style="b", color=ui.WHITE, align="midtop")
    for i, ((command, slot), (name, detail)) in enumerate(zip(SLOTS, card.moves)):
        y = 231 + i * 67
        pygame.draw.rect(surface, ui.WASH, (430, y, 778, 61))
        ui.text(surface, command, (442, y + 10), size=16, style="b", color=ui.RUST)
        ui.text(surface, name, (590, y + 8), size=25, style="b")
        attack = character.attacks[slot]
        ui.text(surface, f"{attack.startup}f startup", (1195, y + 11), size=17, color=ui.MUTED, align="topright")
        ui.text(surface, detail, (590, y + 35), size=20, color=ui.MUTED, width=605)
    for i, (label, detail) in enumerate((("TRY THIS", card.follow_up), ("RECOVERY", card.recovery))):
        y = 517 + i * 49
        ui.text(surface, label, (431, y), size=17, style="b", color=ui.RUST)
        ui.text(surface, detail, (431, y + 19), size=21, width=776)
