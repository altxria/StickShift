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
class Vent:
    x: int
    width: int = 108
    height: int = 96
    period: int = 420
    warning: int = 65
    active: int = 30

    def phase(self, tick: int) -> str:
        step = tick % self.period
        if step >= self.period - self.active:
            return "active"
        if step >= self.period - self.active - self.warning:
            return "warning"
        return ""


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
    id: str = "battlefield"
    theme: str = "Ancient stone above the mountains"
    vent: Vent | None = None

    @property
    def platforms(self) -> tuple[Platform, ...]:
        return (self.main, *self.floating)

    def outside_blast_zone(self, x: float, y: float) -> bool:
        return not (self.blast_left <= x <= self.blast_right and self.blast_top <= y <= self.blast_bottom)
