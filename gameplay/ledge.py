"""Shared ledge recovery for the two exposed ends of the main island."""

from controls.state import Button
from gameplay.attacks import Action
from gameplay.fighter import Motion

HANG_TICKS = 78
CLIMB_TICKS = 16
GRAB_PROTECTION = 14


def try_grab(fighter, controls, main, occupied):
    state = fighter.combat
    recovering = (state.attack is not None and state.attack.definition.recovery_move
                  and state.attack.frame > state.attack.definition.startup)
    if (fighter.grounded or fighter.ledge_used or fighter.vertical_speed < -8
            or (state.action != Action.READY and not recovering) or controls.just_pressed(Button.DOWN)):
        return False
    side = -1 if fighter.x < main.x else 1 if fighter.x > main.right else 0
    if not side or side in occupied or controls.horizontal != -side:
        return False
    edge = main.x if side < 0 else main.right
    if abs(fighter.x - edge) > fighter.stats.half_width + 31 or not main.y + 3 <= fighter.y <= main.y + 83:
        return False
    fighter.ledge_side = side
    fighter.ledge_used = True
    fighter.facing = -side
    fighter.x = edge + side * (fighter.stats.half_width + 2)
    fighter.y = main.y + 41
    fighter.horizontal_speed = fighter.vertical_speed = 0
    fighter.fast_falling = fighter.variable_jump = False
    fighter.coyote_left = fighter.jump_buffer = 0
    fighter.invincibility_ticks = max(fighter.invincibility_ticks, GRAB_PROTECTION)
    fighter.motion, fighter.motion_tick = Motion.FALL, 0
    state.enter(Action.LEDGE_HANG, HANG_TICKS)
    return True


def tick_ledge(fighter, controls, main):
    """Return true if the ledge consumed the movement tick."""
    state = fighter.combat
    if state.action == Action.LEDGE_CLIMB:
        if state.remaining == 7:
            side = fighter.ledge_side
            edge = main.x if side < 0 else main.right
            fighter.x, fighter.y = edge - side * 28, float(main.y)
            fighter.grounded = True
            fighter.air_jumps = fighter.stats.max_jumps - 1
            state.air_dodge_available = state.recovery_available = True
            fighter.ledge_used = False
            fighter.motion, fighter.motion_tick = Motion.LAND, 0
        if state.remaining == 0:
            state.enter(Action.READY)
            return False
        return True
    if state.action != Action.LEDGE_HANG:
        return False
    side = fighter.ledge_side
    inward = Button.RIGHT if side < 0 else Button.LEFT
    outward = Button.LEFT if side < 0 else Button.RIGHT
    if controls.just_pressed(Button.DOWN | outward) or not state.remaining:
        state.enter(Action.READY)
        fighter.vertical_speed = 1.6
        fighter.invincibility_ticks = 0
    elif controls.just_pressed(Button.JUMP):
        state.enter(Action.READY)
        fighter.vertical_speed = -fighter.stats.jump_speed * .94
        fighter.horizontal_speed = -side * 1.5
        fighter.invincibility_ticks = 0
        fighter.motion, fighter.motion_tick = Motion.JUMP, 0
    elif controls.just_pressed(inward | Button.UP):
        state.enter(Action.LEDGE_CLIMB, CLIMB_TICKS)
    return True
