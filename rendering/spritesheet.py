"""Load data-driven PNG animations and cache their scaled, mirrored frames."""

from dataclasses import dataclass
from pathlib import Path

import pygame

from core.config import SIMULATION_HZ
from core.settings import read_json_object

PHASES = ("startup", "active", "recovery")
MAX_FRAMES = 512
MAX_RENDER_SIZE = 2048


@dataclass(frozen=True)
class SpriteFrame:
    surface: pygame.Surface
    offset: tuple[int, int]

    def draw(self, target: pygame.Surface, feet: tuple[int, int]) -> None:
        target.blit(self.surface, (feet[0] + self.offset[0], feet[1] + self.offset[1]))


@dataclass(frozen=True)
class Clip:
    frames: tuple[tuple[SpriteFrame, SpriteFrame], ...]  # Right, then left.
    fps: float
    loop: bool
    # None uses FPS. An empty tuple fits the whole clip to the whole attack.
    phase_frames: tuple[tuple[int, int], ...] | None = None

    def frame_index(self, age: int, attack_timing: tuple[int, int, int] | None = None) -> int:
        age = max(0, age)
        count = len(self.frames)
        if attack_timing is not None and sum(attack_timing) > 0 and self.phase_frames is not None:
            if not self.phase_frames:
                return min(count - 1, age * count // sum(attack_timing))
            for duration, (start, length) in zip(attack_timing, self.phase_frames):
                if age < duration:
                    return start + age * length // duration
                age -= duration
            start, length = self.phase_frames[-1]
            return start + length - 1
        index = int(age * self.fps / SIMULATION_HZ)
        return index % count if self.loop else min(index, count - 1)

    def frame(self, index: int, facing: int) -> SpriteFrame:
        return self.frames[index][facing < 0]


def _integer(value: object, label: str, minimum: int) -> int:
    if type(value) is not int or value < minimum:
        raise ValueError(f"{label} must be an integer >= {minimum}")
    return value


def _number(value: object, label: str, low: float, high: float) -> float:
    if type(value) not in (int, float) or not low <= value <= high:
        raise ValueError(f"{label} must be between {low} and {high}")
    return float(value)


def _vector(value: object, label: str) -> tuple[float, float]:
    if not isinstance(value, (tuple, list)) or len(value) != 2:
        raise ValueError(f"{label} must be [x, y]")
    return tuple(_number(component, label, -16384, 16384) for component in value)


def _rectangles(spec: dict, defaults: dict, size: tuple[int, int]) -> list[tuple[int, int, int, int]]:
    frames = spec.get("frames")
    if isinstance(frames, list):
        if not 1 <= len(frames) <= MAX_FRAMES:
            raise ValueError(f"frames must contain 1–{MAX_FRAMES} rectangles")
        rectangles = []
        for rect in frames:
            if not isinstance(rect, list) or len(rect) != 4:
                raise ValueError("each frame rectangle must be [x, y, width, height]")
            x, y, width, height = (_integer(value, "rectangle", minimum)
                                   for value, minimum in zip(rect, (0, 0, 1, 1)))
            rectangles.append((x, y, width, height))
        return rectangles

    count = _integer(frames, "frames", 1)
    if count > MAX_FRAMES:
        raise ValueError(f"frames must not exceed {MAX_FRAMES}")
    width = _integer(spec.get("frame_width", defaults.get("frame_width")), "frame_width", 1)
    height = _integer(spec.get("frame_height", defaults.get("frame_height")), "frame_height", 1)
    row = _integer(spec.get("row", 0), "row", 0)
    column = _integer(spec.get("column", 0), "column", 0)
    columns = _integer(spec.get("columns", defaults.get("columns", size[0] // width)), "columns", 1)
    if column >= columns or columns > size[0] // width:
        raise ValueError("grid columns fall outside the sheet")
    start = row * columns + column
    return [(cell % columns * width, cell // columns * height, width, height) for cell in range(start, start + count)]


def _phase_ranges(spec: dict, frame_count: int) -> tuple[tuple[int, int], ...] | None:
    sync = spec.get("sync", "fps")
    if sync not in ("fps", "attack"):
        raise ValueError('sync must be "fps" or "attack"')
    spans = spec.get("phase_frames")
    if spans is None:
        return () if sync == "attack" else None
    if not isinstance(spans, dict) or set(spans) != set(PHASES):
        raise ValueError("phase_frames must contain startup, active, and recovery")
    ranges = []
    for phase in PHASES:
        span = spans[phase]
        if not isinstance(span, list) or len(span) != 2:
            raise ValueError(f"{phase} must be [first frame, count]")
        first = _integer(span[0], phase, 0)
        count = _integer(span[1], phase, 1)
        if first + count > frame_count:
            raise ValueError(f"{phase} refers to frames outside the clip")
        ranges.append((first, count))
    return tuple(ranges)


class SpriteLoader:
    """One cache can be shared by all characters for a game or preview session."""

    def __init__(self) -> None:
        self._sheets: dict[Path, pygame.Surface | None] = {}
        self._surfaces: dict[tuple, tuple[pygame.Surface, pygame.Surface]] = {}
        self.warnings: list[str] = []

    def load(self, path: Path) -> dict[str, Clip]:
        """Read JSON relative to its own directory; absent files are optional."""
        config = read_json_object(path)
        return self.load_config(config, path.parent, str(path))

    def load_config(self, config: dict, directory: Path, source: str = "sprite config") -> dict[str, Clip]:
        definitions = config.get("animations", {})
        if not isinstance(definitions, dict):
            self.warnings.append(f"{source}: animations must be an object")
            return {}
        clips = {}
        for name, spec in definitions.items():
            try:
                if not isinstance(spec, dict):
                    raise ValueError("animation must be an object")
                clips[name] = self._clip(directory, config, spec)
            except (OSError, ValueError, OverflowError, pygame.error) as error:
                self.warnings.append(f"{source} [{name}]: {error}")
        return clips

    def _clip(self, directory: Path, config: dict, spec: dict) -> Clip:
        filename = spec.get("sprite_sheet", config.get("sprite_sheet"))
        if not isinstance(filename, str) or Path(filename).suffix.lower() != ".png":
            raise ValueError("sprite_sheet must name a PNG file")
        path = (directory / filename).resolve()
        if path not in self._sheets:
            try:
                sheet = pygame.image.load(path)
                if pygame.display.get_surface() is not None:
                    sheet = sheet.convert_alpha()
                self._sheets[path] = sheet
            except (OSError, pygame.error):
                self._sheets[path] = None
        sheet = self._sheets[path]
        if sheet is None:
            raise ValueError(f"could not load {path}")

        rectangles = _rectangles(spec, config, sheet.get_size())
        scale = _number(spec.get("scale", config.get("scale", 1)), "scale", 0.01, 8)
        fps = _number(spec.get("fps", 12), "fps", 0.1, SIMULATION_HZ)
        loop = spec.get("loop", True)
        if type(loop) is not bool:
            raise ValueError("loop must be true or false")
        offset = _vector(spec.get("offset", (0, 0)), "offset")
        anchor = spec.get("anchor", config.get("anchor"))
        if anchor is not None:
            anchor = _vector(anchor, "anchor")
        overrides = spec.get("frame_overrides", {})
        if not isinstance(overrides, dict) or not overrides.keys() <= {str(i) for i in range(len(rectangles))}:
            raise ValueError("frame_overrides must use zero-based frame indices as keys")
        spans = _phase_ranges(spec, len(rectangles))
        frames = []
        bounds = sheet.get_rect()
        for index, rect in enumerate(rectangles):
            _, _, width, height = rect
            if any(value > 2_147_483_647 for value in rect) or rect[0] + width > bounds.width or rect[1] + height > bounds.height:
                raise ValueError(f"frame {index} rectangle {rect} is outside the sheet")
            override = overrides.get(str(index), {})
            if not isinstance(override, dict):
                raise ValueError(f"frame_overrides[{index}] must be an object")
            foot_x, foot_y = _vector(override.get("anchor", anchor or (width / 2, height)), "frame anchor")
            dx, dy = _vector(override.get("offset", (0, 0)), "frame offset")
            size = max(1, round(width * scale)), max(1, round(height * scale))
            if max(size) > MAX_RENDER_SIZE:
                raise ValueError(f"frame {index} exceeds {MAX_RENDER_SIZE} rendered pixels on one axis")
            # Use the actual rounded size ratios so the anchor follows scaled content.
            right_x = round((offset[0] + dx - foot_x) * size[0] / width)
            top = round((offset[1] + dy - foot_y) * size[1] / height)
            key = path, rect, size
            if key not in self._surfaces:
                image = sheet.subsurface(rect).copy()
                if size != (width, height):
                    image = pygame.transform.scale(image, size)
                self._surfaces[key] = image, pygame.transform.flip(image, True, False)
            right, left = self._surfaces[key]
            frames.append((SpriteFrame(right, (right_x, top)), SpriteFrame(left, (-size[0] - right_x, top))))
        return Clip(tuple(frames), fps, loop, spans)
