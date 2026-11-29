"""Preview character sprites and their foot anchor without launching a match."""

import argparse
from pathlib import Path

import pygame

from characters import ROSTER
from core.config import ASSET_DIR, DATA_DIR, SIMULATION_HZ
from rendering.animation import AnimationController
from rendering.placeholder_sprites import load_placeholders
from rendering.spritesheet import SpriteLoader

BACKGROUND = (15, 25, 40)
PAPER = (231, 245, 243)
ACCENT = (121, 221, 214)
ZOOM_LEVELS = (0.25, 0.5, 1, 2, 3, 4, 6)


def preview(character: str, config: Path, requested: str, frame_limit: int | None) -> int:
    window = pygame.display.set_mode((900, 600))
    pygame.display.set_caption(f"StickShift Sprite Preview | {character.title()}")
    title = pygame.font.Font(None, 37)
    font = pygame.font.Font(None, 24)
    clock = pygame.time.Clock()
    loader = SpriteLoader()
    bundled = load_placeholders(loader, ASSET_DIR / "characters" / character)
    custom = loader.load(config)
    for warning in loader.warnings:
        print(warning)
    bank = AnimationController(custom, bundled, pygame.Surface((1, 1), pygame.SRCALPHA))
    names = sorted(custom.keys() | bundled.keys() | {requested})
    current = names.index(requested)
    if bank.resolve(requested)[1] is None:
        print(f"No sprite clips found for {character}. Check {config} and its PNG paths.")
        return 1
    attack_timings = {move.animation: (move.startup, move.active, move.recovery)
                      for move in ROSTER[character].attacks.values()}
    attack_timings.update(attack=attack_timings["neutral_attack"], special=attack_timings["neutral_special"])

    playing, running = True, True
    facing, age, manual_frame = 1, 0, 0
    adjustment = pygame.Vector2()
    floor = (450, 426)
    scaled = None
    last_surface = None
    zoom_index = 4
    last_zoom = None
    frames = 0
    def selected_clip():
        name = names[current]
        selected, clip = bank.resolve(name)
        assert clip is not None  # Names are loaded clips or a resolvable requested name.
        timing = attack_timings.get(name)
        length = sum(timing) if timing is not None and clip.phase_frames is not None else None
        return name, selected, clip, timing, length

    name, selected, clip, timing, length = selected_clip()
    while running and (frame_limit is None or frames < frame_limit):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key == pygame.K_SPACE:
                    manual_frame = clip.frame_index(age, timing) if playing else manual_frame
                    playing = not playing
                    if playing:
                        age = 0
                elif event.key in (pygame.K_UP, pygame.K_DOWN):
                    current = (current + (1 if event.key == pygame.K_DOWN else -1)) % len(names)
                    age, manual_frame = 0, 0
                    name, selected, clip, timing, length = selected_clip()
                elif event.key in (pygame.K_LEFT, pygame.K_RIGHT):
                    if playing:
                        manual_frame = clip.frame_index(age, timing)
                    playing = False
                    manual_frame = (manual_frame + (1 if event.key == pygame.K_RIGHT else -1)) % len(clip.frames)
                elif event.key == pygame.K_f:
                    facing *= -1
                elif event.key in (pygame.K_EQUALS, pygame.K_KP_PLUS, pygame.K_MINUS, pygame.K_KP_MINUS):
                    direction = 1 if event.key in (pygame.K_EQUALS, pygame.K_KP_PLUS) else -1
                    zoom_index = max(0, min(len(ZOOM_LEVELS) - 1, zoom_index + direction))
                elif event.key == pygame.K_HOME:
                    adjustment.update(0, 0)
                elif event.key in (pygame.K_w, pygame.K_a, pygame.K_s, pygame.K_d):
                    adjustment.x += int(event.key == pygame.K_d) - int(event.key == pygame.K_a)
                    adjustment.y += int(event.key == pygame.K_s) - int(event.key == pygame.K_w)

        index = clip.frame_index(age, timing) if playing else manual_frame
        frame = clip.frame(index, facing)
        width, height = frame.surface.get_size()
        zoom = min(ZOOM_LEVELS[zoom_index], 2048 / max(width, height))
        if frame.surface is not last_surface or zoom != last_zoom:
            scaled = pygame.transform.scale(frame.surface, (max(1, round(width * zoom)), max(1, round(height * zoom))))
            last_surface, last_zoom = frame.surface, zoom
        x, y = (round(anchor + (offset + extra) * zoom)
                for anchor, offset, extra in zip(floor, frame.offset, adjustment))
        window.fill(BACKGROUND)
        window.set_clip(pygame.Rect(24, 113, 852, 362))
        for grid_x in range(30, 900, 30):
            pygame.draw.line(window, (26, 40, 56), (grid_x, 113), (grid_x, 475))
        for grid_y in range(126, 475, 30):
            pygame.draw.line(window, (26, 40, 56), (24, grid_y), (876, grid_y))
        pygame.draw.line(window, ACCENT, (24, floor[1]), (876, floor[1]))
        pygame.draw.line(window, (55, 91, 107), (floor[0], 113), (floor[0], 475))
        window.blit(scaled, (x, y))
        pygame.draw.circle(window, ACCENT, floor, 5, 1)
        window.set_clip(None)

        def label(text: str, y_pos: int, large: bool = False) -> None:
            window.blit((title if large else font).render(text, True, PAPER), (24, y_pos))

        label(f"{character.upper()}  /  SPRITE PREVIEW", 24, True)
        source = "custom" if selected in custom else "bundled"
        clip_label = name if name == selected else f"{name} -> {selected}"
        playback = f"attack tick {age}/{length - 1}" if length is not None and playing else f"{clip.fps:g} FPS"
        label(f"{clip_label}  /  {source}  /  frame {index} of {len(clip.frames) - 1}  /  {playback}", 72)
        label(f"Facing {'right' if facing > 0 else 'left'}  /  draw offset {frame.offset}  /  trial nudge "
              f"({int(adjustment.x)}, {int(adjustment.y)}) screen px before zoom", 490)
        label("Up/Down clip   Left/Right frame   Space play/pause   F flip", 528)
        label(f"WASD trial nudge   Home clear nudge   +/- zoom ({zoom:g}x)   Esc quit", 557)
        pygame.display.flip()
        if playing:
            age = (age + 1) % length if length is not None else age + 1
        clock.tick(SIMULATION_HZ)
        frames += 1
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("character", choices=tuple(ROSTER))
    parser.add_argument("--config", type=Path, help="preview an alternate JSON file")
    parser.add_argument("--clip", default="idle", help="animation identifier to preview first")
    parser.add_argument("--frames", type=int, help="exit after rendering this many frames (smoke test)")
    args = parser.parse_args()
    if args.frames is not None and args.frames < 1:
        parser.error("--frames must be at least 1")
    pygame.display.init()
    pygame.font.init()
    try:
        return preview(args.character, args.config or DATA_DIR / "animations" / f"{args.character}.json",
                       args.clip, args.frames)
    finally:
        pygame.quit()


if __name__ == "__main__":
    raise SystemExit(main())
