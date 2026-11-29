"""Camera crop math for the arena layer; never used by the simulation."""

from dataclasses import dataclass

from core.config import VIEW_SIZE


def clamp(value, low, high):
    return max(low, min(high, value))


@dataclass
class ArenaCamera:
    x: float = VIEW_SIZE[0] / 2
    y: float = VIEW_SIZE[1] / 2
    zoom: float = 1.0

    def update(self, points: list[tuple[float, float]], elapsed: float, enabled: bool) -> tuple[int, int, int, int]:
        width, height = VIEW_SIZE
        if not enabled:
            self.x, self.y, self.zoom = width / 2, height / 2, 1.0
        elif points:
            xs = [clamp(x, 0, width) for x, _ in points]
            ys = [clamp(y, 0, height) for _, y in points]
            x1, x2, y1, y2 = min(xs), max(xs), min(ys), max(ys)
            zoom = clamp(min(width / (x2 - x1 + 420), height / (y2 - y1 + 330)), 1.0, 1.32)
            blend = 1 - 0.08 ** min(0.25, max(0.0, elapsed))
            self.zoom += (zoom - self.zoom) * blend
            visible_width, visible_height = width / zoom, height / zoom
            # An offset above the fighters preserves room for jumps and the bottom HUD.
            target_x = clamp((x1 + x2) / 2, visible_width / 2, width - visible_width / 2)
            target_y = clamp((y1 + y2) / 2 - 54, visible_height / 2, height - visible_height / 2)
            self.x += (target_x - self.x) * blend
            self.y += (target_y - self.y) * blend
        w, h = round(width / self.zoom), round(height / self.zoom)
        return (round(clamp(self.x - w / 2, 0, width - w)), round(clamp(self.y - h / 2, 0, height - h)), w, h)
