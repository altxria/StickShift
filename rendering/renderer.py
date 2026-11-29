"""Draw immutable simulation snapshots to a letterboxed virtual canvas."""

import logging
from random import Random

import pygame
from pygame import draw

from characters import DEFAULT_LINEUP
from characters.base import Character
from controls.state import Button
from core.config import ASSET_DIR, DATA_DIR, SIMULATION_HZ, VIEW_SIZE
from core.simulation import FighterPose, Snapshot
from gameplay.attacks import Action
from rendering.animation import AnimationController
from rendering.camera import ArenaCamera
from rendering.effects import Effects, box_rect, draw_barrier, draw_projectile, draw_slash, draw_special_trail
from rendering.placeholder_sprites import load_placeholders
from rendering.spritesheet import SpriteLoader
from rendering.stage_art import PALETTES, paint_stage, paint_vent
from stages.base import Stage

PAPER = (231, 243, 242)
MUTED = (148, 178, 192)
LINE = (49, 73, 89)
PANEL = (12, 25, 40)
INK = (9, 19, 31)
HURTBOX_COLOR = (96, 247, 174)
HITBOX_COLOR = (255, 100, 126)
GUARD_COLOR = (114, 187, 255)
logger = logging.getLogger(__name__)
RESULT_REMATCH = pygame.Rect(435, 555, 188, 39)
RESULT_MENU = pygame.Rect(656, 555, 188, 39)


def fit_view(window_size: tuple[int, int]) -> pygame.Rect:
    """Find the largest centered 16:9 view that fits the window."""
    width, height = window_size
    view_width, view_height = VIEW_SIZE
    scale = min(width / view_width, height / view_height)
    scaled_width = max(1, round(view_width * scale))
    scaled_height = max(1, round(view_height * scale))
    return pygame.Rect((width - scaled_width) // 2, (height - scaled_height) // 2, scaled_width, scaled_height)


def present(window: pygame.Surface, canvas: pygame.Surface) -> None:
    viewport = fit_view(window.get_size())
    if viewport.size != window.get_size():
        window.fill(INK)
    output = canvas if viewport.size == canvas.get_size() else pygame.transform.smoothscale(canvas, viewport.size)
    window.blit(output, viewport)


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


class Renderer:
    def __init__(self, stage: Stage, bindings: tuple[dict[Button, int], ...], max_stocks: int = 3,
                 lineup: tuple[Character, ...] = DEFAULT_LINEUP, names: tuple[str, ...] = (), online: bool = False) -> None:
        self.stage = stage
        self.max_stocks = max_stocks
        self.lineup = lineup
        self.names = names
        self.online = online
        self.card_width = 282 if len(lineup) > 2 or online else 358
        self.canvas = pygame.Surface(VIEW_SIZE).convert()
        self.zoomed = pygame.Surface(VIEW_SIZE).convert()
        self.camera = ArenaCamera()
        self.backdrop = paint_stage(stage)
        self.hud = pygame.Surface(VIEW_SIZE, pygame.SRCALPHA)
        self.scaled: pygame.Surface | None = None
        self.fonts = {size: pygame.font.Font(None, size) for size in (17, 19, 22, 27, 35, 50, 96)}
        self._fps_value: int | None = None
        self._fps_badge: pygame.Surface | None = None
        self._timer_label = ""
        self._timer_badge: pygame.Surface | None = None
        self._results_panel: pygame.Surface | None = None
        self.effects = Effects()
        self.go_ticks = 0
        self.countdown_labels = {label: self.fonts[96].render(label, True, PAPER) for label in ("3", "2", "1", "GO!")}
        self._damage_labels: dict[int, tuple[int, pygame.Surface]] = {}
        self.respawning_text = self.fonts[19].render("RESPAWNING", True, PAPER, PANEL)
        self.special_labels = {(name, ready): self.fonts[17].render(name, True, MUTED if ready else (95, 111, 133))
                               for name in ("UP", "BARRIER") for ready in (True, False)}
        self.animations: list[AnimationController] = []
        self.tags = []
        loader = SpriteLoader()
        for index, character in enumerate(lineup, start=1):
            color = character.color
            bundled = load_placeholders(loader, ASSET_DIR / "characters" / character.id)
            custom = loader.load(DATA_DIR / "animations" / f"{character.id}.json")
            self.animations.append(AnimationController(custom, bundled, _static_fighter(color)))
            name = names[index - 1] if names else character.name.upper()
            text = self.fonts[19].render(f"P{index}  /  {name}", True, color)
            tag = pygame.Surface((text.get_width() + 20, 24), pygame.SRCALPHA)
            draw.rect(tag, INK, tag.get_rect(), border_radius=5)
            draw.rect(tag, color, tag.get_rect(), width=1, border_radius=5)
            tag.blit(text, text.get_rect(center=tag.get_rect().center))
            self.tags.append(tag)
        for warning in loader.warnings:
            logger.warning("%s", warning)
        self._paint_hud(stage, bindings)
        rng = Random(15)
        self.motes = [(rng.randrange(100, 1180), rng.randrange(185, 495), rng.randrange(14, 34)) for _ in range(22)]

    def _label(self, text: str, size: int, color: tuple[int, int, int], x: int, y: int) -> None:
        self.hud.blit(self.fonts[size].render(text, True, color), (x, y))

    def _paint_hud(self, stage: Stage, bindings: tuple[dict[Button, int], ...]) -> None:
        draw.rect(self.hud, (11, 22, 37, 233), (0, 0, 1280, 101))
        draw.line(self.hud, LINE, (48, 100), (1232, 100), 1)
        draw.rect(self.hud, (114, 211, 212), (48, 27, 3, 51))
        self._label("S T I C K S H I F T", 50, PAPER, 66, 24)
        self._label(f"A R E N A   /   {stage.name.upper()}", 19, MUTED, 68, 66)

        draw.rect(self.hud, PANEL, (964, 27, 268, 51), border_radius=8)
        draw.rect(self.hud, LINE, (964, 27, 268, 51), width=1, border_radius=8)
        draw.circle(self.hud, (109, 214, 190), (982, 43), 4)
        self._label(f"{'ONLINE' if self.online else 'LOCAL'}  /  {len(self.lineup)} PLAYERS", 22, PAPER, 995, 34)
        self._label("F4  /  MENU" if self.online else "ESC  /  PAUSE", 19, MUTED, 981, 56)
        self._label("DIRECTION + SPECIAL", 19, PAPER, 620, 41)
        self._label("SIDE   /   UP RECOVERY   /   DOWN", 17, MUTED, 620, 60)

        for index, character in enumerate(self.lineup):
            x = self._card_x(index)
            bounds = (x, 629, self.card_width, 71)
            draw.rect(self.hud, PANEL, bounds, border_radius=8)
            draw.rect(self.hud, LINE, bounds, width=1, border_radius=8)
            draw.rect(self.hud, character.color, (x + 13, 642, 37, 43), border_radius=5)
            self._label(f"P{index + 1}", 22, INK, x + 21, 655)
            self._label(character.name.upper(), 27, character.color, x + 61, 637)
            if self.online:
                self._label(self.names[index][:18], 17, MUTED, x + 62, 663)
                continue
            keys = [pygame.key.name(bindings[index][button]).upper()
                    for button in (Button.LEFT, Button.RIGHT, Button.JUMP, Button.DOWN)]
            self._label(f"{keys[0]}/{keys[1]} MOVE / {keys[2]} JUMP / {keys[3]} DROP", 17, MUTED, x + 62, 663)
            attack, special, shield = (pygame.key.name(bindings[index][button]).upper()
                                       for button in (Button.ATTACK, Button.SPECIAL, Button.SHIELD))
            self._label(f"{attack} ATTACK  /  {special} SPECIAL  /  {shield} SHIELD", 17, PAPER, x + 62, 680)
        if len(self.lineup) == 2:
            text = self.fonts[17].render("F2 BOXES / F3 FPS / F4 MULTIPLAYER", True, MUTED)
            self.hud.blit(text, text.get_rect(midtop=(640, 675)))

    def _card_x(self, index: int) -> int:
        if len(self.lineup) == 2:
            return (48, 1232 - self.card_width)[index]
        spread = len(self.lineup) * self.card_width + (len(self.lineup) - 1) * 18
        return (VIEW_SIZE[0] - spread) // 2 + (self.card_width + 18) * index

    def _match_hud(self, snapshot: Snapshot) -> None:
        for index, pose in enumerate(snapshot.fighters):
            x = self._card_x(index)
            right = x + self.card_width - 16
            character = self.lineup[index]
            color = character.color
            percent = round(pose.damage)
            if index not in self._damage_labels or self._damage_labels[index][0] != percent:
                intensity = min(1, percent / 120)
                tint = (255, round(244 - 168 * intensity), round(240 - 157 * intensity))
                self._damage_labels[index] = percent, self.fonts[27].render(f"{percent}%", True, tint)
            label = self._damage_labels[index][1]
            self.canvas.blit(label, label.get_rect(topright=(right, 638)))
            for stock in range(self.max_stocks):
                x = right - (self.max_stocks - stock - 1) * 13
                shape = ((x, 614), (x + 5, 619), (x, 624), (x - 5, 619))
                draw.polygon(self.canvas, color if stock < pose.stocks else LINE, shape,
                             0 if stock < pose.stocks else 1)
            show_barrier = bool(character.attacks["down_special"].barrier)
            status = (("BARRIER", not pose.barrier_cooldown or bool(pose.barrier_ticks)), ("UP", pose.recovery_available))
            status_x = right
            for name, ready in (status if show_barrier else status[1:]):
                label = self.special_labels[name, ready]
                self.canvas.blit(label, label.get_rect(topright=(status_x, 703)))
                draw.circle(self.canvas, color if ready else LINE, (status_x - label.get_width() - 6, 708), 2)
                status_x -= label.get_width() + 20

        if snapshot.remaining_ticks is None:
            label = "NO TIME LIMIT"
        else:
            seconds = (snapshot.remaining_ticks + SIMULATION_HZ - 1) // SIMULATION_HZ
            minutes, seconds = divmod(seconds, 60)
            label = f"{minutes:02}:{seconds:02}"
        if self._timer_badge is None or label != self._timer_label:
            self._timer_badge = self.fonts[22].render(label, True, PAPER)
            self._timer_label = label
        self.canvas.blit(self._timer_badge, self._timer_badge.get_rect(midtop=(640, 649 if len(self.lineup) == 2 else 110)))

    def advance_animations(self, snapshot: Snapshot) -> None:
        winner = snapshot.result.winner if snapshot.result else None
        for index, (animator, pose) in enumerate(zip(self.animations, snapshot.fighters)):
            animator.advance(pose, victory=index == winner and not pose.respawn_ticks and bool(pose.stocks))

    def reset_animations(self) -> None:
        for animator in self.animations:
            animator.reset()
        self.go_ticks = 0
        self.camera = ArenaCamera()

    def _draw_fighter(self, index: int, old_pose: FighterPose, pose: FighterPose, tick: int, alpha: float) -> None:
        if not pose.stocks:
            return
        character = self.lineup[index]
        color = character.color
        sample = self.animations[index].sample
        if pose.respawn_ticks:
            x, feet = map(round, self.stage.spawns[index])
            if sample.clip == "respawn":
                sample.sprite.draw(self.canvas, (x, feet))
            draw.circle(self.canvas, color, (x, feet - 31), 13 + pose.respawn_ticks % 12, 2)
            self.canvas.blit(self.respawning_text, self.respawning_text.get_rect(midbottom=(x, feet - 62)))
            return

        x, feet = pose_position(old_pose, pose, alpha)
        if pose.invincibility_ticks and tick % 12 < 8:
            draw.ellipse(self.canvas, color, (x - 28, feet - 71, 56, 71), 2)
        if pose.attack_phase == "startup":
            draw.circle(self.canvas, color, (x + pose.attack_facing * 17, feet - 36), 3 + pose.attack_frame // 3, 1)
        if pose.attack_phase == "active":
            draw_special_trail(self.canvas, (x, feet), pose.attack_facing, pose.attack_effect, tick, color)
        sample.sprite.draw(self.canvas, (x, feet))
        if pose.barrier_ticks:
            draw_barrier(self.canvas, (x, feet - 32), pose.barrier_ticks, tick, color)
        if pose.frost_ticks:
            draw.arc(self.canvas, (170, 225, 253), (x - 22, feet - 25, 44, 24), 0.4, 3.0, 2)
            draw.circle(self.canvas, (217, 247, 255), (x + 22, feet - 30 - tick % 12), 2)
        if pose.action == Action.SHIELD:
            draw.ellipse(self.canvas, GUARD_COLOR, (x - 29, feet - 64, 58, 64), 3)
            draw.arc(self.canvas, PAPER, (x - 25, feet - 60, 50, 56), 0.7, 2.3, 2)
        elif pose.dodge_invincible:
            draw.arc(self.canvas, PAPER, (x - 25, feet - 42, 50, 38), 0.3, 2.9, 2)
        if pose.action == Action.SHIELD or pose.shield < 99:
            draw.rect(self.canvas, INK, (x - 22, feet - 71, 44, 4))
            draw.rect(self.canvas, GUARD_COLOR, (x - 22, feet - 71, round(44 * pose.shield / 100), 4))
        # Tags are painted after the world crop, so their size stays fixed.

    def _draw_player_tags(self, previous: Snapshot, current: Snapshot, alpha: float, crop: pygame.Rect) -> None:
        sx, sy = VIEW_SIZE[0] / crop.width, VIEW_SIZE[1] / crop.height
        for index, (before, now) in enumerate(zip(previous.fighters, current.fighters)):
            if not now.stocks or now.respawn_ticks:
                continue
            x, feet = pose_position(before, now, alpha)
            x, feet = round((x - crop.x) * sx), round((feet - crop.y) * sy)
            tag = self.tags[index]
            if 28 <= x <= 1252 and 108 <= feet <= 636:
                self.canvas.blit(tag, tag.get_rect(midbottom=(x, max(128, feet - round(77 * sy)))))
                continue
            pos = (min(1200, max(80, x)), min(610, max(131, feet)))
            dx = -1 if x < 28 else 1 if x > 1252 else 0
            dy = -1 if feet < 108 else 1 if feet > 636 else 0
            color = self.lineup[index].color
            px, py = pos
            tip = px + dx * (tag.get_width() // 2 + 12), py + dy * 18
            draw.polygon(self.canvas, color, (tip, (tip[0] - 8 * dx + 5 * dy, tip[1] - 8 * dy - 5 * dx),
                                             (tip[0] - 8 * dx - 5 * dy, tip[1] - 8 * dy + 5 * dx)))
            self.canvas.blit(tag, tag.get_rect(center=pos))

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

    def _draw_results(self, snapshot: Snapshot) -> None:
        result = snapshot.result
        if result is None:
            self._results_panel = None
            return
        if self._results_panel is None:
            overlay = pygame.Surface(VIEW_SIZE, pygame.SRCALPHA)
            overlay.fill((5, 10, 18, 156))
            bounds = (382, 208, 516, 407)
            draw.rect(overlay, PANEL, bounds, border_radius=12)
            draw.rect(overlay, LINE, bounds, 2, border_radius=12)

            def centered(text: str, size: int, color: tuple[int, int, int], y: int) -> None:
                label = self.fonts[size].render(text, True, color)
                overlay.blit(label, label.get_rect(midtop=(640, y)))

            centered("TIME UP" if result.reason == "time" else "STOCK MATCH COMPLETE", 19, MUTED, 228)
            if result.winner is None:
                centered("DRAW", 50, PAPER, 254)
            else:
                winner = self.lineup[result.winner]
                name = self.names[result.winner] if self.names else f"P{result.winner + 1} · {winner.name}"
                centered(f"{name.upper()} WINS", 35, winner.color, 260)
            draw.line(overlay, LINE, (432, 305), (848, 305))

            def score(index):
                fighter = snapshot.fighters[index]
                return (fighter.stocks, -fighter.damage) if fighter.stocks else (0, fighter.eliminated_tick or 0)

            order = sorted(range(len(snapshot.fighters)), key=score, reverse=True)
            rank = 1
            for row, index in enumerate(order):
                fighter = snapshot.fighters[index]
                character = self.lineup[index]
                if row and score(index) != score(order[row - 1]):
                    rank = row + 1
                name = self.names[index] if self.names else f"P{index + 1} · {character.name}"
                line = f"#{rank}  {name}  /  {fighter.stocks} STOCK  /  {fighter.knockouts} KO  /  {fighter.falls} FALL"
                y = 323 + 49 * row
                centered(line, 22, character.color, y)
                centered(f"{fighter.damage_dealt:g}% DEALT   /   {fighter.damage_received:g}% TAKEN", 17, MUTED, y + 17)
            for rect, text in ((RESULT_REMATCH, "Rematch  /  Enter"), (RESULT_MENU, "Return to menu")):
                draw.rect(overlay, (26, 61, 78), rect, border_radius=5)
                centered_x, centered_y = rect.center
                label = self.fonts[22].render(text, True, PAPER)
                overlay.blit(label, label.get_rect(center=(centered_x, centered_y)))
            self._results_panel = overlay
        self.canvas.blit(self._results_panel, (0, 0))

    def draw(self, window: pygame.Surface, previous: Snapshot, current: Snapshot, alpha: float,
             fps: float | None = None, show_hitboxes: bool = False, network_status: str = "", *, elapsed: float = 0.0,
             dynamic_camera: bool = True, particles: bool = True, overlay=None) -> None:
        self.canvas.blit(self.backdrop, (0, 0))
        time = (current.tick + alpha) / SIMULATION_HZ
        if particles:
            palette = PALETTES.get(self.stage.id)
            tint = palette.trim if palette else (105, 159, 167)
            drift = 1 if self.stage.id == "frozen" else -1
            for x, y, speed in self.motes:
                draw.circle(self.canvas, tint, (x, 164 + int((y - 164 + drift * time * speed / 4) % 332)), 1)
        paint_vent(self.canvas, self.stage, current.hazard_phase, current.tick)

        for index, (old_pose, new_pose) in enumerate(zip(previous.fighters, current.fighters)):
            self._draw_fighter(index, old_pose, new_pose, current.tick, alpha)
        for index, box in current.hitboxes:
            character = self.lineup[index]
            if current.fighters[index].attack_effect not in ("flame_rise", "flame_dash", "geyser", "eruption", "water_whip"):
                draw_slash(self.canvas, box, character.color)
        for projectile in current.projectiles:
            character = self.lineup[projectile.owner]
            draw_projectile(self.canvas, projectile, character, current.tick)
        self.effects.draw(self.canvas, current.tick, alpha, self.lineup, particles)
        points = [(pose.x, pose.y - 36) for pose in current.fighters if pose.stocks and not pose.respawn_ticks]
        crop = pygame.Rect(self.camera.update(points, elapsed, dynamic_camera and not show_hitboxes))
        if crop.size != VIEW_SIZE:
            pygame.transform.smoothscale(self.canvas.subsurface(crop), VIEW_SIZE, self.zoomed)
            self.canvas.blit(self.zoomed, (0, 0))
        self.canvas.blit(self.hud, (0, 0))
        self._draw_player_tags(previous, current, alpha, crop)
        self._match_hud(current)
        if show_hitboxes:
            self._draw_collision_debug(current)
        self._draw_results(current)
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
            image = self.countdown_labels[label]
            rect = image.get_rect(center=(640, 333))
            draw.rect(self.canvas, PANEL, rect.inflate(50, 15), border_radius=12)
            self.canvas.blit(image, rect)
        if network_status:
            label = self.fonts[19].render(network_status, True, PAPER, INK)
            self.canvas.blit(label, label.get_rect(midtop=(640, 190)))

        if fps is not None:
            value = round(fps)
            if self._fps_badge is None or value != self._fps_value:
                self._fps_badge = self.fonts[22].render(f"{value} FPS", True, PAPER, PANEL)
                self._fps_value = value
            window_pos = self._fps_badge.get_rect(topright=(1232, 111))
            self.canvas.blit(self._fps_badge, window_pos)

        if overlay:
            overlay(self.canvas)

        viewport = fit_view(window.get_size())
        if viewport.size == VIEW_SIZE:
            output = self.canvas
        else:
            if self.scaled is None or self.scaled.get_size() != viewport.size:
                self.scaled = pygame.Surface(viewport.size).convert(self.canvas)
            pygame.transform.smoothscale(self.canvas, viewport.size, self.scaled)
            output = self.scaled
        if viewport.size != window.get_size():
            window.fill(INK)
        window.blit(output, viewport)
