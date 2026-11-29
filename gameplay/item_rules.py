"""The item catalog and spawn settings shared by the lobby and simulation."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Item:
    name: str
    rarity: int
    kind: str
    ticks: int = 0
    charges: int = 0


ITEMS = {
    "inferno": Item("Inferno Orb", 1, "throw"),
    "glacial": Item("Glacial Crystal", 1, "throw"),
    "storm": Item("Storm Core", 1, "use"),
    "gravity_stone": Item("Gravity Stone", 1, "throw"),
    "wind": Item("Wind Feather", 1, "buff", 600),
    "terra": Item("Terra Heart", 1, "buff", 600),
    "blade": Item("Elemental Blade", 1, "weapon", 720, 6),
    "hammer": Item("Titan Hammer", 1, "weapon", 720, 3),
    "staff": Item("Arcane Staff", 1, "weapon", 720, 5),
    "boomerang": Item("Boomerang", 1, "weapon", 720, 4),
    "gauntlet": Item("Grappling Gauntlet", 1, "weapon", 720, 4),
    "vortex": Item("Vortex Bomb", 1, "weapon", 720, 1),
    "lotus": Item("Healing Lotus", 0, "buff"),
    "energy": Item("Energy Drink", 0, "buff", 600),
    "spirit": Item("Spirit Shield", 2, "buff", 720),
    "phantom": Item("Phantom Cloak", 2, "buff", 480),
    "giant": Item("Giant Mushroom", 2, "buff", 720),
    "mini": Item("Mini Mushroom", 0, "buff", 720),
    "phoenix": Item("Phoenix Feather", 3, "buff", 1500),
    "hourglass": Item("Hourglass", 2, "use", 240),
    "mirror": Item("Mirror Charm", 2, "buff", 480),
    "clone": Item("Shadow Clone", 2, "buff", 360),
    "spring": Item("Spring Boots", 0, "buff", 600),
    "berserker": Item("Berserker Rune", 2, "buff", 600),
    "swap": Item("Position Shifter", 2, "use"),
    "portals": Item("Portal Cube", 2, "use", 420),
    "reverse": Item("Reverse Rune", 2, "use", 300),
    "invert": Item("Gravity Switch", 2, "use", 160),
    "black_hole": Item("Pocket Black Hole", 3, "throw"),
    "roulette": Item("Elemental Roulette", 0, "buff"),
    "crate": Item("Mystery Crate", 0, "break"),
    "meteor": Item("Meteor Beacon", 2, "throw"),
    "decoy": Item("Decoy Orb", 0, "buff"),
    "seed": Item("Platform Seed", 0, "throw"),
    "scramble": Item("Element Scrambler", 2, "use", 420),
    "time_bomb": Item("Time Bomb", 0, "throw"),
    "shift": Item("Shift Orb", 4, "break"),
}

RARITY_WEIGHTS = (50, 30, 15, 4, 1)
RARITY_POOLS = tuple(tuple(key for key, item in ITEMS.items() if item.rarity == tier) for tier in range(5))
ITEM_INTERVALS = {"off": (0, 0), "low": (20, 30), "normal": (10, 15), "high": (5, 8), "chaos": (2, 4)}
ITEM_SETS = {
    "all": ("All items", tuple(ITEMS)),
    "artifacts": ("Artifacts Only", ("inferno", "glacial", "storm", "gravity_stone", "wind", "terra")),
    "weapons": ("Weapons Only", tuple(key for key, item in ITEMS.items() if item.kind == "weapon")),
    "shift": ("Shift Showdown", ("shift",)),
}


def valid_weights(values):
    return (isinstance(values, (list, tuple)) and len(values) == 5
            and all(type(value) is int and 0 <= value <= 100 for value in values) and sum(values) == 100)
