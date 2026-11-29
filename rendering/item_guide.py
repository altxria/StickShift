"""The in-game reference for item actions, rarity, and Awakening names."""

import pygame

from characters import ROSTER
from core.config import SIMULATION_HZ
from gameplay.item_rules import ITEMS
from gameplay.items import AWAKENINGS
from rendering import ui
from rendering.item_icons import RARITY, item_icon

RARITY_NAMES = ("Common", "Uncommon", "Rare", "Epic", "Legendary")
ACTIONS = {"buff": "ON PICKUP", "throw": "THROW", "use": "USE", "weapon": "NORMAL ATTACK", "break": "HIT TO BREAK"}
GUIDE = {
    "Artifacts": {
        "inferno": "Explodes on impact, launching nearby fighters.",
        "glacial": "Freezes on a hit. A follow-up attack breaks the ice.",
        "storm": "Marks the nearest opponent for a delayed strike.",
        "gravity_stone": "Creates a field that pulls nearby fighters in.",
        "wind": "Adds a midair jump and improves air control.",
        "terra": "Makes you heavier and harder to launch.",
    },
    "Weapons": {
        "blade": "Replaces normals with a long elemental slash.",
        "hammer": "Slow to swing, but launches fighters hard.",
        "staff": "Fires a ranged shot with each normal attack.",
        "boomerang": "Can hit on both the outward and return trip.",
        "gauntlet": "Pulls foes toward you; can tether to a ledge in midair.",
        "vortex": "Throws a bomb that pulls fighters in, then blasts out.",
    },
    "Power-ups": {
        "lotus": "Removes up to 30 points of damage.",
        "energy": "Speeds up movement and attack startup/recovery.",
        "spirit": "Absorbs one hit before it fades.",
        "phantom": "Makes your fighter partially transparent.",
        "giant": "Increases size, weight, and melee reach.",
        "mini": "Makes you smaller, lighter, and faster.",
        "phoenix": "Saves one stock and returns you to the stage.",
        "hourglass": "Slows opponents within range when used.",
        "mirror": "Reflects incoming projectiles back into play.",
        "clone": "Leaves a temporary look-alike on the stage.",
        "spring": "Increases jump height.",
        "berserker": "Increases damage both dealt and taken.",
    },
    "Chaos": {
        "swap": "Trades places with the nearest available opponent.",
        "portals": "Places two linked portals on the arena.",
        "reverse": "Reverses the target's left and right controls.",
        "invert": "Temporarily pulls every fighter upward.",
        "black_hole": "Pulls in fighters and shots, then bursts.",
        "roulette": "Rolls a random benefit or drawback.",
        "crate": "Break it to spill two random pickups.",
        "meteor": "Marks the impact point for a delayed meteor.",
        "decoy": "Looks like a Healing Lotus. Explodes on pickup.",
        "seed": "Grows a temporary one-way platform on impact.",
        "scramble": "Temporarily changes each fighter's specials.",
        "time_bomb": "Pass it by throwing it. The fuse carries over.",
    },
    "Shift Orb": {"shift": "Land the last of four hits to earn an Elemental Awakening."},
}


def draw_guide(surface, category):
    if category == "Shift Orb":
        draw_shift_guide(surface)
        return
    tips = {
        "Artifacts": "Press Item to collect. Throw or use held artifacts with Item again.",
        "Weapons": "Weapons replace normal attacks while held. Your specials stay the same.",
        "Power-ups": "Most effects start on pickup. The Hourglass is held until you use it.",
        "Chaos": "Some items activate on pickup, while others must be thrown, used, or broken.",
    }
    ui.text(surface, tips[category], (72, 239), size=22, color=ui.MUTED)
    pygame.draw.line(surface, ui.RULE, (72, 265), (1208, 265))
    for index, (key, description) in enumerate(GUIDE[category].items()):
        x = 72 + index % 2 * 576
        y = 279 + index // 2 * 59
        item = ITEMS[key]
        pygame.draw.rect(surface, ui.WASH, (x, y, 560, 54))
        surface.blit(item_icon(key, 46), (x + 5, y + 4))
        ui.text(surface, item.name, (x + 61, y + 6), size=25, style="b", width=320)
        detail = ""
        if item.kind == "weapon":
            detail = f" · {item.charges}×"
        elif item.ticks:
            detail = f" · {round(item.ticks / SIMULATION_HZ, 1):g}s"
        action = f"{ACTIONS[item.kind]}{detail}"
        badge = ui.lettering(RARITY_NAMES[item.rarity], 15, RARITY[item.rarity], "b")
        bounds = badge.get_rect(topright=(x + 545, y + 9))
        pygame.draw.rect(surface, ui.INK, bounds.inflate(10, 5))
        surface.blit(badge, bounds)
        ui.text(surface, description, (x + 61, y + 34), size=19, color=ui.MUTED, width=356)
        ui.text(surface, action, (x + 551, y + 35), size=14, style="b", color=ui.MUTED, align="topright")


def draw_shift_guide(surface):
    pygame.draw.rect(surface, ui.INK, (72, 245, 387, 380))
    surface.blit(item_icon("shift", 108), (212, 267))
    ui.text(surface, "SHIFT ORB", (265, 394), size=37, style="b", color=ui.WHITE, align="midtop")
    ui.text(surface, "LEGENDARY DROP", (265, 436), size=18, style="b", color=ui.GOLD, align="midtop")
    pygame.draw.line(surface, ui.MUTED, (96, 474), (435, 474))
    for i, message in enumerate(("Hit the floating orb four times.", "The last hit earns the charge.",
                                 "Use Awakening while you have it.", "An unused charge is lost on a KO.")):
        ui.text(surface, message, (265, 492 + i * 27), size=22, color=ui.WHITE, align="midtop")
    ui.text(surface, "ELEMENTAL AWAKENINGS", (491, 249), size=19, color=ui.MUTED, style="b")
    pygame.draw.line(surface, ui.RULE, (491, 275), (1208, 275))
    for i, character in enumerate(ROSTER.values()):
        x, y = 491 + (i % 2) * 364, 291 + (i // 2) * 64
        pygame.draw.rect(surface, ui.WASH, (x, y, 353, 54))
        pygame.draw.rect(surface, ui.INK, (x, y, 6, 54))
        pygame.draw.rect(surface, character.color, (x + 1, y + 2, 4, 50))
        ui.text(surface, character.name.upper(), (x + 17, y + 8), size=15, color=ui.MUTED, style="b")
        ui.text(surface, AWAKENINGS[character.id], (x + 17, y + 26), size=25, style="b")
