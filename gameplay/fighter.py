"""Tick-based movement for the shared fighter body."""

from dataclasses import dataclass, field
from enum import StrEnum

from characters.base import Character, MovementStats
from controls.state import Button, InputState
from gameplay.attacks import CombatState
from gameplay.hitboxes import Box
from gameplay.physics import move_body
from stages.base import Stage


class Motion(StrEnum):
    IDLE = "idle"
    WALK = "walk"
    RUN = "run"
    CROUCH = "crouch"
    JUMP = "jump"
    FALL = "fall"
    FAST_FALL = "fast_fall"
    LAND = "land"


def _approach(value: float, target: float, amount: float) -> float:
    if value < target:
        return min(target, value + amount)
    return max(target, value - amount)


@dataclass
class Fighter:
    # x is the body center and y is the plane at the fighter's feet.
    x: float
    y: float
    facing: int
    character: Character
    stocks: int = 3
    stats: MovementStats = field(init=False)
    horizontal_speed: float = 0.0
    vertical_speed: float = 0.0
    grounded: bool = True
    air_jumps: int = 1
    jump_buffer: int = 0
    coyote_left: int = 0
    variable_jump: bool = False
    fast_falling: bool = False
    land_ticks: int = 0
    motion: Motion = Motion.IDLE
    motion_tick: int = 0
    reset_count: int = 0
    falls: int = 0
    damage: float = 0.0
    respawn_ticks: int = 0
    invincibility_ticks: int = 0
    combat: CombatState = field(default_factory=CombatState)
    damage_dealt: float = 0.0
    damage_received: float = 0.0
    knockouts: int = 0
    item_size: float = 1.0
    ledge_used: bool = False
    ledge_side: int = 0

    def __post_init__(self) -> None:
        self.stats = self.character.stats
        self.air_jumps = max(0, self.stats.max_jumps - 1)

    def _steer(self, direction: int) -> None:
        if direction:
            self.facing = direction
        speed = 0.73 if self.combat.frost_ticks else 1.0
        if self.grounded:
            limit = direction * self.stats.run_speed * speed
            amount = self.stats.ground_acceleration if direction else self.stats.ground_friction
        elif direction:
            # Don't erase run or launch momentum when holding along that velocity.
            if self.horizontal_speed * direction >= self.stats.air_speed * speed:
                return
            limit = direction * self.stats.air_speed * speed
            amount = self.stats.air_acceleration
        else:
            limit, amount = 0.0, self.stats.air_drag
        self.horizontal_speed = _approach(self.horizontal_speed, limit, amount)

    @property
    def hurtbox(self) -> Box:
        height = 36.0 if self.motion == Motion.CROUCH else self.stats.body_height + 8
        width = (self.stats.half_width + 4) * 2
        width, height = width * self.item_size, height * self.item_size
        return Box(self.x - width / 2, self.y - height, width, height)

    def move(self, controls: InputState, stage: Stage, *, locked: bool = False, gravity_scale: float = 1.0) -> None:
        if not locked:
            self._steer(controls.horizontal)
        was_grounded = self.grounded
        down = not locked and (controls.is_held(Button.DOWN) or controls.just_pressed(Button.DOWN))

        if not locked and controls.just_pressed(Button.JUMP):
            self.jump_buffer = max(1, self.stats.buffer_ticks)
        jumped = False
        if self.jump_buffer and not locked:
            if self.grounded or self.coyote_left:
                self.vertical_speed = -self.stats.jump_speed
                self.variable_jump = True
                jumped = True
            elif self.air_jumps:
                self.vertical_speed = -self.stats.double_jump_speed
                self.air_jumps -= 1
                self.variable_jump = False
                jumped = True
            self.jump_buffer = 0 if jumped else self.jump_buffer - 1

        if jumped:
            self.coyote_left = 0
            self.ledge_used = False
            self.fast_falling = False
            self.land_ticks = 0
        if self.variable_jump and not controls.is_held(Button.JUMP):
            self.vertical_speed = max(self.vertical_speed, -self.stats.short_hop_speed)
            self.variable_jump = False

        dropping = down and was_grounded and not jumped and any(
            platform.one_way and self.y == platform.y
            and self.x - self.stats.half_width < platform.right and self.x + self.stats.half_width > platform.x
            for platform in stage.platforms
        )
        if dropping:
            self.vertical_speed = self.stats.drop_speed
        elif (not locked and controls.just_pressed(Button.DOWN) and not was_grounded and not jumped
              and not controls.is_held(Button.UP) and not self.fast_falling and self.vertical_speed >= 0):
            self.fast_falling = True
            self.vertical_speed = max(self.vertical_speed, self.stats.fast_fall_start)

        terminal = self.stats.fast_fall_speed if self.fast_falling else self.stats.fall_speed
        # Gravity has a terminal fall speed but does not erase fast downward launches.
        self.vertical_speed = min(max(terminal, self.vertical_speed), self.vertical_speed + self.stats.gravity * gravity_scale)
        dx = self.horizontal_speed
        main = stage.main
        # While rising back from outside, guide the body alongside the island instead of under it.
        # It never crosses the solid side; inward momentum carries through once feet clear the lip.
        if self.y > main.y and self.vertical_speed < 0:
            margin = self.stats.half_width + 1
            if self.x <= main.x - margin and dx > 0:
                dx = min(dx, main.x - margin - self.x)
            elif self.x >= main.right + margin and dx < 0:
                dx = max(dx, main.right + margin - self.x)
        movement = move_body(self.x, self.y, dx, self.vertical_speed,
                             self.stats.half_width, self.stats.body_height, stage.platforms, drop=down and not jumped)
        self.x, self.y = movement.x, movement.y
        self.grounded = movement.support is not None
        if movement.hit_wall:
            self.horizontal_speed = 0.0
        if self.grounded or movement.hit_ceiling:
            self.vertical_speed = 0.0
            self.variable_jump = False

        self.land_ticks = max(0, self.land_ticks - 1)
        if self.grounded:
            self.air_jumps = max(0, self.stats.max_jumps - 1)
            self.fast_falling = False
            self.coyote_left = 0
            if not was_grounded:
                self.land_ticks = 4
        elif not jumped and was_grounded and not dropping:
            self.coyote_left = self.stats.coyote_ticks
        elif self.coyote_left:
            self.coyote_left -= 1

        motion = self._motion(down)
        self.motion_tick = self.motion_tick + 1 if motion == self.motion else 0
        self.motion = motion

    def _motion(self, down: bool) -> Motion:
        if not self.grounded:
            if self.vertical_speed < 0:
                return Motion.JUMP
            return Motion.FAST_FALL if self.fast_falling else Motion.FALL
        if self.land_ticks:
            return Motion.LAND
        speed = abs(self.horizontal_speed)
        if speed > self.stats.walk_speed:
            return Motion.RUN
        if speed > 0.1:
            return Motion.WALK
        return Motion.CROUCH if down else Motion.IDLE

    def respawn(self, spawn: tuple[float, float], facing: int, invincibility_ticks: int) -> None:
        self.x, self.y = spawn
        self.facing = facing
        self.horizontal_speed = self.vertical_speed = 0.0
        self.grounded = True
        self.air_jumps = max(0, self.stats.max_jumps - 1)
        self.jump_buffer = self.coyote_left = self.land_ticks = self.motion_tick = 0
        self.variable_jump = self.fast_falling = False
        self.motion = Motion.IDLE
        self.damage = 0.0
        self.respawn_ticks = 0
        self.invincibility_ticks = invincibility_ticks
        self.reset_count += 1
        self.combat = CombatState()
        self.stats = self.character.stats
        self.item_size = 1.0
        self.ledge_used = False
        self.ledge_side = 0
