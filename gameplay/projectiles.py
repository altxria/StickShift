"""Small authoritative projectile body; cosmetics live in the renderer."""

from dataclasses import dataclass, field

from gameplay.attacks import ProjectileSpec
from gameplay.hitboxes import Box, sweep_time
from stages.base import Stage


@dataclass
class Projectile:
    owner: int
    x: float
    y: float
    facing: int
    definition: ProjectileSpec
    remaining: int
    vertical_speed: float = 0.0
    ground_edge: float | None = None
    hit_targets: set[int] = field(default_factory=set)
    item_uid: int = 0
    reflected: int = 0
    bounced: int = 0

    @property
    def box(self) -> Box:
        width, height = self.definition.width, self.definition.height
        return Box(self.x - width / 2, self.y - height / 2, width, height)

    def stage_contact(self, stage: Stage, dx: float, dy: float) -> float | None:
        box = self.box
        hits = []
        if self.ground_edge is not None and dx:
            edge_time = (self.ground_edge - self.x) / dx
            if 0 <= edge_time <= 1:
                hits.append(edge_time)
        for platform in stage.platforms:
            if platform.one_way:
                if dy > 0 and box.bottom <= platform.y <= box.bottom + dy:
                    t = (platform.y - box.bottom) / dy
                    if box.x + dx * t < platform.right and box.right + dx * t > platform.x:
                        hits.append(t)
            else:
                t = sweep_time(box, dx, dy, Box(platform.x, platform.y, platform.width, platform.height))
                if t is not None:
                    hits.append(t)
        return min(hits, default=None)
