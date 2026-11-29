"""Read-only item, trap and ultimate telegraphs shared by local and online play."""

from math import cos, sin, tau

import pygame
from pygame import draw

from gameplay.item_rules import ITEMS
from gameplay.items import AWAKENINGS
from rendering import ui
from rendering.item_icons import RARITY, pickup_icon


def draw_item(surface, pose, lineup, tick, clone=None):
    x, y, r = round(pose.x), round(pose.y), round(pose.size)
    kind = pose.kind
    if pose.owner < 0 and kind != "bomb_blast":
        pickup_icon(surface, (x, y), kind, 22 if kind == "shift" else r)
        if kind == "shift":
            draw_shift_pips(surface, pose)
        return
    if kind in AWAKENINGS:
        draw_awakening(surface, pose, lineup[pose.owner].color, tick)
        return
    kit = ("storm", "snare", "mine", "wake", "embers", "faultline", "frost_patch", "downdraft")
    color = lineup[pose.owner].color if kind in kit else RARITY[2]
    if kind == "platform":
        draw.rect(surface, ui.INK, (x - r, y, r * 2, 14))
        draw.line(surface, RARITY[0], (x - r, y), (x + r, y), 3)
    elif kind == "clone" and clone:
        clone(surface, (x, y))
    elif kind in ("embers", "faultline", "frost_patch", "mine", "snare"):
        rect = pygame.Rect(x - r, y - 12, 2 * r, 23)
        line_width = 1 if pose.warning else 3
        draw.ellipse(surface, color, rect, line_width)
        if not pose.warning:
            for i in (-2, -1, 0, 1, 2):
                sx = x + round(i * r / 3)
                sy = y - (8 + (tick + i * 5) % 17)
                draw.line(surface, color, (sx - 4, y + 5), (sx + 2, sy), line_width)
    elif kind in ("wake", "downdraft"):
        for i in range(4):
            span = r - i * (r // 5)
            cy = y + i * 11 if kind == "downdraft" else y - i * 11
            draw.arc(surface, color, (x - span, cy - 15, span * 2, 30), .1 + i * .25, 3.3 + i * .25, 2 if pose.warning else 4)
    elif kind in ("storm", "meteor"):
        box = pygame.Rect(x - r, y - round(r * 1.8), r * 2, round(r * 3.6))
        draw.rect(surface, color, box, 1 if pose.warning else 5)
        if not pose.warning:
            for step in (-1, 0, 1):
                path = [(x + r * step // 2, box.top), (x + r * step // 2 + 14, y - 14),
                        (x + r * step // 2 - 8, y + 19), (x + r * step // 2 + 5, box.bottom)]
                draw.lines(surface, ui.WHITE, False, path, 3)
    else:
        draw.circle(surface, color, (x, y), r, 1 if pose.warning else 3)
        if not pose.warning and r > 35:
            draw.circle(surface, color, (x, y), max(3, r - 7 - int(6 * sin(tick / 4))), 1)


def draw_awakening(surface, pose, color, tick):
    kind = pose.kind
    x, y, r = round(pose.x), round(pose.y), round(pose.size)
    core = ui.WHITE
    shade = tuple(round(channel * .36) for channel in color)
    column = kind in ("earth", "metal", "nature", "lightning")
    if pose.warning:
        if column:
            bottom = y + round(r * 1.8)
            for sx in (x - r, x + r):
                for sy in range(y - round(r * 1.8), bottom, 18):
                    draw.line(surface, color, (sx, sy), (sx, min(sy + 9, bottom)), 2)
            draw.line(surface, color, (x - r, bottom), (x + r, bottom), 3)
        else:
            for i in range(8):
                angle = i * tau / 8 + tick / 48
                draw.arc(surface, color, (x - r, y - r, 2 * r, 2 * r), angle, angle + .28, 3)
        return
    if kind == "lightning":
        top, bottom = y - round(r * 1.8), y + round(r * 1.8)
        bolt = ((x - 15, top), (x + 10, y - 49), (x - 18, y - 16), (x + 19, y + 14), (x + 4, bottom))
        draw.lines(surface, shade, False, bolt, 35)
        draw.lines(surface, color, False, bolt, 16)
        draw.lines(surface, core, False, bolt, 6)
        draw.line(surface, color, bolt[2], (x - r, y + 20), 4)
    elif column:
        top, bottom = y - round(r * 1.8), y + round(r * 1.8)
        for i in (-1, 0, 1):
            bx = x + i * r // 2
            apex = (bx - 5 * i, top + abs(i) * 55)
            spike = ((bx - r // 3, bottom), (bx - r // 5, y + 20), apex, (bx + r // 4, y - 9), (bx + r // 3, bottom))
            draw.polygon(surface, shade, spike)
            draw.polygon(surface, color, spike, 3)
            draw.line(surface, core, apex, (bx + r // 8, y + 23), 3 if kind == "nature" else 5)
            if kind == "nature":
                draw.ellipse(surface, color, (bx + 4, y - 40 + i * 14, r // 3, r // 5))
        draw.line(surface, core, (x - r, bottom), (x + r, bottom), 3)
    elif kind in ("water", "light"):
        path = [(x + round(r * step / 8), y + round(sin(step * .48 + tick / 4) * (r * .49 if kind == "water" else r * .15)))
                for step in range(-8, 9)]
        draw.circle(surface, shade, (x, y), r, 4)
        draw.lines(surface, shade, False, path, 43)
        draw.lines(surface, color, False, path, 25)
        draw.lines(surface, core, False, path, 7)
        if kind == "light":
            draw.line(surface, color, (x, y - r), (x, y + r), 4)
            draw.circle(surface, core, (x, y), 11)
        else:
            tail = path[0]
            draw.circle(surface, color, tail, 15)
            draw.circle(surface, core, tail, 6)
    else:
        for ratio, tone, width in ((.78, shade, 11), (.94, color, 9), (1, core, 3)):
            draw.circle(surface, tone, (x, y), round(r * ratio), width)
        for i in range(14):
            angle = i * tau / 14 + tick / (11 if kind in ("air", "shadow") else 40)
            end = (x + round(cos(angle) * r), y + round(sin(angle) * r))
            base = (x + round(cos(angle + .10) * r * .79), y + round(sin(angle + .10) * r * .79))
            if kind in ("ice", "fire"):
                heel = (base[0] - round(sin(angle) * 13), base[1] + round(cos(angle) * 13))
                draw.polygon(surface, color, (base, heel, end))
            else:
                draw.line(surface, color, base, end, 5)
        if kind in ("air", "shadow"):
            for ratio in (.36, .55, .72):
                span = round(r * ratio)
                draw.ellipse(surface, color, (x - span, y - span // 3, span * 2, span * 2 // 3), 3)


def draw_pickup_labels(surface, items, crop, offset, player_tags):
    """Keep item labels crisp through zoom and below player tags in priority."""
    view = surface.get_rect().inflate(-12, -160).move(0, -10)
    scale_x, scale_y = surface.get_width() / crop.width, surface.get_height() / crop.height
    labels = list(player_tags)
    for item in items:
        # Decoy Orb is already disguised as a Healing Lotus in the snapshot.
        if item.owner >= 0 or item.kind not in ITEMS:
            continue
        x = round((item.x - crop.x) * scale_x) + offset[0]
        y = round((item.y - crop.y) * scale_y) + offset[1]
        if not view.collidepoint(x, y):
            continue
        size = 22 if item.kind == "shift" else round(item.size)
        radius = round(size * scale_y)
        above = (x, y - radius - 6)
        below = (x, y + radius + (13 if item.kind == "shift" else 6))
        name = ui.lettering(ITEMS[item.kind].name, 18, ui.WHITE, "b")
        for anchor in (name.get_rect(midbottom=above), name.get_rect(midtop=below)):
            bounds = anchor.inflate(12, 6)
            bounds.x = max(view.left, min(view.right - bounds.width, bounds.x))
            if view.contains(bounds) and bounds.collidelist(labels) == -1:
                paint_label(surface, item.kind, bounds, name)
                labels.append(bounds)
                break


def paint_label(surface, kind, bounds, name):
    color = RARITY[ITEMS[kind].rarity]
    draw.rect(surface, ui.INK, bounds)
    draw.rect(surface, color, (bounds.x, bounds.bottom - 1, bounds.width, 1))
    surface.blit(name, name.get_rect(center=bounds.center))


def draw_shift_pips(surface, pose):
    """Expose the hits left by the existing Shift Orb snapshot size (13 + 2 per hit)."""
    hits_left = max(0, min(4, round((pose.size - 13) / 2)))
    x, y = round(pose.x), round(pose.y) + 25
    for slot in range(4):
        rect = pygame.Rect(x - 17 + 9 * slot, y, 8, 6)
        draw.rect(surface, ui.INK, rect)
        if slot < hits_left:
            draw.rect(surface, RARITY[4], rect.inflate(-2, -2))
