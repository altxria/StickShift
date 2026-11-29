"""Sweep a gameplay body against solid blocks and one-way platform tops."""

from dataclasses import dataclass
from math import inf

from stages.base import Platform


@dataclass(frozen=True)
class Contact:
    time: float
    axis: str
    position: float


@dataclass(frozen=True)
class Movement:
    x: float
    y: float
    support: Platform | None
    hit_wall: bool
    hit_ceiling: bool


def _overlaps_x(x: float, half_width: float, platform: Platform) -> bool:
    return x - half_width < platform.right and x + half_width > platform.x


def _axis_times(low: float, high: float, wall_low: int, wall_high: int,
                delta: float) -> tuple[float, float] | None:
    if delta > 0:
        return (wall_low - high) / delta, (wall_high - low) / delta
    if delta < 0:
        return (wall_high - low) / delta, (wall_low - high) / delta
    return (-inf, inf) if low < wall_high and high > wall_low else None


def _contact(x: float, y: float, dx: float, dy: float, half_width: float, height: float,
             platform: Platform, drop: bool) -> Contact | None:
    if platform.one_way:
        if not drop and dy > 0 and y <= platform.y <= y + dy:
            time = (platform.y - y) / dy
            if _overlaps_x(x + dx * time, half_width, platform):
                return Contact(time, "y", float(platform.y))
        return None

    xt = _axis_times(x - half_width, x + half_width, platform.x, platform.right, dx)
    yt = _axis_times(y - height, y, platform.y, platform.bottom, dy)
    if xt is None or yt is None:
        return None
    entry = max(xt[0], yt[0])
    if not 0 <= entry <= 1 or entry >= min(xt[1], yt[1]):
        return None
    if xt[0] > yt[0]:
        return Contact(entry, "x", platform.x - half_width if dx > 0 else platform.right + half_width)
    return Contact(entry, "y", float(platform.y) if dy > 0 else platform.bottom + height)


def move_body(x: float, y: float, dx: float, dy: float, half_width: float, height: float,
              platforms: tuple[Platform, ...], drop: bool = False) -> Movement:
    """Take the earliest impact, then slide the unblocked part of the step."""
    descending = dy >= 0
    hit_wall = hit_ceiling = False
    # Each impact zeros an axis, so at most two can affect this movement.
    for _ in range(2):
        contacts = (_contact(x, y, dx, dy, half_width, height, platform, drop) for platform in platforms)
        first = min((contact for contact in contacts if contact is not None), key=lambda contact: contact.time,
                    default=None)
        if first is None:
            x, y = x + dx, y + dy
            break
        x, y = x + dx * first.time, y + dy * first.time
        if first.axis == "x":
            x, dx, dy = first.position, 0.0, dy * (1 - first.time)
            hit_wall = True
        else:
            hit_ceiling |= dy < 0
            y, dx, dy = first.position, dx * (1 - first.time), 0.0

    support = next((platform for platform in platforms if descending and y == platform.y
                    and not (drop and platform.one_way) and _overlaps_x(x, half_width, platform)), None)
    return Movement(x, y, support, hit_wall, hit_ceiling)
