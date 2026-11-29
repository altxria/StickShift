"""Translate Pygame keyboard events into per-player tick inputs."""

from pathlib import Path

import pygame

from controls.state import Button, InputState
from core.config import DATA_DIR
from core.settings import read_json_object

CONTROLS_PATH = DATA_DIR / "controls.json"
FRAME_STEP_KEY = pygame.K_F8
RESERVED_KEYS = {pygame.K_ESCAPE, pygame.K_F2, pygame.K_F3, pygame.K_F4, pygame.K_F11,
                 pygame.K_RETURN, pygame.K_KP_ENTER, FRAME_STEP_KEY}
DEFAULTS = (
    dict(left="a", right="d", up="w", down="s", jump="w", attack="f", special="g", shield="h", grab="r", awaken="q", fighter_grab="e"),
    dict(left="left", right="right", up="up", down="down", jump="up", attack="j", special="k", shield="l", grab="u", awaken="o", fighter_grab="i"),
    dict(left="z", right="c", up="x", down="v", jump="x", attack="b", special="n", shield="m", grab="t", awaken="/", fighter_grab=","),
    dict(left="[4]", right="[6]", up="[8]", down="[5]", jump="[8]", attack="[1]", special="[2]", shield="[3]", grab="[7]", awaken="[0]", fighter_grab="[9]"),
)
SOLO_DEFAULTS = dict(DEFAULTS[0], attack=",", special=".", shield="/", grab="k", fighter_grab="l", awaken=";")
ARROW_LABELS = {pygame.K_LEFT: "←", pygame.K_RIGHT: "→", pygame.K_UP: "↑", pygame.K_DOWN: "↓"}
KEY_LABELS = {pygame.K_RSHIFT: "R Shift", pygame.K_RCTRL: "R Ctrl"}


def key_label(key: int, *, arrows: bool = False) -> str:
    if key in ARROW_LABELS:
        return ARROW_LABELS[key] if arrows else pygame.key.name(key).title()
    return KEY_LABELS.get(key, pygame.key.name(key).upper())


def _load_player(defaults: dict, overrides) -> dict[Button, int]:
    if not isinstance(overrides, dict):
        overrides = {}
    player = {}
    for action, default in defaults.items():
        key_name = overrides.get("item", overrides.get(action)) if action == "grab" else overrides.get(action)
        try:
            key = pygame.key.key_code(key_name) if isinstance(key_name, str) else None
        except ValueError:
            key = None
        if not key or key in RESERVED_KEYS:
            key = pygame.key.key_code(default)
        player[Button[action.upper()]] = key
    return player


def load_bindings(path: Path = CONTROLS_PATH, count: int = 2) -> tuple[dict[Button, int], ...]:
    values = read_json_object(path)
    return tuple(_load_player(defaults, values.get(f"player{index}"))
                 for index, defaults in enumerate(DEFAULTS[:count], start=1))


def load_solo_binding(path: Path = CONTROLS_PATH) -> dict[Button, int]:
    return _load_player(SOLO_DEFAULTS, read_json_object(path).get("solo"))


class Keyboard:
    def __init__(self, bindings: tuple[dict[Button, int], ...]) -> None:
        self._actions_by_key: list[dict[int, Button]] = []
        for player in bindings:
            actions: dict[int, Button] = {}
            for button, key in player.items():
                actions[key] = actions.get(key, Button.NONE) | button
            self._actions_by_key.append(actions)
        self._keys_down: set[int] = set()
        self._held = [Button.NONE for _ in bindings]
        self._pressed = self._held.copy()
        self._released = self._held.copy()

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.WINDOWFOCUSLOST:
            self.clear()
        elif event.type in (pygame.KEYDOWN, pygame.KEYUP):
            if event.type == pygame.KEYDOWN:
                if getattr(event, "repeat", False) or event.key in self._keys_down:
                    return
                self._keys_down.add(event.key)
            else:
                self._keys_down.discard(event.key)
            for index, keys in enumerate(self._actions_by_key):
                held = self._held[index]
                if event.type == pygame.KEYDOWN:
                    updated = held | keys.get(event.key, Button.NONE)
                else:
                    updated = Button.NONE
                    for key in self._keys_down:
                        updated |= keys.get(key, Button.NONE)
                self._pressed[index] |= updated & ~held
                self._released[index] |= held & ~updated
                self._held[index] = updated

    def clear(self) -> None:
        self._keys_down.clear()
        for index, held in enumerate(self._held):
            self._released[index] |= held
            self._held[index] = self._pressed[index] = Button.NONE

    def take_inputs(self) -> tuple[InputState, ...]:
        """Consume edges once, even if several simulation ticks run this frame."""
        inputs = tuple(InputState(*values) for values in zip(self._held, self._pressed, self._released))
        for index in range(len(inputs)):
            self._pressed[index] = self._released[index] = Button.NONE
        return inputs
