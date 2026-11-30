"""Reusable match scorecards, timer, and the post-match scoreboard."""

import pygame
from pygame import draw

from core.config import SIMULATION_HZ, VIEW_SIZE
from core.game_modes import KING_TARGET, MIRROR_ROUNDS, MIRROR_WINS, MODES, ORB_TARGET
from gameplay.item_rules import ITEMS
from gameplay.items import AWAKENINGS
from rendering import ui
from rendering.item_icons import item_icon

PAUSE_BUTTON = pygame.Rect(1112, 26, 130, 36)
RESULT_REMATCH = pygame.Rect(684, 543, 182, 43)
RESULT_MENU = pygame.Rect(880, 543, 162, 43)
DAMAGE_LOW = ui.WHITE
SLOT_COLORS = ((249, 120, 117), (110, 194, 255), (197, 228, 122), (233, 172, 255))


class MatchUI:
    def __init__(self, stage, lineup, names, max_stocks, assets, *, online=False, online_host=False, training=False, mode="stock"):
        self.lineup = lineup
        self.names = names
        self.online = online
        self.online_host = online_host
        self.training = training
        self.mode = mode
        self.max_stocks = max_stocks
        ids = [character.id for character in lineup]
        self.markers = tuple(SLOT_COLORS[index] if ids.count(character.id) > 1 else character.color
                             for index, character in enumerate(lineup))
        self.card_width = 326 if len(lineup) == 2 else 286
        self.cards = pygame.Surface(VIEW_SIZE, pygame.SRCALPHA)
        self.results = None
        self.paint_static(stage, assets)

    def name(self, index):
        return self.names[index] if index < len(self.names) else f"P{index + 1}"

    def card_x(self, index):
        if len(self.lineup) == 2:
            return (38, 1242 - self.card_width)[index]
        span = len(self.lineup) * (self.card_width + 18) - 18
        return (1280 - span) // 2 + index * (self.card_width + 18)

    def paint_static(self, stage, assets):
        surface = self.cards
        draw.rect(surface, ui.PANEL, (38, 26, 291, 49))
        ui.rule(surface, 38, 74, 291)
        mode = MODES[self.mode].name if self.mode != "stock" else "Online" if self.online else "Training" if self.training else "Local match"
        ui.text(surface, mode, (53, 30), size=18, color=ui.GOLD, style="b")
        ui.text(surface, stage.name, (53, 48), size=24, color=ui.WHITE, style="b")
        draw.rect(surface, ui.PANEL, PAUSE_BUTTON)
        ui.text(surface, "F4 · Leave" if self.online else "Esc · Pause", PAUSE_BUTTON.center,
                size=21, color=ui.WHITE, align="center")
        for index, character in enumerate(self.lineup):
            x = self.card_x(index)
            draw.rect(surface, ui.PANEL, (x, 614, self.card_width, 77))
            ui.rule(surface, x, 614, self.card_width)
            ui.rule(surface, x, 614, 54, self.markers[index], weight=2)
            ui.element_tile(surface, pygame.Rect(x + 9, 625, 52, 55), character.color, assets.portrait(character, 44))
            name = self.name(index)
            ui.text(surface, name, (x + 72, 625), size=25, color=ui.WHITE, style="b", width=self.card_width - 170)
            ui.text(surface, character.name, (x + 73, 650), size=20, color=ui.MUTED, width=99)

    def paint(self, surface, snapshot):
        surface.blit(self.cards, (0, 0))
        for index, pose in enumerate(snapshot.fighters):
            x = self.card_x(index)
            right = x + self.card_width - 13
            color = self.lineup[index].color
            damage = round(pose.damage)
            intensity = min(1, damage / 135)
            tint = (255, round(DAMAGE_LOW[1] - 139 * intensity), round(DAMAGE_LOW[2] - 143 * intensity))
            if not pose.stocks or pose.respawn_ticks:
                ui.text(surface, "OUT" if not pose.stocks else "RESPAWN", (right, 637), size=27, color=ui.MUTED,
                        style="b", align="midright")
            else:
                ui.text(surface, f"{damage}%", (right, 636), size=37, color=tint, style="b", align="midright", width=102)
            if self.training or MODES[snapshot.mode].respawns:
                ui.text(surface, "Unlimited", (right, 663), size=17, color=ui.MUTED, align="midright")
            else:
                for stock in range(self.max_stocks):
                    center = right - 4 - (self.max_stocks - stock - 1) * 11
                    shape = ((center, 660), (center + 4, 664), (center, 668), (center - 4, 664))
                    draw.polygon(surface, color if stock < pose.stocks else ui.DISABLED, shape, 0 if stock < pose.stocks else 1)
            if pose.stocks:
                for offset, value, available in ((0, "UP", pose.recovery_available),
                                                   (35, "BARRIER", bool(pose.barrier_ticks) or not pose.barrier_cooldown)):
                    if offset and not self.lineup[index].attacks["down_special"].barrier:
                        continue
                    draw.circle(surface, color if available else ui.DISABLED, (x + 76 + offset, 677), 3)
                    ui.text(surface, value, (x + 83 + offset, 672), size=14, color=ui.MUTED)
            if pose.stocks and not pose.respawn_ticks:
                self.paint_inventory(surface, pose, x, self.lineup[index].id)

        if snapshot.remaining_ticks is None:
            time = "Practice" if self.training else "Untimed"
            size = 21
            time_color = ui.WHITE
        else:
            seconds = (snapshot.remaining_ticks + SIMULATION_HZ - 1) // SIMULATION_HZ
            minutes, remaining = divmod(seconds, 60)
            time = f"{minutes:02}:{remaining:02}"
            size = 30
            time_color = ui.GOLD if seconds <= 10 else ui.WHITE
        draw.rect(surface, ui.PANEL, (574, 26, 132, 40))
        ui.text(surface, time, (640, 46), size=size, color=time_color, style="b", align="center")
        if snapshot.scores:
            self.paint_scores(surface, snapshot)

    def paint_scores(self, surface, snapshot):
        if snapshot.mode == "mirror":
            hint = f"Round {snapshot.round_number}/{MIRROR_ROUNDS} · First to {MIRROR_WINS}"
            if snapshot.countdown_ticks and snapshot.round_number > 1:
                winner = snapshot.round_winner
                hint = f"Round {snapshot.round_number}/{MIRROR_ROUNDS} · " + ("Last round drawn" if winner is None else f"{self.name(winner)} won the last round")
        else:
            hint = f"Hold alone · {KING_TARGET // SIMULATION_HZ}s to win" if snapshot.mode == "king" else f"Land {ORB_TARGET} Awakenings"
        draw.rect(surface, ui.PANEL, (422, 70, 436, 33))
        ui.text(surface, hint, (640, 86), size=20, color=ui.GOLD, style="b", align="center", width=420)
        for index, score in enumerate(snapshot.scores):
            x = self.card_x(index) + self.card_width - 13
            ui.text(surface, self.format_score(snapshot.mode, score), (x, 682), size=18, color=ui.GOLD,
                    style="b", align="midright")

    @staticmethod
    def format_score(mode, score):
        return f"{score / SIMULATION_HZ:.1f}s" if mode == "king" else str(score)

    def paint_inventory(self, surface, pose, x, character):
        statuses = [kind for kind in pose.item_buffs if kind in ITEMS]
        if pose.awakening and pose.held_item in ITEMS:
            statuses.insert(0, pose.held_item)
        held = pose.held_item if pose.held_item in ITEMS else ""
        lead = "shift" if pose.awakening else held
        if not (lead or statuses):
            return
        draw.rect(surface, ui.PANEL, (x, 584, self.card_width, 28))
        right = x + self.card_width - 6
        if len(statuses) > 3:
            ui.text(surface, f"+{len(statuses) - 3}", (right, 598), size=15, color=ui.MUTED, align="midright")
            right -= 22
        for kind in reversed(statuses[:3]):
            right -= 24
            surface.blit(item_icon(kind, 22), (right, 587))
        if lead:
            surface.blit(item_icon(lead, 24), (x + 5, 586))
            if pose.awakening:
                name = f"{AWAKENINGS[character]} ready"
            else:
                name = ITEMS[held].name + (f" ×{pose.item_charges}" if pose.item_charges else "")
            ui.text(surface, name, (x + 35, 598), size=19, color=ui.GOLD if pose.awakening else ui.WHITE,
                    style="b", align="midleft", width=right - x - 42)
        else:
            ui.text(surface, "Active effects", (x + 10, 598), size=18, color=ui.MUTED, align="midleft")

    def draw_results(self, surface, snapshot, mouse, action=None):
        if self.results is None:
            self.results = self.build_results(snapshot)
        surface.blit(self.results, (0, 0))
        ui.button(surface, RESULT_REMATCH, action or "Rematch · Enter", primary=True, hover=RESULT_REMATCH.collidepoint(mouse))
        back = "Back to lobby" if self.online_host else "Leave room" if self.online else "Back to menu"
        ui.button(surface, RESULT_MENU, back, hover=RESULT_MENU.collidepoint(mouse))

    def build_results(self, snapshot):
        result = snapshot.result
        overlay = ui.scrim(VIEW_SIZE, opacity=216)
        subtitle = MODES[snapshot.mode].name if snapshot.mode != "stock" else "Match complete"
        if result.reason == "time":
            subtitle = f"{subtitle} · Time up" if snapshot.mode != "stock" else "Time up"
        ui.text(overlay, subtitle, (238, 153),
                size=22, color=ui.GOLD, style="b")
        winner = result.winner
        if snapshot.mode == "boss":
            title = "Boss defeated!" if winner == 0 else "Boss Bout failed"
        elif winner is None:
            title = "Draw"
        elif snapshot.mode == "mirror":
            title = f"{self.name(winner)} wins the set"
        elif self.online:
            title = f"{self.name(winner)} wins"
        else:
            title = f"{self.name(winner)} · {self.lineup[winner].name} wins"
        ui.text(overlay, title, (236, 183), size=66, style="bi", width=808)
        ui.rule(overlay, 238, 253, 804)
        score_label = {"king": "Held", "orb": "Landed", "mirror": "Wins"}.get(snapshot.mode, "Stocks")
        headings = ((238, "Place"), (310, "Fighter"), (640, score_label), (711, "KOs"),
                    (775, "Falls"), (843, "Dealt"), (942, "Taken"))
        for x, label in headings:
            ui.text(overlay, label, (x, 270), size=20, color=ui.MUTED, style="b")

        def score(index):
            if snapshot.mode == "boss":
                return (index == winner,)
            if snapshot.scores:
                return (snapshot.scores[index],)
            fighter = snapshot.fighters[index]
            return (fighter.stocks, -fighter.damage) if fighter.stocks else (0, fighter.eliminated_tick or 0)

        order = sorted(range(len(snapshot.fighters)), key=score, reverse=True)
        rank = 1
        for row, index in enumerate(order):
            fighter = snapshot.fighters[index]
            if row and score(index) != score(order[row - 1]):
                rank = row + 1
            y = 294 + 52 * row
            ui.rule(overlay, 238, y + 48, 804)
            name = self.name(index)
            ui.text(overlay, f"{rank:02}", (243, y + 24), size=24, style="b", align="midleft",
                    color=ui.GOLD if index == winner else ui.WHITE)
            draw.circle(overlay, self.markers[index], (314, y + 24), 4)
            ui.text(overlay, f"{name} · {self.lineup[index].name}", (328, y + 24), size=22, style="b",
                    align="midleft", width=285)
            first = self.format_score(snapshot.mode, snapshot.scores[index]) if snapshot.scores else fighter.stocks
            values = (first, fighter.knockouts, fighter.falls, f"{fighter.damage_dealt:g}%", f"{fighter.damage_received:g}%")
            for (x, _), value in zip(headings[2:], values):
                ui.text(overlay, str(value), (x, y + 24), size=22, align="midleft")
        return overlay
