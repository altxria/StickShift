"""Arcade menus for local setup, training and the existing online room service."""

from dataclasses import replace

import pygame

from characters import DEFAULT_LINEUP, ROSTER
from controls.cpu import DIFFICULTIES, DUMMY_MODES
from controls.keyboard import FRAME_STEP_KEY, key_label
from controls.state import Button
from core.arcade import BOUTS, ArcadeRun
from core.browser import IS_BROWSER
from core.config import VIEW_SIZE
from core.game_modes import BOSS_NAME, MODES
from core.settings import DEFAULT_SOLO_KEYBOARD
from core.training import DRILLS, TrainingOptions
from gameplay.item_rules import ITEM_INTERVALS, ITEM_SETS, ITEMS, RARITY_WEIGHTS
from multiplayer.client import ONLINE_UNAVAILABLE
from multiplayer.protocol import CODE
from rendering import ui
from rendering.item_guide import GUIDE, draw_guide
from rendering.item_icons import item_icon
from rendering.move_cards import draw_move_card
from rendering.stage_art import paint_stage
from rendering.title_art import paint_menu, paint_title
from stages.catalog import STAGES

PAGE_SIZE = 5
ROLES = {"fire": "Rushdown", "water": "Midrange", "earth": "Heavyweight", "air": "Aerial mobility",
         "lightning": "Speed / combos", "ice": "Space control", "metal": "Ricochets / traps",
         "nature": "Spacing / snares", "shadow": "Cross-ups / stealth", "light": "Range / counters"}
ITEM_PRESETS = {"Standard": RARITY_WEIGHTS, "More Shift Orbs": (42, 27, 15, 6, 10), "No Shift Orbs": (51, 30, 15, 4, 0)}
HEADINGS = {"local": "Local match", "public": "Public rooms", "private": "Private rooms",
            "private_create": "Create a room", "private_join": "Join a room", "help": "Controls",
            "settings": "Settings", "training": "Training Lab", "items": "Item Guide", "arcade": "Arcade",
            "moves": "Move Cards"}


def next_timer(seconds: int) -> int:
    return next((value for value in (0, 60, 180, 300, 480) if value > seconds), 0)


def timer_label(seconds: int) -> str:
    return f"{seconds // 60}:{seconds % 60:02}" if seconds else "Untimed"


def next_choice(keys, current, direction=1):
    choices = tuple(keys)
    return choices[(choices.index(current) + direction) % len(choices)] if current in choices else choices[0]


class LobbyPanel:
    def __init__(self, session, rules, lineup=DEFAULT_LINEUP, *, settings=None, save_settings=None, quit_game=None,
                 bindings=(), solo_binding=None, assets=None) -> None:
        self.session = session
        self.name = session.name or "Player"
        self.code = ""
        self.focus = ""
        self.page = "home"
        self.list_page = 0
        self.local_rules = rules
        self.create_mode = "stock"
        self.mode_picker = ""
        self.local_count = len(lineup)
        self.local_lineup = list(lineup) + [DEFAULT_LINEUP[i % 2] for i in range(len(lineup), 4)]
        self.settings = settings
        self.save_settings = save_settings
        self.quit_game = quit_game
        self.bindings = bindings
        self.solo_binding = solo_binding
        self.assets = assets
        self.dummy_damage = 0
        self.item_category = next(iter(GUIDE))
        self.training = TrainingOptions()
        self.lab_picker = False
        self.lab_status = ""
        self.local_cpus = [False] * 4
        self.cpu_level = "Standard"
        self.arcade_fighter = lineup[0].id
        self.arcade_level = "Standard"
        self.card_fighter = lineup[0].id
        self.card_back = "home"
        self.selected = None  # A rectangle, not an index that shifts when the lobby updates.
        self.buttons = []
        self.previews = {}
        self.title_art = None
        self.menu_art = None
        self.controls_tab = "Solo keyboard"
        self.dim = ui.scrim(VIEW_SIZE, opacity=216)

    def label(self, value, x, y, **style) -> None:
        ui.text(self.surface, value, (x, y), **style)

    def section(self, value, x, y, width) -> None:
        self.label(value, x, y, size=20, color=ui.MUTED, style="b")
        ui.rule(self.surface, x, y + 22, width)

    def button(self, x, y, width, label, callback, *, primary=False, height=40, leading=False, icon=None) -> None:
        rect = pygame.Rect(x, y, width, height)
        ui.button(self.surface, rect, label, primary=primary, active=callback is not None,
                  focus=callback is not None and self.selected == rect,
                  hover=rect.collidepoint(self.mouse), leading=leading, icon=icon)
        if callback is not None:
            self.buttons.append((rect, callback))

    def field(self, name, label, x, y, width, placeholder="") -> None:
        self.label(label, x, y - 23, size=18, color=ui.MUTED, style="b")
        rect = pygame.Rect(x, y, width, 40)
        editing = self.focus == name
        focused = self.selected == rect or editing
        pygame.draw.rect(self.surface, ui.PANEL, rect)
        ui.rule(self.surface, x, rect.bottom - 1, rect.width, ui.GOLD if focused else ui.RULE, weight=2 if focused else 1)
        value = getattr(self, name)
        text = value + "|" if editing else value or placeholder
        self.label(text, x + 12, rect.centery, align="midleft", size=23, color=ui.WHITE if value or editing else ui.MUTED,
                   width=width - 24)
        self.buttons.append((rect, lambda: self.select(name)))

    def select(self, name: str) -> None:
        self.focus = name
        pygame.key.start_text_input()

    def blur(self) -> None:
        self.focus = ""
        pygame.key.stop_text_input()

    def open(self, page: str, *, clear_status: bool = True) -> None:
        self.blur()
        self.page = page
        self.mode_picker = ""
        self.buttons.clear()
        self.selected = None
        if clear_status:
            self.session.status = ""
        if page == "public":
            self.list_page = 0
            self.refresh_rooms()
        elif page in ("private_create", "private_join"):
            self.code = ""

    def refresh_rooms(self) -> None:
        self.blur()
        self.session.list_rooms()

    def create_or_join(self, kind: str, *, visibility="private", public_code="") -> None:
        self.blur()
        self.session.name = self.name.strip()
        fields = {"name": self.session.name}
        code = public_code or self.code.strip().upper()
        if not self.session.name:
            self.session.status = "Enter a player name first."
            return
        if kind == "join" or visibility == "private" and code:
            if not CODE.fullmatch(code):
                self.session.status = "Use exactly six letters or digits 2–9."
                return
            fields["code"] = code
        fields["visibility"] = "public" if public_code else visibility
        if kind == "create":
            fields["mode"] = self.create_mode
        self.session.request(kind, **fields)

    def room_action(self, kind: str, **fields) -> None:
        if not self.session.send(kind, **fields):
            self.session.status = "Not connected. Wait for the room to reconnect."

    def draw(self, surface, resume_local, start_local, start_training, *, start_arcade=None, mouse=(-1, -1)) -> None:
        self.surface = surface
        self.mouse = mouse
        self.buttons.clear()
        lobby = self.session.lobby
        home = not lobby and self.page == "home" and not self.mode_picker
        if not home:
            if self.menu_art is None:
                self.menu_art = paint_menu()
            surface.blit(self.menu_art, (0, 0))
        if self.mode_picker == "room" and not lobby:
            self.close_mode_picker()
        if self.mode_picker:
            self.header("Game Mode")
            self.draw_mode_picker()
        elif lobby:
            self.header("Public lobby" if lobby.get("visibility") == "public" else "Private lobby")
            self.draw_room(lobby)
        elif self.page == "home":
            self.draw_home(resume_local)
        else:
            self.header(HEADINGS[self.page])
            if self.page == "local":
                self.draw_local(start_local)
            elif self.page == "public":
                self.draw_public()
            elif self.page.startswith("private"):
                self.draw_private()
            elif self.page == "settings":
                self.draw_settings()
            elif self.page == "training":
                self.draw_training(start_training)
            elif self.page == "items":
                self.draw_items()
            elif self.page == "arcade":
                self.draw_arcade(start_arcade)
            elif self.page == "moves":
                self.draw_move_cards()
            else:
                self.draw_help()
            self.button(1084, 90, 124, "‹  Back", self.go_back)
        self.footer(home=home)

    def header(self, title) -> None:
        self.label("StickShift", 72, 40, size=30, style="bi", align="midleft")
        self.label(title, 72, 78, size=68, style="bi")
        ui.rule(self.surface, 72, 153, 1136)

    def footer(self, *, home=False) -> None:
        if not home:
            ui.rule(self.surface, 72, 651, 1136)
        status = self.session.status
        if status:
            self.label(status, 72, 678, size=22, color=ui.GOLD, style="b", align="midleft", width=780)
        self.label("Arrows or Tab to browse   •   Enter to select", 1208, 678, size=19,
                   color=ui.MUTED, align="midright")

    def draw_home(self, resume_local) -> None:
        if self.title_art is None:
            self.title_art = paint_title(self.assets)
        self.surface.blit(self.title_art, (0, 0))
        self.label("StickShift", 72, 89, size=126, color=ui.WHITE, style="bi")
        modes = (("Arcade", "arcade"), ("Local match", "local"), ("Training Lab", "training"),
                 ("Public rooms", "public"), ("Private rooms", "private"))
        for index, (label, page) in enumerate(modes):
            rect = pygame.Rect(72, 224 + index * 56, 300, 50)
            if index == 0 and self.selected is None:
                self.selected = rect
            self.home_link(rect, label, lambda name=page: self.open(name), main=True)
        if resume_local:
            self.home_link(pygame.Rect(72, 530, 230, 40), "Resume local match", resume_local)
        elif self.session.token and not self.session.transport:
            self.home_link(pygame.Rect(72, 530, 230, 40), "Resume online room",
                           lambda: self.session.request("resume", token=self.session.token))

        links = (("Controls", lambda: self.open("help")), ("Settings", lambda: self.open("settings")),
                 ("Item Guide", lambda: self.open("items")), ("Move Cards", lambda: self.open_card("home")))
        if self.quit_game and not IS_BROWSER:
            links += (("Quit", self.quit_game),)
        x = 72
        for label, callback in links:
            width = ui.font(25).size(label)[0] + 16
            self.home_link(pygame.Rect(x, 607, width, 40), label, callback)
            x += width + 14

    def home_link(self, rect, label, callback, *, main=False):
        focused = self.selected == rect
        highlighted = focused or rect.collidepoint(self.mouse)
        color = ui.GOLD if highlighted else ui.WHITE if main else ui.MUTED
        x, y = rect.x + (26 if main else 0), rect.centery
        if focused and main:
            ui.pointer(self.surface, rect.x, y)
        if highlighted and not main:
            ui.rule(self.surface, x, y + 13, ui.font(25).size(label)[0], color, weight=2)
        self.label(label, x, y, size=43 if main else 25, style="b" if main else "", align="midleft", color=color)
        self.buttons.append((rect, callback))

    def go_back(self) -> None:
        if self.page == "moves":
            self.open(self.card_back)
            return
        self.session.leave()
        self.open("private" if self.page in ("private_create", "private_join") else "home")

    def open_mode_picker(self, scope):
        self.blur()
        self.mode_picker = scope
        self.selected = None
        self.buttons.clear()

    def close_mode_picker(self):
        self.mode_picker = ""
        self.selected = None
        self.buttons.clear()

    def draw_mode_picker(self):
        scope = self.mode_picker
        lobby = self.session.lobby
        current = (lobby.get("mode", "stock") if scope == "room" else self.local_rules.mode if scope == "local" else self.create_mode)

        def choose(key):
            if scope == "local":
                self.change_local_rules(mode=key)
            elif scope == "room":
                self.room_action("rules", mode=key, stocks=lobby["stocks"], seconds=lobby["seconds"])
            else:
                self.create_mode = key
            self.close_mode_picker()

        for index, (key, preset) in enumerate(MODES.items()):
            y = 189 + index * 69
            blocked = key == "boss" and scope == "room" and len(lobby["players"]) > 1 and current != "boss"
            self.button(72, y, 310, preset.name, None if blocked else lambda mode=key: choose(mode),
                        primary=key == current, height=57, leading=True)
            self.label("Solo only. Open a room with just the host." if blocked else preset.description, 404, y + 28,
                       size=24, color=ui.MUTED, align="midleft", width=790)
            ui.rule(self.surface, 72, y + 58, 1136)
        self.button(1084, 90, 124, "‹  Back", self.close_mode_picker)

    def mode_button(self, x, y, width, mode, scope=None):
        label = f"Game Mode: {MODES[mode].name}  ›"
        if scope:
            self.button(x, y, width, label, lambda: self.open_mode_picker(scope), primary=mode != "stock")
        else:
            self.label(f"Game Mode: {MODES[mode].name}", x + width // 2, y + 20, size=22, color=ui.MUTED, align="center")

    def draw_items(self) -> None:
        for i, category in enumerate(GUIDE):
            self.button(72 + i * 230, 178, 216, category,
                        lambda key=category: setattr(self, "item_category", key), primary=category == self.item_category)
        draw_guide(self.surface, self.item_category)

    def open_card(self, back, fighter=None):
        self.card_back = back
        if fighter:
            self.card_fighter = fighter
        self.open("moves")

    def draw_move_cards(self):
        character = ROSTER[self.card_fighter]
        portrait = self.assets.portrait(character, 160) if self.assets else None
        draw_move_card(self.surface, character, ROLES[character.id], portrait)
        x = 430
        for item in ROSTER.values():
            width = {"lightning": 106, "shadow": 80, "nature": 76}.get(item.id, 66)
            self.button(x, 183, width, item.name,
                        lambda key=item.id: setattr(self, "card_fighter", key), primary=item.id == character.id)
            x += width + 5

    def draw_arcade(self, start_arcade):
        run = ArcadeRun(self.arcade_fighter, self.arcade_level)
        character = run.lineup[0]
        self.section("Your fighter", 72, 183, 490)
        self.tile(character, pygame.Rect(89, 228, 76, 80))
        self.label(character.name, 184, 239, size=36, style="b")
        self.label(ROLES[character.id], 185, 280, size=22, color=ui.MUTED)
        self.button(459, 248, 41, "‹", lambda: setattr(self, "arcade_fighter", next_choice(ROSTER, self.arcade_fighter, -1)))
        self.button(509, 248, 41, "›", lambda: setattr(self, "arcade_fighter", next_choice(ROSTER, self.arcade_fighter)))
        self.section("Difficulty", 72, 345, 490)
        for index, key in enumerate(DIFFICULTIES):
            self.button(72 + index * 165, 385, 150, key, lambda level=key: setattr(self, "arcade_level", level), primary=key == self.arcade_level)
        self.label("Two stocks per fight. No items. Retry any round.", 72, 452, size=23, color=ui.MUTED)
        self.button(72, 490, 180, "View move card", lambda: self.open_card("arcade", character.id))
        self.section("The ladder", 646, 183, 562)
        for index, bout in enumerate(BOUTS):
            rival = ArcadeRun(self.arcade_fighter, self.arcade_level, index).lineup[1]
            y = 218 + index * 102
            self.surface.blit(self.preview(bout.arena, 148), (646, y))
            self.label(f"{index + 1}. {bout.name}", 815, y + 7, size=18, color=ui.GOLD, style="b")
            self.label(rival.name, 815, y + 26, size=32, style="b")
            self.label(STAGES[bout.arena].name, 815, y + 60, size=21, color=ui.MUTED)
        self.button(968, 555, 240, "Begin Arcade  ›", (lambda: start_arcade(run)) if start_arcade else None, primary=True)

    def tile(self, character, bounds):
        portrait = self.assets.portrait(character, bounds.height - 12) if self.assets else None
        ui.element_tile(self.surface, bounds, character.color, portrait)

    def draw_fighter_picker(self, index, label, y) -> None:
        character = self.local_lineup[index]
        ui.rule(self.surface, 72, y + 61, 490)
        self.label(label, 86, y + 31, size=20, color=ui.MUTED, style="b", align="midleft")
        self.tile(character, pygame.Rect(159, y + 5, 52, 52))
        self.label(character.name, 227, y + 8, size=29, style="b")
        self.label(f"{ROLES[character.id]}  ·  Wt {character.stats.weight:g}  ·  Run {character.stats.run_speed:g}",
                   228, y + 36, size=18, color=ui.MUTED)
        self.button(459, y + 11, 41, "‹", lambda: self.cycle_fighter(index, -1))
        self.button(509, y + 11, 41, "›", lambda: self.cycle_fighter(index, 1))

    def draw_local(self, start_local) -> None:
        mode = self.local_rules.mode
        boss = mode == "boss"
        mirror = mode == "mirror"
        self.mode_button(646, 90, 390, mode, "local")
        self.section("Fighters", 72, 183, 490)
        if boss:
            self.label("Solo challenge", 72, 228, size=23, color=ui.GOLD, style="b")
        else:
            for count in (2, 3, 4):
                self.button(72 + (count - 2) * 118, 218, 108, f"{count} players",
                            lambda n=count: setattr(self, "local_count", n), primary=count == self.local_count)
        for index in range(2 if boss else self.local_count):
            y = 277 + 70 * index
            is_cpu = self.local_cpus[index]
            if boss and index == 1:
                self.tile(ROSTER["earth"], pygame.Rect(159, y + 5, 52, 52))
                self.label(BOSS_NAME, 227, y + 8, size=29, style="b")
                self.label("Expert CPU · Heavyweight", 228, y + 36, size=20, color=ui.MUTED)
            elif mirror:
                self.label("Random mirror fighter", 166, y + 31, size=23, align="midleft")
                if not index:
                    self.label("P1", 86, y + 31, size=20, color=ui.MUTED, style="b", align="midleft")
            else:
                self.draw_fighter_picker(index, f"P{index + 1}" if index == 0 else "", y)
            if index and not boss:
                self.button(78, y + 11, 75, "CPU" if is_cpu else f"P{index + 1}",
                            lambda slot=index: self.local_cpus.__setitem__(slot, not self.local_cpus[slot]), primary=is_cpu)
        rules = self.local_rules.for_mode()
        self.draw_stage(rules.stage_id, rules.hazards, self.cycle_stage if not boss else None, self.toggle_hazards if not boss else None)
        if mode == "stock":
            self.button(646, 555, 122, f"Stocks: {rules.stocks}",
                         lambda: self.change_local_rules(stocks=self.local_rules.stocks % 9 + 1))
            self.button(778, 555, 152, f"Timer: {timer_label(rules.duration_seconds)}",
                         lambda: self.change_local_rules(duration_seconds=next_timer(self.local_rules.duration_seconds)))
            self.item_settings(rules.item_frequency, rules.item_weights, rules.item_set, self.change_local_rules)
        else:
            self.label(MODES[mode].description, 646, 606, size=20, color=ui.MUTED, width=562)
        self.button(968, 555, 240, "Start match  ›",
                     lambda: start_local(self.local_rules, tuple(self.local_lineup[:2 if boss else self.local_count]),
                                         (False, True) if boss else tuple(self.local_cpus[:self.local_count]), self.cpu_level), primary=True)
        if not boss:
            self.label("Select a player slot to switch it to CPU.", 72, 571, size=19, color=ui.MUTED)
            self.button(72, 603, 180, f"CPU: {self.cpu_level}", lambda: setattr(self, "cpu_level", next_choice(DIFFICULTIES, self.cpu_level)))
            if mode != "stock":
                self.button(646, 555, 206, "Play vs CPU  ›", lambda: start_local(self.local_rules, tuple(self.local_lineup[:2]),
                            (False, True), self.cpu_level))
        self.button(264, 603, 153, "Move Cards", lambda: self.open_card("local", self.local_lineup[0].id))

    def item_settings(self, frequency, weights, item_set, change):
        current = next((name for name, value in ITEM_PRESETS.items() if tuple(weights) == value), "Custom")
        self.button(646, 603, 122, f"Items: {frequency.title()}",
                    (lambda: change(item_frequency=next_choice(ITEM_INTERVALS, frequency))) if change else None)
        if frequency != "off":
            self.button(778, 603, 188, ITEM_SETS[item_set][0],
                        (lambda: change(item_set=next_choice(ITEM_SETS, item_set))) if change else None)
            if item_set == "all":
                self.button(975, 603, 233, f"Drops: {current}",
                            (lambda: change(item_weights=ITEM_PRESETS[next_choice(ITEM_PRESETS, current)])) if change else None)

    def cycle_fighter(self, index: int, direction: int) -> None:
        self.local_lineup[index] = ROSTER[next_choice(ROSTER, self.local_lineup[index].id, direction)]

    def cycle_stage(self, direction: int) -> None:
        stage = next_choice(STAGES, self.local_rules.stage_id, direction)
        self.change_local_rules(stage_id=stage, hazards=False)

    def toggle_hazards(self) -> None:
        self.change_local_rules(hazards=not self.local_rules.hazards)

    def change_local_rules(self, **fields) -> None:
        self.local_rules = replace(self.local_rules, **fields)

    def preview(self, stage_id: str, width: int) -> pygame.Surface:
        key = stage_id, width
        if key not in self.previews:
            self.previews[key] = pygame.transform.smoothscale(paint_stage(STAGES[stage_id]), (width, round(width * 9 / 16)))
        return self.previews[key]

    def draw_stage(self, stage_id, hazards=False, change=None, toggle=None) -> None:
        stage = STAGES.get(stage_id, STAGES["battlefield"])
        self.section("Arena", 646, 183, 562)
        self.surface.blit(self.preview(stage.id, 480), (646, 218))
        if change:
            self.button(1142, 218, 66, "‹", lambda: change(-1))
            self.button(1142, 268, 66, "›", lambda: change(1))
        self.label(f"{tuple(STAGES).index(stage.id) + 1:02} / {len(STAGES):02}", 1208, 336,
                   size=19, color=ui.MUTED, align="topright")
        self.label(stage.name, 646, 498, size=31, style="b")
        self.label(stage.theme, 646, 528, size=19, color=ui.MUTED)
        if stage.vent:
            self.button(1066, 498, 142, f"Hazards: {'On' if hazards else 'Off'}", toggle)

    def online_fields(self) -> None:
        self.field("name", "Player name", 72, 218, 244, "Enter a name")
        if not self.session.url:
            self.label(ONLINE_UNAVAILABLE, 72, 261, color=ui.MUTED, size=20, width=780)

    def draw_public(self) -> None:
        self.online_fields()
        self.mode_button(350, 218, 430, self.create_mode, "create")
        self.button(804, 218, 150, "Refresh", self.refresh_rooms)
        self.button(968, 218, 240, "Create public room", lambda: self.create_or_join("create", visibility="public"), primary=True)
        self.section("Room", 72, 288, 1136)
        for x, label in ((420, "Game mode"), (700, "Players"), (850, "Timer")):
            self.label(label, x, 288, size=18, color=ui.MUTED, style="b")
        rooms = self.session.public_rooms
        self.list_page = min(self.list_page, max(0, (len(rooms) - 1) // PAGE_SIZE))
        offset = self.list_page * PAGE_SIZE
        if not rooms:
            self.label("No open rooms", 72, 333, size=34, style="b")
            self.label("Create a room or refresh the list.", 72, 376, size=23, color=ui.MUTED)
        for index, room in enumerate(rooms[offset:offset + PAGE_SIZE]):
            y = 316 + index * 50
            ui.rule(self.surface, 72, y + 48, 1136)
            self.label(f"{room['host']}'s room", 87, y + 24, style="b", align="midleft", width=366)
            count = f"{room['count']}/4" + (f" · {room['cpus']} CPU" if room.get("cpus") else "")
            for x, value in ((420, MODES[room.get("mode", "stock")].name), (700, count), (850, timer_label(room['seconds']))):
                self.label(value, x, y + 24, size=22, color=ui.MUTED, align="midleft")
            self.button(1034, y + 4, 158, "Join  ›", lambda code=room["code"]: self.create_or_join("join", public_code=code))
        if self.list_page:
            self.button(72, 578, 124, "‹  Previous", lambda: setattr(self, "list_page", self.list_page - 1))
        if offset + PAGE_SIZE < len(rooms):
            self.button(206, 578, 124, "Next  ›", lambda: setattr(self, "list_page", self.list_page + 1))

    def draw_private(self) -> None:
        if self.page == "private":
            self.button(72, 232, 256, "Create private room", lambda: self.open("private_create"), primary=True, height=54, leading=True)
            self.label("Start a room and share the code with friends.", 356, 259, align="midleft", color=ui.MUTED)
            self.button(72, 308, 256, "Join private room", lambda: self.open("private_join"), height=54, leading=True)
            self.label("Enter the six-character code from your host.", 356, 335, align="midleft", color=ui.MUTED)
            return
        creating = self.page == "private_create"
        self.online_fields()
        self.field("code", "Room code (optional)" if creating else "Room code", 72, 308, 244,
                   "Generate a code" if creating else "Six-character code")
        self.label("Use six letters or digits 2–9. Private rooms aren't listed publicly.", 72, 369, size=23, color=ui.MUTED)
        if creating:
            self.mode_button(346, 308, 436, self.create_mode, "create")
        self.button(72, 425, 244, "Create room  ›" if creating else "Join room  ›",
                    lambda: self.create_or_join("create" if creating else "join"), primary=True)

    def draw_room(self, lobby) -> None:
        players = lobby["players"]
        host = self.session.player == 0
        player = players[self.session.player]
        mode = lobby.get("mode", "stock")
        boss = mode == "boss"
        preset = MODES[mode]
        self.mode_button(646, 90, 390, mode, "room" if host else None)
        self.section("Players", 72, 183, 490)
        self.label(f"Room code   {lobby['code']}", 562, 183, size=20, color=ui.GOLD, style="b", align="topright")
        for index in range(2 if boss else 4):
            y = 218 + 53 * index
            ui.rule(self.surface, 72, y + 46, 490)
            self.label(f"P{index + 1}", 84, y + 24, size=18, color=ui.MUTED, align="midleft")
            if index >= len(players):
                self.label("Open slot", 171, y + 24, size=22, color=ui.MUTED, align="midleft")
                if host and index == len(players):
                    self.button(410, y + 5, 141, "+ Add CPU", lambda: self.room_action("cpu_add"), height=37)
                continue
            member = players[index]
            character = ROSTER[member["character"]]
            self.tile(character, pygame.Rect(118, y + 4, 38, 39))
            if member.get("cpu"):
                self.label(member["name"], 171, y + 9, size=20, style="b")
                if boss:
                    self.label("Earth · Expert CPU", 171, y + 28, size=18, color=ui.MUTED)
                elif host:
                    self.button(237, y + 5, 107, character.name + " ›",
                                lambda n=index, p=member: self.room_action("cpu_config", slot=n, difficulty=p["cpu"],
                                                                          character=next_choice(ROSTER, p["character"])), height=37)
                    self.button(352, y + 5, 115, member["cpu"] + " ›",
                                lambda n=index, p=member: self.room_action("cpu_config", slot=n, character=p["character"],
                                                                          difficulty=next_choice(DIFFICULTIES, p["cpu"])), height=37)
                    self.button(475, y + 5, 76, "Remove", lambda n=index: self.room_action("cpu_remove", slot=n), height=37)
                else:
                    self.label(f"{character.name} · {member['cpu']}", 171, y + 28, size=18, color=ui.MUTED)
                continue
            state = "Offline" if not member["connected"] else "Ready" if member["ready"] else "Not ready"
            role = "Host · You" if index == 0 and host else "Host" if index == 0 else "You" if index == self.session.player else ""
            kickable = host and index > 0 and not lobby.get("running") and member.get("seat_id")
            self.label(member["name"], 171, y + 6, size=24, style="b", width=200 if kickable else 242)
            self.label(f"{character.name}  ·  {role}" if role else character.name, 171, y + 27, size=18, color=ui.MUTED)
            self.label(state, 467 if kickable else 548, y + 24, size=20, style="b", align="midright",
                       color=ui.GREEN if state == "Ready" else ui.ALERT if state == "Offline" else ui.MUTED)
            if kickable:
                self.button(475, y + 5, 76, "Kick", lambda target=member["seat_id"]: self.room_action("kick", seat_id=target), height=37)

        def change_stage(direction):
            rules(stage=next_choice(STAGES, lobby.get("stage", "battlefield"), direction), hazards=False)

        def rules(**changes):
            fields = {"stocks": lobby["stocks"], "seconds": lobby["seconds"]}
            self.room_action("rules", **(fields | changes))

        self.draw_stage(preset.stage or lobby.get("stage", "battlefield"), boss or lobby.get("hazards", False),
                        change_stage if host and not boss else None,
                        (lambda: rules(stage=lobby.get("stage"), hazards=not lobby.get("hazards", False))) if host and not boss else None)
        if mode == "mirror":
            self.label("Each round rolls the same fighter for everyone.", 72, 478, size=23, color=ui.MUTED)
        else:
            self.section("Your fighter", 72, 443, 490)
            for index, (key, character) in enumerate(ROSTER.items()):
                self.button(72 + index % 5 * 96, 478 + index // 5 * 47, 89, character.name,
                             lambda k=key: self.room_action("choose", character=k), primary=player["character"] == key)
        self.button(422, 591, 140, "Unready" if player["ready"] else "Ready",
                    lambda: self.room_action("ready", ready=not player["ready"]), primary=not player["ready"])
        if mode == "stock":
            self.button(646, 555, 122, f"Stocks: {lobby['stocks']}", (lambda: rules(stocks=lobby["stocks"] % 9 + 1)) if host else None)
            self.button(778, 555, 152, f"Timer: {timer_label(lobby['seconds'])}", (lambda: rules(seconds=next_timer(lobby["seconds"]))) if host else None)
            self.item_settings(lobby.get("item_frequency", "off"), lobby.get("item_weights", RARITY_WEIGHTS),
                               lobby.get("item_set", "all"), rules if host else None)
        else:
            self.label(preset.description, 646, 606, size=20, color=ui.MUTED, width=562)
        startable = host and len(players) >= 2 and all(p["ready"] and p["connected"] for p in players)
        if host:
            self.button(968, 555, 240, "Start match  ›", (lambda: self.room_action("start")) if startable else None, primary=True)
        self.label("Everyone is ready." if startable else "Add a fighter and ready up." if host and len(players) < 2
                   else "All human players must be ready." if host
                   else "The host starts when everyone is ready.", 72, 600, size=19, color=ui.MUTED, width=335)
        self.button(1062, 90, 146, "Leave room", self.leave_room)

    def leave_room(self) -> None:
        page = "public" if self.session.lobby.get("visibility") == "public" else "private"
        self.session.leave()
        self.open(page)

    def draw_help(self) -> None:
        tabs = ("Solo keyboard", "Shared keyboard", "Gamepad")
        for i, tab in enumerate(tabs):
            self.button(72 + i * 190, 173, 176, tab,
                        lambda name=tab: setattr(self, "controls_tab", name), primary=self.controls_tab == tab)
        if self.controls_tab == "Solo keyboard":
            self.draw_solo_controls()
        elif self.controls_tab == "Gamepad":
            self.draw_pad_controls()
        else:
            self.draw_shared_controls()

    def active_solo_binding(self):
        classic = self.settings and self.settings.solo_keyboard == "classic"
        return (self.bindings[0] if self.bindings else None) if classic else self.solo_binding

    def draw_solo_controls(self):
        selected = self.settings.solo_keyboard if self.settings else DEFAULT_SOLO_KEYBOARD
        can_save = self.settings and self.save_settings
        for x, name, layout in ((869, "Punctuation", DEFAULT_SOLO_KEYBOARD), (1038, "Classic layout", "classic")):
            self.button(x, 173, 160, name, (lambda value=layout: self.change_settings(solo_keyboard=value)) if can_save else None,
                        primary=layout == selected)
        self.label("Used in Arcade, Training Lab, online matches, and when P1 is the only local keyboard player.",
                   72, 231, size=22, color=ui.MUTED)
        self.section("Movement", 72, 279, 480)
        self.section("Combat", 626, 279, 582)
        binding = self.active_solo_binding()
        if not binding:
            return

        def row(label, actions, x, y, *, strong=False):
            end = x
            for action in actions:
                end = ui.keycap(self.surface, key_label(binding[action], arrows=True), end, y, strong=strong)
            self.label(label, max(end + 10, x + 131), y + 15, size=23, align="midleft")

        same_up = binding[Button.JUMP] == binding[Button.UP]
        movement = [((Button.LEFT, Button.RIGHT), "Move"), ((Button.JUMP,), "Jump / aim up" if same_up else "Jump"),
                    ((Button.DOWN,), "Drop / fast-fall / aim down")]
        if not same_up:
            movement.append(((Button.UP,), "Aim up"))
        for i, (actions, label) in enumerate(movement):
            row(label, actions, 72, 319 + i * 47)

        combat = ((Button.ATTACK, "Basic attack"), (Button.SPECIAL, "Special"), (Button.SHIELD, "Block / dodge"),
                  (Button.GRAB, "Pick up, use or throw item"), (Button.FIGHTER_GRAB, "Grab fighter"),
                  (Button.AWAKEN, "Awakening"))
        for i, (action, label) in enumerate(combat):
            row(label, (action,), 626, 319 + i * 47, strong=i < 3)

        self.label("Hold a direction and press Special to change the move.", 72, 532, size=22, color=ui.MUTED)
        row("Up + Special recovers offstage", (Button.UP, Button.SPECIAL), 72, 570)

    def draw_shared_controls(self):
        columns = (334, 470, 606, 742)
        for index, x in enumerate(columns):
            self.label(f"P{index + 1}", x, 241, size=18, style="b", align="midright")
        actions = (("Move", (Button.LEFT, Button.RIGHT)), ("Jump", (Button.JUMP,)), ("Aim up", (Button.UP,)),
                   ("Down / drop", (Button.DOWN,)), ("Attack", (Button.ATTACK,)), ("Special", (Button.SPECIAL,)),
                   ("Shield / dodge", (Button.SHIELD,)), ("Pick up / use item", (Button.GRAB,)), ("Awakening", (Button.AWAKEN,)),
                   ("Grab fighter", (Button.FIGHTER_GRAB,)))
        for row, (label, inputs) in enumerate(actions):
            y = 257 + row * 36
            ui.rule(self.surface, 72, y + 34, 690)
            self.label(label, 72, y + 20, size=22, align="midleft")
            for x, binding in zip(columns, self.bindings):
                key = " / ".join(key_label(binding[item]) for item in inputs)
                self.label(key, x, y + 20, size=21, style="b", align="midright", width=120)
        self.section("Quick tips", 820, 238, 388)
        for index, (title, detail, second) in enumerate((
            ("Recover offstage", "Aim in to catch the ledge. Tap in to climb.", "Jump from the ledge, or tap Down to drop."),
            ("Parry", "Tap Shield just before impact.", "Hold it to block normally."),
            ("Grab and throw", "Grab beats shield. Tap a direction to throw.", "The defender can tap Jump to escape a slow throw."),
        )):
            y = 277 + 101 * index
            self.label(title, 820, y, size=28, style="b")
            self.label(detail, 820, y + 32, size=21, color=ui.MUTED)
            self.label(second, 820, y + 54, size=21, color=ui.MUTED)

    def draw_pad_controls(self):
        self.section("In a match", 72, 244, 515)
        self.section("Joining a local match", 650, 244, 558)
        commands = (("Stick / D-pad", "Move or aim special"), ("A", "Jump / double jump"), ("X", "Attack"),
                    ("B", "Special"), ("LB", "Shield / dodge"), ("LT", "Grab fighter"),
                    ("Y", "Pick up or use item"), ("RB", "Awakening"))
        for i, (key, label) in enumerate(commands):
            ui.keycap(self.surface, key, 72, 281 + i * 42, strong=i in (1, 2, 3))
            self.label(label, 237, 296 + i * 42, size=23, align="midleft")
        for i, line in enumerate(("Press any button to claim P1.", "Extra players press Start on the local setup screen.",
                                  "Press Back / View to free your slot.", "In menus: A selects, B goes back.")):
            self.label(line, 650, 286 + i * 46, size=24, color=ui.MUTED)

    def draw_settings(self) -> None:
        config = self.settings
        self.section("Presentation", 72, 183, 335)
        options = (("dynamic_camera", "Camera tracking"), ("particles", "Particles"), ("screen_shake", "Screen shake"))
        debug_options = (("show_fps", "FPS counter"), ("show_hitboxes", "Collision overlay"))
        if not IS_BROWSER:
            options += debug_options
        for index, (field, label) in enumerate(options):
            value = getattr(config, field)
            self.button(72, 218 + index * 54, 335, f"{label}  ·  {'On' if value else 'Off'}",
                         lambda key=field: self.change_settings(**{key: not getattr(self.settings, key)}), primary=value, leading=True)
        if IS_BROWSER:
            self.section("Debug · This session", 72, 390, 335)
            for index, (field, label) in enumerate(debug_options):
                value = getattr(config, field)
                self.button(72, 424 + index * 54, 335, f"{label}  ·  {'On' if value else 'Off'}",
                            lambda key=field: self.change_settings(**{key: not getattr(self.settings, key)}), primary=value, leading=True)
        self.section("Display", 457, 183, 335)
        if IS_BROWSER:
            self.label("The game fits your browser window.", 457, 228, size=21, color=ui.MUTED)
        else:
            resolutions = ((960, 540), (1280, 720), (1600, 900), (1920, 1080))
            size = next((r for r in resolutions if r > config.resolution), resolutions[0])
            self.button(457, 218, 335, f"Resolution  ·  {config.resolution[0]} × {config.resolution[1]}",
                         lambda: self.change_settings(resolution=size), leading=True)
            self.button(457, 272, 335, f"Fullscreen  ·  {'On' if config.fullscreen else 'Off'}",
                         lambda: self.change_settings(fullscreen=not self.settings.fullscreen), primary=config.fullscreen, leading=True)
        self.section("Audio", 842, 183, 366)
        for index, (field, label) in enumerate((("master_volume", "Master"), ("music_volume", "Music"),
                                                ("effects_volume", "Effects"))):
            value = getattr(config, field)
            y = 218 + index * 69
            self.label(label, 842, y + 20, align="midleft", style="b")
            self.button(946, y, 45, "−", (lambda key=field: self.adjust_volume(key, -5)) if value else None)
            self.label(f"{value}%", 1019, y + 20, align="center", style="b", size=22)
            self.button(1046, y, 45, "+", (lambda key=field: self.adjust_volume(key, 5)) if value < 100 else None)
            pygame.draw.rect(self.surface, ui.RULE, (1104, y + 18, 104, 4))
            pygame.draw.rect(self.surface, ui.GOLD, (1104, y + 18, round(104 * value / 100), 4))
        self.label("Debug overlays turn off when you reload." if IS_BROWSER else
                   "Changes save automatically. Collision overlay uses a fixed camera.", 72, 560, color=ui.MUTED, size=21)

    def adjust_volume(self, key, delta) -> None:
        self.change_settings(**{key: min(100, max(0, getattr(self.settings, key) + delta))})

    def change_settings(self, **fields) -> None:
        self.settings = self.save_settings(replace(self.settings, **fields))

    def draw_training(self, start_training) -> None:
        self.section("Practice setup", 72, 183, 490)
        for index, label in enumerate(("P1", "DUMMY")):
            self.draw_fighter_picker(index, label, 218 + index * 70)
        self.label("Starting damage", 72, 391, style="b", align="midleft")
        self.button(264, 371, 48, "−", (lambda: self.change_dummy_damage(-25)) if self.dummy_damage else None)
        self.label(f"{self.dummy_damage}%", 350, 391, align="center")
        self.button(388, 371, 48, "+", (lambda: self.change_dummy_damage(25)) if self.dummy_damage < 200 else None)
        self.button(72, 436, 280, f"Dummy: {self.training.dummy}", self.cycle_dummy)
        self.button(72, 491, 280, f"Start charged: {'Yes' if self.training.start_charged else 'No'}",
                    lambda: setattr(self.training, "start_charged", not self.training.start_charged))
        self.label("Unlimited stocks. Pause to spawn an item or charge up.", 72, 551, color=ui.MUTED, size=22)
        binding = self.active_solo_binding()
        if binding:
            up, special = key_label(binding[Button.UP]), key_label(binding[Button.SPECIAL])
            self.label(f"Solo keyboard: [{special}] for specials, [{up}] + [{special}] to recover.",
                       72, 580, color=ui.MUTED, size=19)
        self.draw_stage("battlefield")
        self.button(968, 555, 240, "Start training  ›",
                    lambda: start_training(tuple(self.local_lineup[:2]), self.dummy_damage), primary=True)

    def change_dummy_damage(self, delta) -> None:
        self.dummy_damage = min(200, max(0, self.dummy_damage + delta))

    def cycle_dummy(self):
        self.training.dummy = next_choice(DUMMY_MODES, self.training.dummy)
        self.lab_status = ""

    def draw_pause(self, surface, resume, restart, back, *, training=False, frame_step=None,
                   spawn_item=None, charge=None, recovery=None, mouse=(-1, -1)) -> None:
        self.surface = surface
        self.mouse = mouse
        self.buttons.clear()
        surface.blit(self.dim, (0, 0))
        if training:
            self.draw_lab_pause(resume, restart, back, frame_step, spawn_item, charge, recovery)
            return
        self.label("Local match", 448, 212, size=21, color=ui.MUTED, style="b")
        self.label("Paused", 446, 237, size=72, style="bi")
        ui.rule(surface, 448, 306, 384)
        self.button(428, 317, 404, "Resume  ·  Esc", resume, primary=True, leading=True)
        self.button(428, 371, 404, "Restart match", restart, leading=True)
        self.button(428, 425, 404, "Return to menu", back, leading=True)

    def show_lab_picker(self, show):
        self.lab_picker = show
        self.selected = None
        self.buttons.clear()

    def draw_lab_pause(self, resume, restart, back, frame_step, spawn_item, charge, recovery):
        self.label("Training Lab", 200, 135, size=21, color=ui.MUTED, style="b")
        self.label("Spawn an item" if self.lab_picker else "Paused", 197, 161, size=64, style="bi")
        ui.rule(self.surface, 200, 222, 879)
        if self.lab_picker:
            self.button(925, 159, 154, "‹ Back", lambda: self.show_lab_picker(False))
            for i, category in enumerate(GUIDE):
                self.button(200 + i * 178, 232, 164, category, lambda key=category: setattr(self, "item_category", key),
                            primary=self.item_category == category)
            for i, key in enumerate(GUIDE[self.item_category]):
                x, y = 200 + i % 3 * 295, 297 + i // 3 * 63
                self.button(x, y, 283, ITEMS[key].name,
                            (lambda item=key: self.spawn_and_return(spawn_item, item)) if spawn_item else None,
                            height=52, icon=item_icon(key, 31))
                ui.rule(self.surface, x, y + 52, 283)
            self.label("Select a pickup to drop it near P1. Resume to collect or attack it.", 201, 566, size=22, color=ui.MUTED)
        else:
            self.button(200, 250, 412, "Resume  ·  Esc", resume, primary=True, leading=True)
            self.button(200, 308, 412, "Reset positions and damage", restart, leading=True)
            self.button(200, 366, 412, f"Advance one frame  ·  {key_label(FRAME_STEP_KEY)}", frame_step, leading=True)
            self.button(200, 424, 412, "Return to menu", back, leading=True)
            self.button(669, 250, 410, f"Dummy: {self.training.dummy}", self.cycle_dummy, leading=True)
            self.button(669, 308, 410, "Spawn an item  ›", lambda: self.show_lab_picker(True), leading=True)
            self.button(669, 366, 410, "Charge Awakening", charge, leading=True)
            self.button(669, 424, 205, f"Drill: {self.training.drill}", self.cycle_drill, leading=True)
            self.button(885, 424, 194, "Set up drill", recovery, leading=True)
            ui.rule(self.surface, 200, 485, 879)
            self.label(self.lab_status or DRILLS[self.training.drill], 220, 505, size=22,
                       color=ui.GREEN if self.lab_status else ui.MUTED, width=859)

    def cycle_drill(self):
        self.training.drill = next_choice(DRILLS, self.training.drill)
        self.lab_status = ""

    def spawn_and_return(self, spawn, key):
        self.lab_status = f"Dropped: {ITEMS[key].name}" if spawn(key) else "Couldn't spawn that item."
        self.show_lab_picker(False)

    def handle(self, event, mouse_position) -> None:
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.blur()
            for rect, callback in self.buttons:
                if rect.collidepoint(mouse_position):
                    self.selected = rect
                    callback()
                    return
        elif event.type == pygame.TEXTINPUT and self.focus:
            size = {"name": 18, "code": 6}[self.focus]
            text = event.text.upper() if self.focus == "code" else event.text
            setattr(self, self.focus, (getattr(self, self.focus) + text)[:size])
        elif event.type == pygame.KEYDOWN and self.focus and event.key != pygame.K_TAB:
            if event.key == pygame.K_BACKSPACE:
                setattr(self, self.focus, getattr(self, self.focus)[:-1])
            elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self.blur()
        elif event.type == pygame.KEYDOWN and self.buttons:
            stops = [rect for rect, _ in self.buttons]
            if event.key == pygame.K_TAB:
                self.blur()
                previous = bool(getattr(event, "mod", 0) & pygame.KMOD_SHIFT)
                index = stops.index(self.selected) if self.selected in stops else (0 if previous else -1)
                self.selected = stops[(index + (-1 if previous else 1)) % len(stops)]
            elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self.buttons[stops.index(self.selected) if self.selected in stops else 0][1]()
            else:
                arrows = {pygame.K_LEFT: (-1, 0), pygame.K_RIGHT: (1, 0), pygame.K_UP: (0, -1), pygame.K_DOWN: (0, 1)}
                if event.key in arrows:
                    self.move_focus(stops, *arrows[event.key])

    def move_focus(self, stops, dx, dy) -> None:
        if self.selected not in stops:
            self.selected = stops[-1] if dx + dy < 0 else stops[0]
            return
        x, y = self.selected.center
        candidates = []
        for rect in stops:
            rx, ry = rect.centerx - x, rect.centery - y
            forward, across = rx * dx + ry * dy, abs(rx * dy - ry * dx)
            if forward > 0:
                candidates.append((forward + across * 3, rect))
        if candidates:
            self.selected = min(candidates, key=lambda candidate: candidate[0])[1]
