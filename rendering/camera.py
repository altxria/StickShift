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

    def update(self, points: list[tuple[float, float]], elapsed: float, enabled: bool, *,
               world_bottom: int = VIEW_SIZE[1]) -> tuple[int, int, int, int]:
        width, height = VIEW_SIZE
        if not enabled:
            self.x, self.y, self.zoom = width / 2, height / 2, 1.0
        elif points:
            xs = [clamp(x, 0, width) for x, _ in points]
            ys = [clamp(y, 0, world_bottom) for _, y in points]
            x1, x2, y1, y2 = min(xs), max(xs), min(ys), max(ys)
            zoom = clamp(min(width / (x2 - x1 + 420), height / (y2 - y1 + 330)), 1.0, 1.32)
            blend = 1 - 0.08 ** min(0.25, max(0.0, elapsed))
            self.zoom += (zoom - self.zoom) * blend
            visible_width, visible_height = width / zoom, height / zoom
            # Track low recoveries quickly; ease back once fighters return to the stage.
            low = y2 > 594 and world_bottom > height
            y_limit = world_bottom if low else height
            offset = min(0, 590 - y2) if low else 0
            target_x = clamp((x1 + x2) / 2, visible_width / 2, width - visible_width / 2)
            floor = y2 - visible_height * .29 if low else 0
            target_y = clamp(max((y1 + y2) / 2 - 54, floor - offset * .08),
                             visible_height / 2, y_limit - visible_height / 2)
            self.x += (target_x - self.x) * blend
            self.y += (target_y - self.y) * (max(blend, .30) if low and elapsed > 0 else blend)
        w, h = round(width / self.zoom), round(height / self.zoom)
        return (round(clamp(self.x - w / 2, 0, width - w)), round(clamp(self.y - h / 2, 0, world_bottom - h)), w, h)
