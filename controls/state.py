"""A player's held buttons and edges for a single simulation tick."""

from dataclasses import dataclass
from enum import IntFlag, auto


class Button(IntFlag):
    NONE = 0
    LEFT = auto()
    RIGHT = auto()
    UP = auto()
    DOWN = auto()
    JUMP = auto()
    ATTACK = auto()
    SPECIAL = auto()
    SHIELD = auto()
    GRAB = auto()
    AWAKEN = auto()


@dataclass(frozen=True)
class InputState:
    held: Button = Button.NONE
    pressed: Button = Button.NONE
    released: Button = Button.NONE

    def is_held(self, button: Button) -> bool:
        return bool(self.held & button)

    def just_pressed(self, button: Button) -> bool:
        return bool(self.pressed & button)

    def just_released(self, button: Button) -> bool:
        return bool(self.released & button)

    @property
    def horizontal(self) -> int:
        return int(self.is_held(Button.RIGHT)) - int(self.is_held(Button.LEFT))
