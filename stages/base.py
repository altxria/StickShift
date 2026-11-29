"""Collision, spawns, and blast boundaries for an arena."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Platform:
    x: int
    y: int
    width: int
    height: int
    one_way: bool = False

    @property
    def right(self) -> int:
        return self.x + self.width

    @property
    def bottom(self) -> int:
        return self.y + self.height


@dataclass(frozen=True)
class Stage:
    name: str
    main: Platform
    floating: tuple[Platform, ...]
    spawns: tuple[tuple[float, float], ...]
    blast_left: float
    blast_right: float
    blast_top: float
    blast_bottom: float

    @property
    def platforms(self) -> tuple[Platform, ...]:
        return (self.main, *self.floating)

    def outside_blast_zone(self, x: float, y: float) -> bool:
        return not (self.blast_left <= x <= self.blast_right and self.blast_top <= y <= self.blast_bottom)
