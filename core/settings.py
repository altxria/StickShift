"""Load and save local settings without requiring a config file to launch."""

import json
import logging
from dataclasses import asdict, dataclass
from pathlib import Path

from core.browser import IS_BROWSER, store, stored
from core.config import DATA_DIR, VIEW_SIZE

SETTINGS_PATH = DATA_DIR / "settings.json"
DEFAULT_SOLO_KEYBOARD = "punctuation"
MIN_RESOLUTION = (640, 360)
MAX_RESOLUTION = (7680, 4320)
logger = logging.getLogger(__name__)


def read_json_object(path: Path) -> dict:
    """Read an optional JSON object; a damaged config is not fatal."""
    try:
        # Pygbag's trimmed Python has UTF-8 but may omit the separate BOM codec.
        value = json.loads(path.read_text(encoding="utf-8").removeprefix("\ufeff"))
        if not isinstance(value, dict):
            raise ValueError("expected a JSON object")
        return value
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as error:
        logger.warning("Ignoring %s: %s", path, error)
        return {}


@dataclass(frozen=True)
class Settings:
    resolution: tuple[int, int] = VIEW_SIZE
    fullscreen: bool = False
    render_fps: int = 60  # 0 means no cap.
    show_fps: bool = False
    show_hitboxes: bool = False
    dynamic_camera: bool = True
    particles: bool = True
    screen_shake: bool = True
    master_volume: int = 85
    music_volume: int = 65
    effects_volume: int = 85
    solo_keyboard: str = DEFAULT_SOLO_KEYBOARD

    @classmethod
    def load(cls, path: Path = SETTINGS_PATH) -> "Settings":
        values = read_json_object(path)
        if IS_BROWSER:
            try:
                saved = json.loads(stored("settings") or "{}")
                if isinstance(saved, dict):
                    values.update(saved)
            except ValueError:
                pass
            # Browser debug overlays are session-only; ignore flags saved by older builds.
            values.pop("show_fps", None)
            values.pop("show_hitboxes", None)
        defaults = cls()
        resolution = values.get("resolution")
        if (
            isinstance(resolution, list)
            and len(resolution) == 2
            and all(
                type(dimension) is int and low <= dimension <= high
                for dimension, low, high in zip(resolution, MIN_RESOLUTION, MAX_RESOLUTION)
            )
        ):
            window_size = tuple(resolution)
        else:
            window_size = defaults.resolution
        fps = values.get("render_fps")
        fullscreen = values.get("fullscreen")
        show_fps = values.get("show_fps")
        show_hitboxes = values.get("show_hitboxes")
        dynamic_camera = values.get("dynamic_camera")
        particles = values.get("particles")
        screen_shake = values.get("screen_shake")

        def volume(key: str) -> int:
            value = values.get(key)
            return value if type(value) is int and 0 <= value <= 100 else getattr(defaults, key)

        return cls(
            resolution=window_size,
            fullscreen=fullscreen if isinstance(fullscreen, bool) else defaults.fullscreen,
            render_fps=fps if type(fps) is int and (fps == 0 or 15 <= fps <= 240) else defaults.render_fps,
            show_fps=show_fps if isinstance(show_fps, bool) else defaults.show_fps,
            show_hitboxes=show_hitboxes if isinstance(show_hitboxes, bool) else defaults.show_hitboxes,
            dynamic_camera=dynamic_camera if isinstance(dynamic_camera, bool) else defaults.dynamic_camera,
            particles=particles if isinstance(particles, bool) else defaults.particles,
            screen_shake=screen_shake if isinstance(screen_shake, bool) else defaults.screen_shake,
            master_volume=volume("master_volume"), music_volume=volume("music_volume"),
            effects_volume=volume("effects_volume"),
            # The old arrow-based "split" preset becomes the new default.
            solo_keyboard="classic" if values.get("solo_keyboard") == "classic" else defaults.solo_keyboard,
        )

    def save(self, path: Path = SETTINGS_PATH) -> None:
        values = asdict(self)
        if IS_BROWSER:
            del values["show_fps"], values["show_hitboxes"]
            store("settings", json.dumps(values))
            return
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            temporary = path.with_suffix(".tmp")
            temporary.write_text(json.dumps(values, indent=2) + "\n", encoding="utf-8")
            temporary.replace(path)
        except OSError as error:
            logger.warning("Could not save %s: %s", path, error)
