"""Draw immutable simulation snapshots to a letterboxed virtual canvas."""

import logging
from random import Random

import pygame
from pygame import draw

from characters import DEFAULT_LINEUP
from characters.base import Character
from core.config import ASSET_DIR, DATA_DIR, SIMULATION_HZ, VIEW_SIZE
from core.simulation import FighterPose, Snapshot
from gameplay.attacks import Action
from gameplay.combat import Effect
from gameplay.fighter import Motion
from gameplay.items import AWAKENINGS
from rendering import ui
from rendering.animation import AnimationController
from rendering.camera import ArenaCamera
from rendering.effects import Effects, box_rect, draw_barrier, draw_projectile, draw_slash, draw_special_trail
from rendering.item_art import draw_item, draw_pickup_labels
from rendering.item_icons import pickup_icon
from rendering.match_ui import MatchUI
from rendering.placeholder_sprites import load_placeholders
from rendering.spritesheet import SpriteLoader
from rendering.stage_art import PALETTES, paint_stage, paint_vent
from stages.base import Stage

PAPER = (231, 243, 242)
INK = (9, 19, 31)
HURTBOX_COLOR = (96, 247, 174)
HITBOX_COLOR = (255, 100, 126)
GUARD_COLOR = (114, 187, 255)
logger = logging.getLogger(__name__)


def fit_view(window_size: tuple[int, int]) -> pygame.Rect:
    """Find the largest centered 16:9 view that fits the window."""
    width, height = window_size
    view_width, view_height = VIEW_SIZE
    scale = min(width / view_width, height / view_height)
    scaled_width = max(1, round(view_width * scale))
    scaled_height = max(1, round(view_height * scale))
    return pygame.Rect((width - scaled_width) // 2, (height - scaled_height) // 2, scaled_width, scaled_height)


def view_point(position: tuple[int, int], viewport: pygame.Rect) -> tuple[float, float]:
    return ((position[0] - viewport.x) * VIEW_SIZE[0] / viewport.width,
            (position[1] - viewport.y) * VIEW_SIZE[1] / viewport.height)


def pose_position(previous: FighterPose, current: FighterPose, alpha: float) -> tuple[int, int]:
    if previous.reset_count != current.reset_count:
        return round(current.x), round(current.y)
    return (round(previous.x + (current.x - previous.x) * alpha),
            round(previous.y + (current.y - previous.y) * alpha))


def _static_fighter(color: tuple[int, int, int]) -> pygame.Surface:
    """Temporary silhouette with a fixed foot anchor at its bottom center."""
    sprite = pygame.Surface((60, 64), pygame.SRCALPHA)
    limbs = (
        ((30, 23), (30, 42)),
        ((30, 27), (21, 34), (16, 30)),
        ((30, 27), (37, 34), (46, 29)),
        ((30, 40), (25, 51), (24, 59)),
        ((30, 40), (37, 51), (39, 59)),
    )
    for tone, width in ((INK, 9), (color, 5)):
        for limb in limbs:
            draw.lines(sprite, tone, False, limb, width)
            for joint in limb:
                draw.circle(sprite, tone, joint, width // 2)
    draw.circle(sprite, INK, (30, 15), 14)
    draw.circle(sprite, color, (30, 15), 11)
    draw.circle(sprite, PAPER, (27, 11), 3)
    draw.line(sprite, INK, (32, 16), (38, 16), 2)
    return sprite


class FighterArt:
    """Share decoded frames and thumbnails across menus and rematches."""

    def __init__(self) -> None:
        self.loader = SpriteLoader()
        self.banks = {}
        self.portraits = {}

    def animator(self, character: Character) -> AnimationController:
        if character.id not in self.banks:
            warning_start = len(self.loader.warnings)
            bundled = load_placeholders(self.loader, ASSET_DIR / "characters" / character.id)
            custom = self.loader.load(DATA_DIR / "animations" / f"{character.id}.json")
            self.banks[character.id] = custom, bundled, _static_fighter(character.color)
            for warning in self.loader.warnings[warning_start:]:
                logger.warning("%s", warning)
        return AnimationController(*self.banks[character.id])

    def portrait(self, character: Character, size: int) -> pygame.Surface:
        key = character.id, size
        if key not in self.portraits:
            animator = self.animator(character)
            _, clip = animator.resolve("idle")
            surface = (clip.frame(0, 1) if clip else animator.static[0]).surface
            bounds = surface.get_bounding_rect()
            if bounds:
                factor = size / max(bounds.size)
                dimensions = tuple(max(1, round(value * factor)) for value in bounds.size)
                surface = pygame.transform.smoothscale(surface.subsurface(bounds), dimensions)
            self.portraits[key] = surface
        return self.portraits[key]


class Renderer:
    def __init__(self, stage: Stage, max_stocks: int = 3, lineup: tuple[Character, ...] = DEFAULT_LINEUP,
                 names: tuple[str, ...] = (), *, online=False, online_host=False, training=False, mode="stock", assets=None) -> None:
        self.stage = stage
        self.lineup = lineup
        self.canvas = pygame.Surface(VIEW_SIZE).convert()
        width, height = VIEW_SIZE
        world_bottom = max(height, round(stage.blast_bottom) + 125)
        self.world = pygame.Surface((width, world_bottom)).convert()
        self.zoomed = pygame.Surface(VIEW_SIZE).convert()
        self.camera = ArenaCamera()
        arena = paint_stage(stage)
        self.backdrop = self.world.copy()
        self.backdrop.blit(arena, (0, 0))
        depth = world_bottom - height
        if depth:
            self.backdrop.blit(pygame.transform.scale(arena.subsurface((0, height - 1, width, 1)), (width, depth)), (0, height))
            # Fade the extension into the abyss without a visible seam at the old camera edge.
            shade = pygame.Surface((width, depth), pygame.SRCALPHA)
            for row in range(depth):
                draw.line(shade, (10, 14, 27, round(215 * row / depth)), (0, row), (width - 1, row))
            self.backdrop.blit(shade, (0, height))
        self.scaled: pygame.Surface | None = None
        self.fonts = {size: ui.font(size) for size in (17, 19, 22)}
        self._fps_value: int | None = None
        self._fps_badge: pygame.Surface | None = None
        self.effects = Effects()
        self.go_ticks = 0
        self.last_visual_snapshot = None
        self.respawning_text = self.fonts[19].render("RESPAWNING", True, ui.WHITE, ui.INK)
        self.assets = assets or FighterArt()
        self.hud_options = dict(online=online, online_host=online_host, training=training, mode=mode)
        self.names, self.max_stocks = names, max_stocks
        self._paint_lineup(lineup)
        rng = Random(15)
        self.motes = [(rng.randrange(100, 1180), rng.randrange(185, 495), rng.randrange(14, 34)) for _ in range(22)]

    def _paint_lineup(self, lineup):
        self.lineup = lineup
        self.hud = MatchUI(self.stage, lineup, self.names, self.max_stocks, self.assets, **self.hud_options)
        self.animations = [self.assets.animator(character) for character in lineup]
        self.trail_sprites = [None] * len(lineup)
        self.costumes = {}
        self.tags = []
        for index, color in enumerate(self.hud.markers):
            text = self.fonts[19].render(f"P{index + 1}", True, ui.WHITE)
            tag = pygame.Surface((36, 21), pygame.SRCALPHA)
            tag.fill(ui.INK)
            draw.rect(tag, color, (0, 18, 36, 3))
            tag.blit(text, text.get_rect(center=(18, 10)))
            self.tags.append(tag)

    def set_lineup(self, lineup):
        if self.lineup != lineup:
            self._paint_lineup(lineup)
            self.reset_animations()
            return True
        return False

    def advance_animations(self, snapshot: Snapshot) -> None:
        last = self.last_visual_snapshot
        if last is not None and snapshot.tick > last.tick and not snapshot.result:
            for index, (before, current) in enumerate(zip(last.fighters, snapshot.fighters)):
                if not current.stocks or current.respawn_ticks or before.reset_count != current.reset_count:
                    continue
                if current.motion == Motion.LAND and before.motion != Motion.LAND and before.velocity[1] > 5:
                    self.effects.record(snapshot.tick, (Effect("land_dust", current.x, current.y - 2, index),))
                elif current.motion == Motion.RUN and before.motion in (Motion.WALK, Motion.IDLE):
                    self.effects.record(snapshot.tick, (Effect("dash_dust", current.x - current.facing * 13, current.y - 2, index),))
        self.last_visual_snapshot = snapshot
        winner = snapshot.result.winner if snapshot.result else None
        for index, (animator, pose) in enumerate(zip(self.animations, snapshot.fighters)):
            animator.advance(pose, victory=index == winner and not pose.respawn_ticks and bool(pose.stocks))

    def reset_animations(self) -> None:
        for animator in self.animations:
            animator.reset()
        self.go_ticks = 0
        self.last_visual_snapshot = None
        self.camera = ArenaCamera()
        self.effects.bursts.clear()
        self.hud.results = None

    def _draw_fighter(self, index: int, old_pose: FighterPose, pose: FighterPose, tick: int, alpha: float, particles: bool) -> None:
        if not pose.stocks:
            return
        character = self.lineup[index]
        color = character.color
        sample = self.animations[index].sample
        if pose.respawn_ticks:
            x, feet = map(round, self.stage.spawns[index])
            if sample.clip == "respawn":
                sample.sprite.draw(self.world, (x, feet))
            draw.circle(self.world, color, (x, feet - 31), 13 + pose.respawn_ticks % 12, 2)
            self.world.blit(self.respawning_text, self.respawning_text.get_rect(midbottom=(x, feet - 62)))
            return

        x, feet = pose_position(old_pose, pose, alpha)
        vx, vy = pose.velocity
        if pose.action == Action.LEDGE_HANG:
            ledge_x = self.stage.main.x if x < self.stage.main.x else self.stage.main.right
            inward = 1 if x < self.stage.main.x else -1
            top = self.stage.main.y
            draw.lines(self.world, color, False, ((ledge_x, top + 14), (ledge_x, top), (ledge_x + inward * 19, top)), 4)
        if particles and not pose.hitlag and (abs(vx) + abs(vy) > 17 or pose.action == Action.DODGE):
            cached = self.trail_sprites[index]
            if cached is None or cached[0] is not sample.sprite:
                image = sample.sprite.surface.copy()
                image.set_alpha(66)
                cached = self.trail_sprites[index] = sample.sprite, image
            anchor_x, anchor_y = sample.sprite.offset
            for step in (4, 2):
                self.world.blit(cached[1], (x + anchor_x - round(vx * step), feet + anchor_y - round(vy * step)))
        if pose.invincibility_ticks and tick % 12 < 8:
            draw.ellipse(self.world, color, (x - 28, feet - 71, 56, 71), 2)
        if pose.attack_phase == "startup":
            draw.circle(self.world, color, (x + pose.attack_facing * 17, feet - 36), 3 + pose.attack_frame // 3, 1)
        if pose.attack_phase == "active":
            draw_special_trail(self.world, (x, feet), pose.attack_facing, pose.attack_effect, tick, color)
        size = pose.item_size
        opacity = 115 if "phantom" in pose.item_buffs else 255
        if size != 1 or opacity != 255:
            key = id(sample.sprite), size, opacity
            if key not in self.costumes:
                if len(self.costumes) >= 96:
                    self.costumes.clear()
                dimensions = tuple(max(1, round(value * size)) for value in sample.sprite.surface.get_size())
                image = pygame.transform.smoothscale(sample.sprite.surface, dimensions)
                image.set_alpha(opacity)
                self.costumes[key] = image
            anchor_x, anchor_y = sample.sprite.offset
            self.world.blit(self.costumes[key], (x + round(anchor_x * size), feet + round(anchor_y * size)))
        else:
            sample.sprite.draw(self.world, (x, feet))
        if pose.held_item:
            pickup_icon(self.world, (x + pose.facing * 26, feet - 26), pose.held_item, 10)
        if pose.awakening:
            draw.arc(self.world, ui.GOLD, (x - 28, feet - 64, 56, 68), tick / 13, tick / 13 + 3.7, 2)
        if "spirit" in pose.item_buffs or "mirror" in pose.item_buffs:
            draw.arc(self.world, (193, 226, 255), (x - 23, feet - 61, 46, 58), 0.2, 3.3, 2)
        if pose.barrier_ticks:
            draw_barrier(self.world, (x, feet - 32), pose.barrier_ticks, tick, color)
        if pose.frost_ticks:
            draw.arc(self.world, (170, 225, 253), (x - 22, feet - 25, 44, 24), 0.4, 3.0, 2)
            draw.circle(self.world, (217, 247, 255), (x + 22, feet - 30 - tick % 12), 2)
        if pose.action == Action.SHIELD:
            draw.ellipse(self.world, GUARD_COLOR, (x - 29, feet - 64, 58, 64), 3)
            draw.arc(self.world, PAPER, (x - 25, feet - 60, 50, 56), 0.7, 2.3, 2)
        elif pose.dodge_invincible:
            draw.arc(self.world, PAPER, (x - 25, feet - 42, 50, 38), 0.3, 2.9, 2)
        if pose.action == Action.SHIELD or pose.shield < 99:
            draw.rect(self.world, INK, (x - 22, feet - 71, 44, 4))
            draw.rect(self.world, GUARD_COLOR, (x - 22, feet - 71, round(44 * pose.shield / 100), 4))
        # Tags are painted after the world crop, so their size stays fixed.

    def _draw_player_tags(self, previous: Snapshot, current: Snapshot, alpha: float, crop: pygame.Rect, offset) -> list[pygame.Rect]:
        sx, sy = VIEW_SIZE[0] / crop.width, VIEW_SIZE[1] / crop.height
        placed = []
        for index, (before, now) in enumerate(zip(previous.fighters, current.fighters)):
            if not now.stocks or now.respawn_ticks:
                continue
            x, feet = pose_position(before, now, alpha)
            x, feet = round((x - crop.x) * sx) + offset[0], round((feet - crop.y) * sy) + offset[1]
            tag = self.tags[index]
            if 28 <= x <= 1252 and 67 <= feet <= 613:
                height = feet - round(75 * sy)
                bounds = tag.get_rect(midbottom=(x, height if height > 103 else feet + 25))
                for n in range(1, len(placed) + 1):
                    if bounds.collidelist(placed) < 0:
                        break
                    bounds.bottom = height - 23 * n if height > 103 + 23 * len(placed) else feet + 25 + 23 * n
                self.canvas.blit(tag, bounds)
                placed.append(bounds)
                continue
            pos = (min(1220, max(60, x)), min(592, max(96, feet)))
            dx = -1 if x < 28 else 1 if x > 1252 else 0
            dy = -1 if feet < 67 else 1 if feet > 613 else 0
            color = self.hud.markers[index]
            px, py = pos
            tip = px + dx * (tag.get_width() // 2 + 12), py + dy * 18
            draw.polygon(self.canvas, color, (tip, (tip[0] - 8 * dx + 5 * dy, tip[1] - 8 * dy - 5 * dx),
                                             (tip[0] - 8 * dx - 5 * dy, tip[1] - 8 * dy + 5 * dx)))
            bounds = tag.get_rect(center=pos)
            self.canvas.blit(tag, bounds)
            placed.append(bounds)
        return placed

    def _draw_collision_debug(self, snapshot: Snapshot) -> None:
        for platform in self.stage.platforms:
            color = (158, 163, 248) if platform.one_way else (244, 215, 121)
            if platform.one_way:
                draw.line(self.canvas, color, (platform.x, platform.y), (platform.right, platform.y), 1)
            else:
                draw.rect(self.canvas, color, (platform.x, platform.y, platform.width, platform.height), 1)
        for pose in snapshot.fighters:
            if pose.hurtbox is not None:
                invulnerable = pose.dodge_invincible or pose.invincibility_ticks
                draw.rect(self.canvas, PAPER if invulnerable else HURTBOX_COLOR, box_rect(pose.hurtbox), 2)
            if pose.guard_box is not None:
                draw.rect(self.canvas, GUARD_COLOR, box_rect(pose.guard_box), 2)
        for _, box in snapshot.hitboxes:
            draw.rect(self.canvas, HITBOX_COLOR, box_rect(box), 2)
        for shot in snapshot.projectiles:
            draw.rect(self.canvas, HITBOX_COLOR, box_rect(shot.box), 1)
        legend = self.fonts[19].render(f"TICK {snapshot.tick}  /  GREEN HURTBOX  /  RED HITBOX  /  BLUE SHIELD", True, PAPER, INK)
        self.canvas.blit(legend, (48, 112))
        for index, pose in enumerate(snapshot.fighters):
            vx, vy = pose.velocity
            action = (f"{pose.attack_animation} {pose.attack_phase}:{pose.attack_frame}"
                      if pose.attack_animation else f"{pose.action} {pose.action_ticks}")
            sample = self.animations[index].sample
            text = (f"P{index + 1}  {action}   |   SPRITE {sample.clip}:{sample.index}   |   "
                    f"POS {pose.x:.0f},{pose.y:.0f}   VEL {vx:.1f},{vy:.1f}   |   LAG {pose.hitlag}   GUARD {pose.shield:.0f}")
            label = self.fonts[17].render(text, True, self.lineup[index].color, INK)
            self.canvas.blit(label, (48, 135 + index * 18))

    def draw(self, window: pygame.Surface, previous: Snapshot, current: Snapshot, alpha: float,
             fps: float | None = None, show_hitboxes: bool = False, network_status: str = "", *, elapsed: float = 0.0,
             dynamic_camera: bool = True, particles: bool = True, screen_shake: bool = True,
             overlay=None, mouse=(-1, -1), result_action=None) -> None:
        self.world.blit(self.backdrop, (0, 0))
        time = (current.tick + alpha) / SIMULATION_HZ
        if particles:
            palette = PALETTES.get(self.stage.id)
            tint = palette.trim if palette else (105, 159, 167)
            drift = 1 if self.stage.id == "frozen" else -1
            for x, y, speed in self.motes:
                draw.circle(self.world, tint, (x, 164 + int((y - 164 + drift * time * speed / 4) % 332)), 1)
        paint_vent(self.world, self.stage, current.hazard_phase, current.tick)
        if current.zone:
            zone = box_rect(current.zone)
            color = ui.GOLD if current.zone_owner is None else self.hud.markers[current.zone_owner]
            draw.rect(self.world, ui.INK, zone.inflate(4, 4))
            draw.rect(self.world, color, zone)
            x, y = zone.midtop
            draw.polygon(self.world, color, ((x - 8, y - 18), (x + 8, y - 18), (x, y - 8)))
        for item in current.items:
            clone = self.animations[item.owner].sample.sprite.draw if item.kind == "clone" and 0 <= item.owner < len(self.animations) else None
            draw_item(self.world, item, self.lineup, current.tick, clone)

        for index, (old_pose, new_pose) in enumerate(zip(previous.fighters, current.fighters)):
            self._draw_fighter(index, old_pose, new_pose, current.tick, alpha, particles)
        for index, box in current.hitboxes:
            character = self.lineup[index]
            if current.fighters[index].attack_effect not in ("flame_rise", "flame_dash", "geyser", "eruption", "water_whip"):
                draw_slash(self.world, box, character.color)
        for projectile in current.projectiles:
            character = self.lineup[projectile.owner]
            if projectile.kind:
                pickup_icon(self.world, tuple(map(round, projectile.box.center)), projectile.kind, 12)
            else:
                draw_projectile(self.world, projectile, character, current.tick)
        self.effects.draw(self.world, current.tick, alpha, self.lineup, particles)
        points = [(pose.x, pose.y - 36) for pose in current.fighters if pose.stocks and not pose.respawn_ticks]
        crop = pygame.Rect(self.camera.update(points, elapsed, dynamic_camera and not show_hitboxes,
                                             world_bottom=self.world.get_height()))
        shake = self.effects.shake(current.tick, alpha) if screen_shake and not show_hitboxes and not current.result else (0, 0)
        if shake != (0, 0):
            self.canvas.fill(ui.INK)
        if crop.size != VIEW_SIZE:
            pygame.transform.smoothscale(self.world.subsurface(crop), VIEW_SIZE, self.zoomed)
            self.canvas.blit(self.zoomed, shake)
        else:
            self.canvas.blit(self.world, shake, crop)
        tags = self._draw_player_tags(previous, current, alpha, crop, shake)
        if current.items:
            draw_pickup_labels(self.canvas, current.items, crop, shake, tags)
        self.hud.paint(self.canvas, current)
        if show_hitboxes:
            self._draw_collision_debug(current)
        if current.result:
            self.hud.draw_results(self.canvas, current, mouse, result_action)
        count = current.countdown_ticks
        if count:
            label = str(min(3, (count + SIMULATION_HZ - 1) // SIMULATION_HZ))
        elif self.go_ticks and self.go_ticks <= current.tick < self.go_ticks + 30:
            label = "GO!"
        else:
            label = ""
        if count:
            self.go_ticks = current.tick + count
        if label and not current.result:
            rect = pygame.Rect(566, 272, 148, 102)
            draw.rect(self.canvas, ui.PANEL, rect)
            ui.rule(self.canvas, 616, rect.bottom - 2, 48, ui.GOLD, weight=2)
            ui.text(self.canvas, label, rect.center, size=91, style="bi", color=ui.GOLD if not count else ui.WHITE, align="center")
        if network_status:
            label = ui.lettering(network_status, 20, ui.WHITE, width=800)
            rect = label.get_rect(midtop=(640, 112 if current.scores else 82))
            draw.rect(self.canvas, ui.PANEL, rect.inflate(20, 10))
            self.canvas.blit(label, rect)

        if not current.result and not current.countdown_ticks:
            self.draw_awakening_banner(current, network_status)

        if fps is not None:
            value = round(fps)
            if self._fps_badge is None or value != self._fps_value:
                self._fps_badge = self.fonts[22].render(f"{value} FPS", True, ui.WHITE, ui.PANEL)
                self._fps_value = value
            window_pos = self._fps_badge.get_rect(topright=(1232, 111))
            self.canvas.blit(self._fps_badge, window_pos)

        if overlay:
            overlay(self.canvas)

        self.present(window)

    def draw_awakening_banner(self, snapshot: Snapshot, network_status: str) -> None:
        casts = {item.owner for item in snapshot.items if item.kind in AWAKENINGS}
        casts.update(i for i, pose in enumerate(snapshot.fighters) if pose.attack_animation == "awakening")
        if not casts:
            return
        names = "  /  ".join(AWAKENINGS[self.lineup[i].id] for i in sorted(casts))
        text = ui.lettering(names, 24, ui.GOLD, "b", 710)
        top = (110 if network_status else 82) + (30 if snapshot.scores else 0)
        bounds = text.get_rect(midtop=(640, top)).inflate(32, 8)
        draw.rect(self.canvas, ui.PANEL, bounds)
        ui.rule(self.canvas, bounds.x, bounds.bottom - 2, bounds.width, ui.GOLD)
        self.canvas.blit(text, text.get_rect(center=bounds.center))

    def present(self, window: pygame.Surface) -> None:
        viewport = fit_view(window.get_size())
        if viewport.size == VIEW_SIZE:
            output = self.canvas
        else:
            if self.scaled is None or self.scaled.get_size() != viewport.size:
                self.scaled = pygame.Surface(viewport.size).convert(self.canvas)
            pygame.transform.smoothscale(self.canvas, viewport.size, self.scaled)
            output = self.scaled
        if viewport.size != window.get_size():
            window.fill(ui.INK)
        window.blit(output, viewport)
