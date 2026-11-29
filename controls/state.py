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
    FIGHTER_GRAB = auto()


DIRECTION_BUTTONS = Button.LEFT | Button.RIGHT | Button.UP | Button.DOWN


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

    def with_pending(self, pending: "InputState") -> "InputState":
        """Merge unconsumed edges, pairing a Special press with its original aim."""
        held = self.held
        if pending.just_pressed(Button.SPECIAL) and not self.just_pressed(Button.SPECIAL):
            held = (held & ~DIRECTION_BUTTONS) | (pending.held & DIRECTION_BUTTONS)
        return InputState(held, self.pressed | pending.pressed, self.released | pending.released)
