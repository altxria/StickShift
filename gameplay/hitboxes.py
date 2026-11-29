"""Floating-point rectangles in world space; independent of sprites and Pygame."""

from dataclasses import dataclass
from math import inf


@dataclass(frozen=True)
class Box:
    x: float
    y: float
    width: float
    height: float

    @property
    def right(self) -> float:
        return self.x + self.width

    @property
    def bottom(self) -> float:
        return self.y + self.height

    @property
    def center(self) -> tuple[float, float]:
        return self.x + self.width / 2, self.y + self.height / 2

    def overlaps(self, other: "Box") -> bool:
        return self.x < other.right and self.right > other.x and self.y < other.bottom and self.bottom > other.y

    def at(self, x: float, y: float, facing: int) -> "Box":
        offset = self.x if facing > 0 else -self.right
        return Box(x + offset, y + self.y, self.width, self.height)


def sweep_time(box: Box, dx: float, dy: float, target: Box) -> float | None:
    """First point in a step when a translating box touches a target."""
    if box.overlaps(target):
        return 0.0
    enter, leave = -inf, inf
    for low, high, wall_low, wall_high, delta in (
        (box.x, box.right, target.x, target.right, dx), (box.y, box.bottom, target.y, target.bottom, dy)
    ):
        if not delta:
            if low >= wall_high or high <= wall_low:
                return None
            continue
        start, end = sorted(((wall_low - high) / delta, (wall_high - low) / delta))
        enter, leave = max(enter, start), min(leave, end)
    return enter if 0 <= enter <= 1 and enter < leave else None
