"""Translate Pygame keyboard events into per-player tick inputs."""

from pathlib import Path

import pygame

from controls.state import Button, InputState
from core.config import DATA_DIR
from core.settings import read_json_object

CONTROLS_PATH = DATA_DIR / "controls.json"
RESERVED_KEYS = {pygame.K_ESCAPE, pygame.K_F2, pygame.K_F3, pygame.K_F4, pygame.K_F11,
                 pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_PERIOD}
DEFAULTS = (
    dict(left="a", right="d", up="w", down="s", jump="w", attack="f", special="g", shield="h", grab="r", awaken="q"),
    dict(left="left", right="right", up="up", down="down", jump="up", attack="j", special="k", shield="l", grab="u", awaken="o"),
    dict(left="z", right="c", up="x", down="v", jump="x", attack="b", special="n", shield="m", grab="t", awaken="/"),
    dict(left="[4]", right="[6]", up="[8]", down="[5]", jump="[8]", attack="[1]", special="[2]", shield="[3]", grab="[7]", awaken="[0]"),
)


def load_bindings(path: Path = CONTROLS_PATH, count: int = 2) -> tuple[dict[Button, int], ...]:
    values = read_json_object(path)
    bindings = []
    for index, defaults in enumerate(DEFAULTS[:count], start=1):
        overrides = values.get(f"player{index}", {})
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
        bindings.append(player)
    return tuple(bindings)


class Keyboard:
    def __init__(self, bindings: tuple[dict[Button, int], ...]) -> None:
        self._actions_by_key: list[dict[int, Button]] = []
        for player in bindings:
            actions: dict[int, Button] = {}
            for button, key in player.items():
                actions[key] = actions.get(key, Button.NONE) | button
            self._actions_by_key.append(actions)
        self._held = [Button.NONE for _ in bindings]
        self._pressed = self._held.copy()
        self._released = self._held.copy()

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.WINDOWFOCUSLOST:
            self.clear()
        elif event.type in (pygame.KEYDOWN, pygame.KEYUP):
            for index, keys in enumerate(self._actions_by_key):
                buttons = keys.get(event.key, Button.NONE)
                if event.type == pygame.KEYDOWN:
                    if getattr(event, "repeat", False):
                        continue
                    self._pressed[index] |= buttons & ~self._held[index]
                    self._held[index] |= buttons
                else:
                    self._released[index] |= buttons & self._held[index]
                    self._held[index] &= ~buttons

    def clear(self) -> None:
        for index, held in enumerate(self._held):
            self._released[index] |= held
            self._held[index] = self._pressed[index] = Button.NONE

    def take_inputs(self) -> tuple[InputState, ...]:
        """Consume edges once, even if several simulation ticks run this frame."""
        inputs = tuple(InputState(*values) for values in zip(self._held, self._pressed, self._released))
        for index in range(len(inputs)):
            self._pressed[index] = self._released[index] = Button.NONE
        return inputs
