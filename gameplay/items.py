"""Authoritative pickups, arena effects and Elemental Awakenings (no Pygame)."""

from dataclasses import dataclass, field, replace
from math import hypot, sin
from random import Random
from typing import TYPE_CHECKING

from controls.state import Button, InputState
from gameplay.attacks import Action, Attack, Burst, ProjectileSpec, Strike
from gameplay.hitboxes import Box, sweep_time
from gameplay.item_rules import ITEM_INTERVALS, ITEM_SETS, ITEMS, RARITY_POOLS
from gameplay.projectiles import Projectile
from stages.base import Platform

if TYPE_CHECKING:
    from gameplay.combat import AwakeningCast


AWAKENINGS = {
    "fire": "Supernova", "water": "Leviathan", "earth": "Cataclysm", "air": "Maelstrom",
    "lightning": "Thunder God", "ice": "Absolute Zero", "metal": "Railstorm", "nature": "Wild Growth",
    "shadow": "Eclipse", "light": "Daybreak",
}
AWAKENING_HITS = {
    "fire": Strike(46, 18, 1.62, 44, 22, 12),
    "water": Strike(38, 17.5, 1.50, 21, 21, 10),
    "earth": Strike(45, 17, 1.60, 77, 24, 12),
    "air": Strike(36, 17.5, 1.43, 67, 22, 10),
    "lightning": Strike(41, 18, 1.55, 69, 22, 11),
    "ice": Strike(32, 11, 1.16, 42, 18, 10, frost_ticks=66, freeze_ticks=48),
    "metal": Strike(44, 19, 1.62, 24, 22, 11),
    "nature": Strike(36, 14, 1.42, 72, 24, 10, frost_ticks=110),
    "shadow": Strike(40, 16.5, 1.54, 48, 22, 11),
    "light": Strike(42, 17.8, 1.63, 32, 22, 11),
}
BURST = Strike(16, 12, 1.48, 45, 16, 6)
PELLET = Strike(7, 6, 0.8, 35, 7, 3)
THROWN = Strike(4, 4, 0.6, 36, 6, 3)
MAX_PICKUPS = 8
MAX_AREAS = 24

WEAPONS = {
    "blade": Attack("side_attack", 7, 4, 15, Strike(11, 8.8, 1.35, 32, 10, 4),
                    (Box(10, -54, 92, 44),), landing_lag=8),
    "hammer": Attack("side_attack", 20, 5, 29, Strike(19, 13.4, 1.8, 39, 16, 8),
                     (Box(12, -59, 76, 63),), landing_lag=18),
    "staff": Attack("neutral_special", 10, 1, 16, PELLET, (),
                    projectile=ProjectileSpec(PELLET, speed=12, lifetime=60)),
    "boomerang": Attack("side_attack", 8, 1, 16, PELLET, (),
                        projectile=ProjectileSpec(PELLET, speed=9, lifetime=90, piercing=True, return_tick=26)),
    "gauntlet": Attack("side_attack", 9, 1, 21, THROWN, (), behavior="tether",
                       projectile=ProjectileSpec(replace(THROWN, pull=True), speed=18, lifetime=19)),
    "vortex": Attack("side_attack", 12, 1, 21, THROWN, (),
                     projectile=ProjectileSpec(THROWN, speed=9, gravity=.39, vertical_speed=-5.3,
                                               lifetime=55, width=25, height=25, payload="vortex")),
}


@dataclass(frozen=True)
class ItemPose:
    kind: str
    x: float
    y: float
    size: float
    warning: bool = False
    owner: int = -1


@dataclass
class Pickup:
    uid: int
    kind: str
    x: float
    y: float
    expires: int
    hp: int
    fuse: int = 0

    @property
    def box(self):
        radius = 22 if self.kind == "shift" else 16
        return Box(self.x - radius, self.y - radius, radius * 2, radius * 2)


@dataclass
class Area:
    kind: str
    owner: int
    x: float
    y: float
    start: int
    end: int
    size: float
    facing: int = 1
    hits: set[int] = field(default_factory=set)
    strike: Strike | None = None
    cast: "AwakeningCast | None" = None


@dataclass
class Inventory:
    held: str = ""
    expires: int = 0
    charges: int = 0
    awakening: bool = False
    buffs: dict[str, int] = field(default_factory=dict)
    signature: frozenset = frozenset()
    portal_ready: int = 0
    scramble: str = ""


class Items:
    def __init__(self, rules, players):
        self.interval = ITEM_INTERVALS[rules.item_frequency]
        self.weights = rules.item_weights
        allowed = ITEM_SETS[rules.item_set][1]
        self.pools = tuple(tuple(key for key in pool if key in allowed) for pool in RARITY_POOLS)
        self.item_set = rules.item_set
        self.random = Random(rules.item_seed)
        self.inventory = [Inventory() for _ in range(players)]
        self.awakening_hits = [0] * players
        self.awakening_scores = [0] * players
        self.pickups: list[Pickup] = []
        self.areas: list[Area] = []
        self.events = []
        self.serial = 0
        self.tick = 0
        self.next_spawn = rules.countdown_ticks + self.wait() if self.interval[0] else -1

    def wait(self):
        return self.random.randint(*self.interval) * 60

    def roll(self, *, allow_shift=True):
        pools = self.pools if allow_shift else self.pools[:4]
        weights = [weight if pool else 0 for weight, pool in zip(self.weights, pools)]
        if not any(weights):
            if self.item_set == "all":
                return "lotus"
            weights = [int(bool(pool)) for pool in pools]
        if not any(weights):
            return None
        pool = self.random.choices(pools, weights)[0]
        return self.random.choice(pool)

    def spawn(self, kind, x, y, fuse=0):
        if len(self.pickups) >= MAX_PICKUPS:
            return None
        self.serial += 1
        pickup = Pickup(self.serial, kind, x, y, self.tick + 1080, 4 if kind == "shift" else 1, fuse)
        self.pickups.append(pickup)
        return pickup

    def area(self, kind, owner, x, y, delay, duration, size, facing=1, *, shared_hits=None, strike=None, cast=None):
        if len(self.areas) < MAX_AREAS:
            zone = Area(kind, owner, x, y, self.tick + delay, self.tick + delay + duration, size, facing)
            if shared_hits is not None:
                zone.hits = shared_hits
            zone.strike = strike
            zone.cast = cast
            self.areas.append(zone)

    def has(self, index, key):
        return key in self.inventory[index].buffs

    def buff(self, index, key, ticks=None):
        buffs = self.inventory[index].buffs
        if key in ("giant", "mini"):
            buffs.pop("mini" if key == "giant" else "giant", None)
        buffs[key] = self.tick + (ITEMS[key].ticks if ticks is None else ticks)

    def clear(self, index):
        self.inventory[index] = Inventory()

    def protect_stock(self, index):
        return self.inventory[index].buffs.pop("phoenix", None) is not None

    def equip(self, index, fighter, key, fuse=0):
        inv = self.inventory[index]
        item = ITEMS[key]
        self.events.append(("item", fighter.x, fighter.y - 35, index))
        if key == "lotus":
            fighter.damage = max(0, fighter.damage - 30)
        elif key == "decoy":
            self.area("decoy", index, fighter.x, fighter.y - 29, 8, 5, 78)
        elif key == "roulette":
            outcome = self.random.choice(("lotus", "energy", "spring", "reverse", "hourglass"))
            if outcome == "lotus":
                fighter.damage = max(0, fighter.damage - 30)
            else:
                self.buff(index, outcome)
        elif item.kind == "buff":
            self.buff(index, key)
            if key == "clone":
                self.area("clone", index, fighter.x - fighter.facing * 75, fighter.y, 0, item.ticks, 25)
        else:
            inv.held = key
            inv.charges = item.charges
            inv.expires = (fuse or self.tick + 240) if key == "time_bomb" else self.tick + (item.ticks or 900)

    def prepare(self, combat, fighters, inputs, active, stage, tick):
        self.tick = tick
        self.areas[:] = [area for area in self.areas if tick < area.end]
        self.pickups[:] = [pickup for pickup in self.pickups if tick < pickup.expires]
        for pickup in self.pickups[:]:
            if pickup.fuse and tick >= pickup.fuse:
                self.pickups.remove(pickup)
                self.area("bomb_blast", -1, pickup.x, pickup.y, 0, 5, 102)
        if self.next_spawn >= 0 and tick >= self.next_spawn:
            key = self.roll()
            if key == "shift" and (any(p.kind == "shift" for p in self.pickups) or any(i.awakening for i in self.inventory)):
                key = self.roll(allow_shift=False)
            if key:
                platform = self.random.choice(stage.platforms)
                self.spawn(key, self.random.randint(platform.x + 24, platform.right - 24), platform.y - (78 if key == "shift" else 20))
            self.next_spawn = tick + self.wait()
        for pickup in self.pickups:
            if pickup.kind == "shift":
                pickup.x += 1.35 * sin(tick / 43)
                pickup.y += 0.75 * sin(tick / 32)
        # Item/button processing uses pre-tick positions. Simultaneous pickup ties go to the closer player.
        remaining = set()
        for i in active:
            fighter, inv = fighters[i], self.inventory[i]
            for key in [key for key, expiry in inv.buffs.items() if expiry <= tick]:
                del inv.buffs[key]
            if inv.held and tick >= inv.expires:
                if inv.held == "time_bomb":
                    self.area("time_bomb", i, fighter.x, fighter.y - 30, 0, 5, 102)
                inv.held = ""
            if (inputs[i].just_pressed(Button.GRAB) and not fighter.combat.hitlag
                    and fighter.combat.action in (Action.READY, Action.SHIELD)):
                if inv.held and ITEMS[inv.held].kind != "weapon":
                    self.use(combat, fighters, active, i, stage)
                else:
                    remaining.add(i)
        for pickup in self.pickups[:]:
            if ITEMS[pickup.kind].kind == "break":
                continue
            eligible = [(hypot(fighters[i].x - pickup.x, fighters[i].y - 28 - pickup.y), i) for i in remaining]
            if eligible:
                distance, i = min(eligible)
                if distance <= 66:
                    remaining.remove(i)
                    self.pickups.remove(pickup)
                    self.equip(i, fighters[i], pickup.kind, pickup.fuse)
        modified = list(inputs)
        inverted = any(a.kind == "invert" and tick >= a.start for a in self.areas)
        for i in active:
            fighter = fighters[i]
            self.stats(i, fighter)
            if self.has(i, "reverse"):
                controls = inputs[i]
                def flip(mask):
                    return (mask & ~(Button.LEFT | Button.RIGHT)) | (Button.LEFT if mask & Button.RIGHT else Button.NONE) | (Button.RIGHT if mask & Button.LEFT else Button.NONE)
                modified[i] = InputState(flip(controls.held), flip(controls.pressed), flip(controls.released))
            if inverted:
                fighter.vertical_speed = max(-12.0, fighter.vertical_speed - fighter.stats.gravity * 2.2)
                if fighter.vertical_speed < -1:
                    fighter.grounded = False
            self.portal(i, fighter)
        platforms = tuple(Platform(round(a.x - a.size), round(a.y), round(a.size * 2), 14, True)
                          for a in self.areas if a.kind == "platform")
        return tuple(modified), replace(stage, floating=stage.floating + platforms) if platforms else stage

    def stats(self, index, fighter):
        inv = self.inventory[index]
        sig = frozenset(inv.buffs) & {"wind", "terra", "energy", "giant", "mini", "hourglass", "spring"}
        if sig == inv.signature:
            return
        base = fighter.character.stats
        speed = (1.24 if "energy" in sig else 1) * (1.22 if "mini" in sig else 0.92 if "giant" in sig else 1) * (0.57 if "hourglass" in sig else 1)
        air = speed * (1.4 if "wind" in sig else 1)
        weight = (1.32 if "terra" in sig else 1) * (1.35 if "giant" in sig else 0.76 if "mini" in sig else 1)
        spring = 1.38 if "spring" in sig else 1
        fighter.stats = replace(base, run_speed=base.run_speed * speed, air_speed=base.air_speed * air,
                                ground_acceleration=base.ground_acceleration * speed, air_acceleration=base.air_acceleration * air,
                                jump_speed=base.jump_speed * spring, double_jump_speed=base.double_jump_speed * spring,
                                short_hop_speed=base.short_hop_speed * spring, weight=base.weight * weight,
                                max_jumps=base.max_jumps + int("wind" in sig))
        if "wind" in sig and "wind" not in inv.signature:
            fighter.air_jumps += 1
        fighter.air_jumps = min(fighter.air_jumps, fighter.stats.max_jumps - 1)
        fighter.item_size = 1.28 if "giant" in sig else 0.73 if "mini" in sig else 1.0
        inv.signature = sig

    def portal(self, index, fighter):
        inv = self.inventory[index]
        if self.tick < inv.portal_ready:
            return
        portals = [a for a in self.areas if a.kind == "portal" and a.start <= self.tick]
        for a, b in zip(portals[::2], portals[1::2]):
            for source, target in ((a, b), (b, a)):
                if hypot(source.x - fighter.x, source.y - fighter.y + 28) < 28:
                    fighter.x, fighter.y = target.x, target.y + 28
                    fighter.reset_count += 1
                    inv.portal_ready = self.tick + 48
                    return

    def use(self, combat, fighters, active, index, stage):
        fighter, inv = fighters[index], self.inventory[index]
        key, expiry = inv.held, inv.expires
        opponents = [i for i in active if i != index and not fighters[i].invincibility_ticks]
        target = min(opponents, key=lambda i: hypot(fighters[i].x - fighter.x, fighters[i].y - fighter.y), default=None)
        if key in ("swap", "storm", "reverse") and target is None:
            return
        inv.held = ""
        self.events.append(("item", fighter.x, fighter.y - 31, index))
        if key == "storm":
            victim = fighters[target]
            self.area("storm", index, victim.x, victim.y - 55, 29, 6, 42)
        elif key == "hourglass":
            for i in opponents:
                if hypot(fighters[i].x - fighter.x, fighters[i].y - fighter.y) <= 255:
                    self.buff(i, key)
            self.area("clock", index, fighter.x, fighter.y - 28, 0, 22, 255)
        elif key == "swap":
            victim = fighters[target]
            fighter.x, victim.x = victim.x, fighter.x
            fighter.y, victim.y = victim.y, fighter.y
            fighter.reset_count += 1
            victim.reset_count += 1
        elif key == "portals":
            self.areas[:] = [area for area in self.areas if area.kind != "portal"]
            for portion in (0.23, 0.77):
                self.area("portal", index, stage.main.x + stage.main.width * portion, stage.main.y - 28, 8, 420, 28)
        elif key == "reverse":
            self.buff(target, key)
        elif key == "invert":
            self.area("invert", index, stage.main.x + stage.main.width / 2, 160, 20, 160, 90)
        elif key == "scramble":
            from characters import ROSTER
            for i in active:
                self.buff(i, key)
                self.inventory[i].scramble = self.random.choice(tuple(k for k in ROSTER if k != fighters[i].character.id))
        else:
            strike = replace(THROWN, freeze_ticks=39) if key == "glacial" else THROWN
            life = max(1, expiry - self.tick) if key == "time_bomb" else 50
            spec = ProjectileSpec(strike, speed=10.6, gravity=0.36, lifetime=life, width=25, height=25,
                                  vertical_speed=-5.3, payload=key)
            combat.projectiles.append(Projectile(index, fighter.x + 24 * fighter.facing, fighter.y - 39,
                                                fighter.facing, spec, spec.lifetime, spec.vertical_speed))

    def project_impact(self, projectile, x, y, target=None):
        key = projectile.definition.payload
        index = projectile.owner
        if key == "time_bomb" and target is not None and projectile.remaining > 5:
            inv = self.inventory[target]
            if not inv.held:
                inv.held, inv.expires = key, self.tick + projectile.remaining
                return
        if key == "time_bomb" and projectile.remaining > 5 and self.spawn(key, x, y, self.tick + projectile.remaining):
            return
        if key == "seed":
            self.area("platform", index, x, y - 6, 0, 480, 86)
        elif key in ("gravity_stone", "black_hole", "vortex"):
            self.area(key, index, x, y, 0, 36 if key == "vortex" else 230 if key == "gravity_stone" else 165, 150)
            if key != "gravity_stone":
                self.area("burst", index, x, y, 36 if key == "vortex" else 165, 6, 115)
        elif key in ("inferno", "time_bomb", "meteor", "mine", "vines"):
            self.area(key, index, x, y, 32 if key == "meteor" else 11 if key == "mine" else 0,
                      190 if key == "mine" else 135 if key == "vines" else 7,
                      111 if key == "meteor" else 88 if key != "mine" else 74,
                      strike=projectile.definition.strike if key == "mine" else None)

    def choose_attack(self, index, fighter, key, awaken, special):
        inv = self.inventory[index]
        if awaken and inv.awakening:
            return Attack("awakening", 28, 5, 23, BURST, (), armor=14, behavior="awakening")
        if inv.held in WEAPONS and not special:
            definition = WEAPONS[inv.held]
        elif special and self.has(index, "scramble"):
            from characters import ROSTER
            definition = ROSTER[inv.scramble].attacks[key]
        else:
            definition = fighter.character.attacks[key]
        if self.has(index, "energy"):
            definition = replace(definition, startup=max(1, round(definition.startup * .78)), recovery=max(1, round(definition.recovery * .78)))
        if fighter.item_size != 1.0 and definition.hitboxes:
            scale = fighter.item_size
            definition = replace(definition, hitboxes=tuple(Box(b.x * scale, b.y * scale, b.width * scale, b.height * scale) for b in definition.hitboxes))
        return definition

    def commit_attack(self, index, definition, special):
        inv = self.inventory[index]
        if definition.behavior == "awakening":
            inv.awakening = False
        elif not special and inv.held in WEAPONS:
            inv.charges -= 1
            if inv.charges <= 0:
                inv.held = ""

    def activate(self, index, fighter, attack, stage, fighters, active):
        move = attack.definition
        name, x, y = move.behavior, fighter.x, fighter.y
        if name == "awakening":
            self.awaken(index, fighter, stage, fighters, active)
        elif name == "tether" and not fighter.grounded:
            anchors = [(edge, p.y) for p in stage.platforms for edge in (p.x, p.right)
                       if (edge - x) * fighter.facing >= -20]
            point = min(anchors, key=lambda p: hypot(p[0] - x, p[1] - y), default=None)
            if point and hypot(point[0] - x, point[1] - y) < 275:
                fighter.horizontal_speed = max(-12, min(12, (point[0] - x) / 8))
                fighter.vertical_speed = min(fighter.vertical_speed, -7, (point[1] - y) / 9 - 5)
        elif name in ("storm", "snare", "lens"):
            opponents = [fighters[i] for i in active if i != index and (fighters[i].x - x) * fighter.facing >= -25]
            target = min(opponents, key=lambda f: hypot(f.x - x, f.y - y), default=None)
            in_range = target is not None and hypot(target.x - x, target.y - y) <= 330
            mark_x, mark_y = (target.x, target.y) if in_range else (x + 140 * fighter.facing, y)
            self.area(name, index, mark_x, mark_y - 40, 14 if name == "storm" else 9,
                      9 if name != "snare" else 125, 63 if name == "storm" else 67 if name == "snare" else 57,
                      strike=move.strike if name != "lens" else None, shared_hits=attack.hit_targets)
            if name == "storm":
                self.area(name, index, mark_x + fighter.facing * 109, mark_y - 40, 24, 8, 53,
                          strike=move.strike, shared_hits=attack.hit_targets)
        elif name == "reflect":
            self.buff(index, "mirror", 42)
        elif name == "fade":
            self.buff(index, "phantom", 176)
        elif name == "water_stall" and not fighter.grounded:
            fighter.vertical_speed = min(fighter.vertical_speed, -3)
            fighter.fast_falling = False
        elif name in ("embers", "faultline", "frost_patch", "wake", "downdraft"):
            self.kit_area(name, index, fighter, attack, stage)
        elif name == "vanish":
            self.buff(index, "phantom", 95)
        elif name == "gust":
            self.area("gust", index, x + 96 * fighter.facing, y - 33, 0, 13, 106, fighter.facing)

    def kit_area(self, name, index, fighter, attack, stage):
        x, y, facing = fighter.x, fighter.y, attack.facing
        hits = attack.hit_targets
        if name == "wake":
            self.area(name, index, x - facing * 17, y + 16, 4, 14, 50, strike=Strike(8, 6, 1, 80, 8, 4), shared_hits=hits)
        elif name == "downdraft":
            self.area(name, index, x, y + 55, 5, 15, 72, strike=attack.definition.strike, shared_hits=hits)
        else:
            support = next((p for p in stage.platforms if p.y == y and p.x <= x <= p.right), None)
            if not support:
                return
            steps = ((facing * 107, 74, 112, 8, Strike(8, 6, .9, 68, 12, 4, frost_ticks=90)),) if name == "frost_patch" else (
                (-124, 50, 9, 6, Strike(12, 8.4, 1.35, 66, 11, 4)),
                (124, 50, 9, 6, Strike(12, 8.4, 1.35, 66, 11, 4)))
            for offset, radius, duration, delay, strike in steps:
                mark = max(support.x + 10, min(support.right - 10, x + offset))
                self.area(name, index, mark, y - (20 if name != "frost_patch" else 10), delay, duration, radius,
                          strike=strike, shared_hits=hits)

    def awaken(self, index, fighter, stage, fighters, active):
        from gameplay.combat import AwakeningCast

        key, x, y, facing = fighter.character.id, fighter.x, fighter.y - 31, fighter.facing
        self.events.append(("awakening", x, y, index, 2.4))
        hit = set()
        cast = AwakeningCast()
        if key in ("earth", "metal", "nature"):
            for step in range(5):
                mark = x + (38 + step * 128) * facing
                self.area(key, index, mark, stage.main.y - 103, 9 + step * 5, 10, 81, facing, shared_hits=hit, cast=cast)
        elif key == "lightning":
            for i in active:
                if i != index:
                    target = fighters[i]
                    facing = 1 if target.x >= x else -1
                    for beat, offset in enumerate((0, -97, 97)):
                        self.area(key, index, target.x + offset, target.y - 65, 17 + beat * 8, 6, 53, facing,
                                  shared_hits=hit, cast=cast)
        elif key in ("water", "light"):
            self.area(key, index, x, y, 13, 31, 98 if key == "water" else 80, facing, cast=cast)
        else:
            self.area(key, index, x, y, 11, 42 if key in ("air", "shadow") else 30,
                      85 if key != "ice" else 68, facing, cast=cast)

    def area_contacts(self, fighters, active, targets, hitboxes, projectiles):
        from gameplay.combat import Contact
        contacts = []
        for area in self.areas:
            if not area.start <= self.tick < area.end:
                continue
            x, y, radius = self.geometry(area)
            key = area.kind
            if key == "gust":
                for index in active:
                    fighter = fighters[index]
                    if index != area.owner and not fighter.invincibility_ticks and hypot(fighter.x - x, fighter.y - 28 - y) < radius:
                        fighter.horizontal_speed += area.facing * .78
                for shot in projectiles:
                    if hypot(shot.x - x, shot.y - y) < radius:
                        shot.facing = area.facing
                continue
            if key in ("vortex", "gravity_stone", "black_hole", "air", "shadow"):
                for index in active:
                    if key in ("air", "shadow") and index == area.owner:
                        continue
                    fighter = fighters[index]
                    dx, dy = x - fighter.x, y - fighter.y + 29
                    distance = hypot(dx, dy)
                    if 1 < distance < radius and not fighter.invincibility_ticks:
                        fighter.horizontal_speed += dx / distance * (0.74 if key in ("air", "shadow") else 0.64 if key == "black_hole" else 0.42)
                        fighter.vertical_speed += dy / distance * 0.46
                if key == "black_hole":
                    for shot in projectiles:
                        if hypot(x - shot.x, y - shot.y) < radius:
                            shot.facing = 1 if x > shot.x else -1
                            shot.vertical_speed = max(-9, min(9, (y - shot.y) / 8))
                if key not in ("air", "shadow") or self.tick < area.end - 12:
                    continue
            if key in ("portal", "invert", "platform", "clone", "clock"):
                continue
            strike = area.strike or AWAKENING_HITS.get(key)
            if strike is None:
                strike = BURST if key in ("inferno", "meteor", "time_bomb", "bomb_blast", "burst") else PELLET
                strike = replace(strike, angle=46, frost_ticks=55 if key in ("vines", "snare") else 0, pull=key == "lens")
            for index, (box, shielded) in targets.items():
                if index in area.hits or index == area.owner and key not in ("decoy", "time_bomb"):
                    continue
                near_x = min(box.x + box.width, max(x, box.x))
                near_y = min(box.y + box.height, max(y, box.y))
                if key in ("storm", "lightning", "earth", "metal", "nature", "meteor"):
                    inside = abs(near_x - x) <= radius and abs(near_y - y) <= radius * 1.8
                elif key in ("frost_patch", "faultline"):
                    inside = abs(near_x - x) <= radius and abs(near_y - y) <= 26
                else:
                    inside = hypot(near_x - x, near_y - y) <= radius
                if inside:
                    area.hits.add(index)
                    facing = area.facing if key in ("water", "metal", "light") else 1 if box.center[0] > x else -1
                    source = area.owner if area.owner >= 0 else index
                    contacts.append(Contact(source, index, strike, facing, shielded, box.center, False,
                                             area=key in AWAKENINGS or area.strike is not None, awakening=area.cast))
                    if key == "mine":
                        area.end = self.tick + 1
                        break
        return contacts

    def hit_pickups(self, attacks, shots, active):
        for pickup in self.pickups[:]:
            if ITEMS[pickup.kind].kind != "break":
                continue
            for index, attack, boxes in attacks:
                if pickup.uid not in attack.hit_items and any(pickup.box.overlaps(box) for box in boxes):
                    attack.hit_items.add(pickup.uid)
                    if self.break_pickup(pickup, index):
                        break
            else:
                for shot, dx, dy in shots:
                    if shot.owner in active and shot.item_uid != pickup.uid and sweep_time(shot.box, dx, dy, pickup.box) is not None:
                        shot.item_uid = pickup.uid
                        if self.break_pickup(pickup, shot.owner):
                            break

    def break_pickup(self, pickup, index):
        pickup.hp -= 1
        self.events.append(("item", pickup.x, pickup.y, index))
        if pickup.hp > 0:
            return False
        self.pickups.remove(pickup)
        if pickup.kind == "shift":
            self.inventory[index].awakening = True
        else:
            for dx in (-25, 25):
                kind = self.roll(allow_shift=False)
                if kind:
                    self.spawn("lotus" if kind == "crate" else kind, pickup.x + dx, pickup.y)
        return True

    def geometry(self, area):
        age = max(0, self.tick - area.start)
        x, y, size = area.x, area.y, area.size
        if area.kind in ("water", "light"):
            x += age * (21 if area.kind == "water" else 28) * area.facing
        elif area.kind in ("fire", "ice", "shadow", "air"):
            size += age * {"fire": 7.0, "ice": 6.3, "shadow": 3.1, "air": 3.7}[area.kind]
        return x, y, size

    def poses(self):
        return tuple(ItemPose("lotus" if p.kind == "decoy" else p.kind, p.x, p.y, 13 + p.hp * 2) for p in self.pickups) + tuple(
            ItemPose(a.kind, *self.geometry(a), self.tick < a.start, a.owner) for a in self.areas)
