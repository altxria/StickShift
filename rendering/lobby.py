"""In-game local setup, public directory, and private room screens."""

from dataclasses import replace

import pygame

from characters import DEFAULT_LINEUP, ROSTER
from core.browser import IS_BROWSER
from multiplayer.client import ONLINE_UNAVAILABLE
from multiplayer.protocol import CODE
from rendering.stage_art import paint_stage
from stages.catalog import STAGES

INK = (10, 20, 33)
PANEL = (18, 35, 52)
PAPER = (230, 246, 245)
MUTED = (150, 186, 201)
ACCENT = (109, 221, 210)
PAGE_SIZE = 5
ROLES = {"fire": "Rushdown", "water": "Midrange", "earth": "Heavyweight", "air": "Aerial mobility",
         "lightning": "Speed / combos", "ice": "Space control"}


def next_timer(seconds: int) -> int:
    return next((value for value in (0, 60, 180, 300, 480) if value > seconds), 0)


def timer_label(seconds: int) -> str:
    return f"{seconds // 60}:{seconds % 60:02}" if seconds else "Untimed"


def next_choice(keys, current):
    choices = tuple(keys)
    return choices[(choices.index(current) + 1) % len(choices)] if current in choices else choices[0]


class LobbyPanel:
    def __init__(self, session, rules, lineup=DEFAULT_LINEUP, *, settings=None, save_settings=None, quit_game=None) -> None:
        self.session = session
        self.name = session.name or "Player"
        self.code = ""
        self.focus = ""
        self.page = "home"
        self.list_page = 0
        self.local_rules = rules
        self.local_count = len(lineup)
        self.local_lineup = list(lineup) + [DEFAULT_LINEUP[i % 2] for i in range(len(lineup), 4)]
        self.settings = settings
        self.save_settings = save_settings
        self.quit_game = quit_game
        self.dummy_damage = 0
        self.selected = -1
        self.font = pygame.font.Font(None, 27)
        self.small = pygame.font.Font(None, 22)
        self.title = pygame.font.Font(None, 57)
        self.buttons = []
        self.backdrop = paint_stage(STAGES["battlefield"])
        self.previews = {("battlefield", False): pygame.transform.smoothscale(self.backdrop, (280, 157))}
        self.dim = pygame.Surface(self.backdrop.get_size(), pygame.SRCALPHA)
        self.dim.fill((7, 16, 28, 160))

    def label(self, text, x, y, color=PAPER, font=None) -> None:
        self.surface.blit((font or self.font).render(text, True, color), (x, y))

    def button(self, x, y, width, text, callback, *, primary=False) -> None:
        rect = pygame.Rect(x, y, width, 40)
        bg = (102, 207, 196) if primary and callback else (26, 61, 78) if callback else (24, 44, 60)
        fg = INK if primary and callback else PAPER if callback else MUTED
        pygame.draw.rect(self.surface, bg, rect, border_radius=5)
        selected = callback and len(self.buttons) == self.selected
        pygame.draw.rect(self.surface, ACCENT if selected else (66, 111, 126), rect, 2 if selected else 1, border_radius=5)
        label = self.small.render(text, True, fg)
        self.surface.blit(label, label.get_rect(center=rect.center))
        if callback:
            self.buttons.append((rect, callback))

    def field(self, name, label, x, y, width, placeholder="") -> None:
        self.label(label, x, y - 21, MUTED, self.small)
        text = getattr(self, name)
        text = text + "|" if self.focus == name else text or placeholder
        while self.small.size(text)[0] > width - 22:
            text = text[1:]
        self.button(x, y, width, text, lambda: self.select(name))

    def select(self, name: str) -> None:
        self.focus = name
        pygame.key.start_text_input()

    def blur(self) -> None:
        self.focus = ""
        pygame.key.stop_text_input()

    def open(self, page: str, *, clear_status: bool = True) -> None:
        self.blur()
        self.page = page
        self.buttons.clear()
        self.selected = -1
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
        self.session.request(kind, **fields)

    def room_action(self, kind: str, **fields) -> None:
        if not self.session.send(kind, **fields):
            self.session.status = "Not connected. Wait for the room to reconnect."

    def draw(self, surface: pygame.Surface, resume_local, start_local, start_training) -> None:
        self.surface = surface
        self.buttons.clear()
        surface.blit(self.backdrop, (0, 0))
        surface.blit(self.dim, (0, 0))
        pygame.draw.rect(surface, PANEL, (202, 61, 876, 598), border_radius=13)
        pygame.draw.rect(surface, (44, 78, 96), (202, 61, 876, 598), 1, border_radius=13)
        lobby = self.session.lobby
        headings = {"home": "StickShift", "local": "Local match", "public": "Public rooms",
                    "private": "Private rooms", "private_create": "Create private room",
                    "private_join": "Join private room", "help": "Controls", "settings": "Settings",
                    "training": "Training"}
        title = f"{lobby.get('visibility', 'private').title()} lobby" if lobby else headings[self.page]
        self.label(title.upper(), 244, 91, ACCENT, self.title)
        self.label("5 ARENAS  /  6 FIGHTERS  /  2–4 PLAYERS", 246, 151, MUTED, self.small)
        pygame.draw.line(surface, (44, 78, 96), (246, 183), (1034, 183))
        if lobby:
            self.draw_room(lobby)
        elif self.page == "home":
            self.draw_home(resume_local)
        elif self.page == "local":
            self.draw_local(start_local)
        elif self.page == "public":
            self.draw_public()
        elif self.page.startswith("private"):
            self.draw_private()
        elif self.page == "settings":
            self.draw_settings()
        elif self.page == "training":
            self.draw_training(start_training)
        else:
            self.draw_help()
        if not lobby and self.page != "home":
            self.button(904, 92, 130, "Back", self.go_back)
        self.label(self.session.status[:92], 246, 620, ACCENT, self.small)

    def go_back(self) -> None:
        self.session.leave()
        self.open("private" if self.page in ("private_create", "private_join") else "home")

    def draw_home(self, resume_local) -> None:
        self.button(246, 229, 246, "Local match", lambda: self.open("local"), primary=True)
        self.label("Share a keyboard.", 515, 242, MUTED, self.small)
        self.button(246, 302, 246, "Public rooms", lambda: self.open("public"))
        self.label("Host or browse open rooms.", 515, 315, MUTED, self.small)
        self.button(246, 375, 246, "Private rooms", lambda: self.open("private"))
        self.label("Invite friends by code.", 515, 388, MUTED, self.small)
        self.button(246, 448, 246, "Controls", lambda: self.open("help"))
        self.label("Movement, combat, and keyboard layouts.", 515, 461, MUTED, self.small)
        self.button(788, 229, 246, "Training", lambda: self.open("training"))
        self.button(788, 302, 246, "Settings", lambda: self.open("settings"))
        if self.quit_game and not IS_BROWSER:
            self.button(788, 375, 246, "Exit game", self.quit_game)
        self.label("ARROWS / TAB SELECT     ENTER CONFIRM", 788, 559, MUTED, self.small)
        if resume_local:
            self.button(246, 535, 246, "Resume local match", resume_local)
        elif self.session.token and not self.session.transport:
            self.button(246, 535, 246, "Resume online room",
                         lambda: self.session.request("resume", token=self.session.token))

    def draw_local(self, start_local) -> None:
        self.label("PLAYERS", 246, 213, MUTED, self.small)
        for count in (2, 3, 4):
            self.button(246 + (count - 2) * 104, 238, 94, f"{count} players",
                        lambda n=count: setattr(self, "local_count", n), primary=count == self.local_count)
        for index in range(self.local_count):
            character = self.local_lineup[index]
            y = 302 + index * 53
            self.label(f"P{index + 1}", 246, y + 11, character.color)
            self.button(310, y, 116, character.name, lambda i=index: self.cycle_fighter(i))
            self.label(ROLES.get(character.id, ""), 444, y + 13, MUTED, self.small)
        self.label("MATCH SETTINGS", 640, 213, MUTED, self.small)
        rules = self.local_rules
        self.button(640, 238, 170, f"Stocks: {rules.stocks}",
                    lambda: setattr(self, "local_rules", replace(self.local_rules, stocks=self.local_rules.stocks % 9 + 1)))
        self.button(826, 238, 170, f"Timer: {timer_label(rules.duration_seconds)}",
                    lambda: setattr(self, "local_rules", replace(self.local_rules,
                                                                 duration_seconds=next_timer(self.local_rules.duration_seconds))))
        stage = STAGES[rules.stage_id]
        self.button(640, 289, 200, stage.name + "  >", self.cycle_stage)
        if stage.vent:
            self.button(855, 289, 141, f"Hazards: {'On' if rules.hazards else 'Off'}",
                        lambda: setattr(self, "local_rules", replace(self.local_rules, hazards=not self.local_rules.hazards)))
        self.surface.blit(self.preview(stage.id), (640, 345))
        self.label(stage.theme, 640, 509, MUTED, self.small)
        self.button(790, 530, 244, "Start match",
                    lambda: start_local(self.local_rules, tuple(self.local_lineup[:self.local_count])), primary=True)

    def cycle_fighter(self, index: int) -> None:
        self.local_lineup[index] = ROSTER[next_choice(ROSTER, self.local_lineup[index].id)]

    def cycle_stage(self) -> None:
        stage = next_choice(STAGES, self.local_rules.stage_id)
        self.local_rules = replace(self.local_rules, stage_id=stage, hazards=False)

    def preview(self, stage_id: str, *, small: bool = False) -> pygame.Surface:
        key = (stage_id, small)
        if key not in self.previews:
            image = self.preview(stage_id) if small else paint_stage(STAGES[stage_id])
            self.previews[key] = pygame.transform.smoothscale(image, (177, 99) if small else (280, 157))
        return self.previews[key]

    def online_fields(self) -> None:
        self.field("name", "PLAYER NAME", 246, 223, 230)
        if not self.session.url:
            self.label(ONLINE_UNAVAILABLE, 500, 235, MUTED, self.small)

    def draw_public(self) -> None:
        self.online_fields()
        self.button(246, 281, 170, "Create public room", lambda: self.create_or_join("create", visibility="public"), primary=True)
        self.button(434, 281, 122, "Refresh list", self.refresh_rooms)
        rooms = self.session.public_rooms
        self.list_page = min(self.list_page, max(0, (len(rooms) - 1) // PAGE_SIZE))
        offset = self.list_page * PAGE_SIZE
        if not rooms:
            self.label("No public rooms listed. Create one or refresh.", 246, 359, MUTED)
        for i, room in enumerate(rooms[offset:offset + PAGE_SIZE]):
            y = 334 + i * 46
            self.label(f"{room['host']}'s room    /    {room['count']}/4    /    {room['stocks']} stocks    /    "
                       f"{timer_label(room['seconds'])}", 246, y + 11)
            self.button(910, y, 124, "Join room", lambda code=room["code"]: self.create_or_join("join", public_code=code))
        if self.list_page:
            self.button(246, 570, 100, "Previous", lambda: setattr(self, "list_page", self.list_page - 1))
        if offset + PAGE_SIZE < len(rooms):
            self.button(358, 570, 100, "Next", lambda: setattr(self, "list_page", self.list_page + 1))

    def draw_private(self) -> None:
        if self.page == "private":
            self.button(246, 234, 212, "Create private room", lambda: self.open("private_create"), primary=True)
            self.label("Choose a code or have the server generate one.", 483, 246, MUTED)
            self.button(246, 310, 212, "Join private room", lambda: self.open("private_join"))
            self.label("Enter the code your host shared with you.", 483, 322, MUTED)
            return
        creating = self.page == "private_create"
        self.online_fields()
        self.field("code", "ROOM CODE (OPTIONAL)" if creating else "ROOM CODE", 246, 314, 230,
                   "Leave blank to generate" if creating else "Six-character code")
        self.label("Six letters or digits 2–9. Private rooms never appear in the public list.", 246, 383, MUTED, self.small)
        self.button(246, 433, 188, "Create room" if creating else "Join room",
                    lambda: self.create_or_join("create" if creating else "join"), primary=True)

    def draw_room(self, lobby) -> None:
        public = lobby.get("visibility") == "public"
        self.label("LISTED IN PUBLIC ROOMS" if public else f"INVITE CODE:  {lobby['code']}", 246, 211, ACCENT)
        self.label("MATCH SETTINGS", 720, 214, MUTED, self.small)
        players = lobby["players"]
        for index, player in enumerate(players):
            state = "OFFLINE" if not player["connected"] else "READY" if player["ready"] else "WAITING"
            suffix = ("  HOST" if index == 0 else "") + ("  YOU" if index == self.session.player else "")
            self.label(f"P{index + 1}  {player['name']}  /  {player['character'].upper()}  /  {state}{suffix}",
                       246, 263 + index * 39)
        host = self.session.player == 0
        player = players[self.session.player]
        self.button(720, 244, 140, f"Stocks: {lobby['stocks']}",
                    (lambda: self.room_action("rules", stocks=lobby["stocks"] % 9 + 1, seconds=lobby["seconds"])) if host else None)
        self.button(874, 244, 160, f"Timer: {timer_label(lobby['seconds'])}",
                    (lambda: self.room_action("rules", stocks=lobby["stocks"], seconds=next_timer(lobby["seconds"]))) if host else None)
        stage = STAGES.get(lobby.get("stage"), STAGES["battlefield"])
        self.button(720, 293, 170, stage.name + ("  >" if host else ""),
                    (lambda: self.room_action("rules", stocks=lobby["stocks"], seconds=lobby["seconds"],
                                              stage=next_choice(STAGES, stage.id), hazards=False)) if host else None)
        if stage.vent:
            hazards = lobby.get("hazards", False)
            self.button(899, 293, 135, f"Hazards: {'On' if hazards else 'Off'}",
                        (lambda: self.room_action("rules", stocks=lobby["stocks"], seconds=lobby["seconds"],
                                                  stage=stage.id, hazards=not hazards)) if host else None)
        self.surface.blit(self.preview(stage.id, small=True), (720, 346))
        for index, (key, character) in enumerate(ROSTER.items()):
            self.button(246 + (index % 3) * 114, 452 + (index // 3) * 46, 104, character.name,
                        lambda k=key: self.room_action("choose", character=k), primary=player["character"] == key)
        self.button(595, 461, 115, "Unready" if player["ready"] else "Ready",
                    lambda: self.room_action("ready", ready=not player["ready"]))
        startable = host and len(players) >= 2 and all(p["ready"] and p["connected"] for p in players)
        self.button(834, 461, 200, "Start match", (lambda: self.room_action("start")) if startable else None, primary=True)
        self.label("Everyone is ready." if startable else "Waiting for at least two ready players." if host
                   else "The host starts the match when everyone is ready.",
                   246, 545, MUTED, self.small)
        self.button(895, 91, 139, "Leave room", self.leave_room)

    def leave_room(self) -> None:
        page = "public" if self.session.lobby.get("visibility") == "public" else "private"
        self.session.leave()
        self.open(page)

    def draw_help(self) -> None:
        self.label("P1 / ONLINE:  A/D move   W jump   S drop   F attack   G special   H shield", 246, 230)
        self.label("P2:  Arrow keys   J attack   K special   L shield", 246, 277)
        self.label("P3:  Z/C move   X jump   V drop   B attack   N special   M shield", 246, 324)
        self.label("P4:  Numpad 4/6 move   8 jump   5 drop   1 attack   2 special   3 shield", 246, 371)
        self.label("Hold a direction to change specials. Up + Special recovers offstage.", 246, 448, MUTED)
        self.label("Tap Shield just before impact to parry. Hold it to block normally.", 246, 495, MUTED)

    def draw_settings(self) -> None:
        config = self.settings
        self.label("PRESENTATION", 246, 216, MUTED, self.small)
        for index, (field, label) in enumerate((("dynamic_camera", "Camera tracking"), ("particles", "Particles"),
                                                ("show_fps", "FPS counter"), ("show_hitboxes", "Hitbox overlay"))):
            self.button(246, 248 + index * 55, 221, f"{label}: {'On' if getattr(config, field) else 'Off'}",
                        lambda key=field: self.change_settings(**{key: not getattr(self.settings, key)}))
        self.label("DISPLAY", 570, 216, MUTED, self.small)
        if IS_BROWSER:
            self.label("Browser view automatically fits the page.", 570, 251, MUTED)
        else:
            resolutions = ((960, 540), (1280, 720), (1600, 900), (1920, 1080))
            size = next((r for r in resolutions if r > config.resolution), resolutions[0])
            self.button(570, 248, 230, f"Resolution: {config.resolution[0]} × {config.resolution[1]}",
                        lambda: self.change_settings(resolution=size))
            self.button(570, 303, 230, f"Fullscreen: {'On' if config.fullscreen else 'Off'}",
                        lambda: self.change_settings(fullscreen=not self.settings.fullscreen))
        self.label("AUDIO", 818, 216, MUTED, self.small)
        for index, (field, label) in enumerate((("master_volume", "Master"), ("music_volume", "Music"),
                                                ("effects_volume", "Effects"))):
            self.button(818, 248 + index * 55, 216, f"{label}: {getattr(config, field)}%",
                        lambda key=field: self.change_settings(**{key: ((getattr(self.settings, key) // 25 + 1) * 25) % 125}))
        self.label("Changes save automatically. Hitbox mode uses a fixed camera.", 246, 541, MUTED, self.small)

    def change_settings(self, **fields) -> None:
        self.settings = self.save_settings(replace(self.settings, **fields))

    def draw_training(self, start_training) -> None:
        self.label("Unlimited stocks. The dummy doesn't take actions.", 246, 221)
        for index, label in enumerate(("FIGHTER", "DUMMY")):
            y = 268 + index * 75
            self.label(label, 246, y, MUTED, self.small)
            self.button(246, y + 22, 150, self.local_lineup[index].name, lambda i=index: self.cycle_fighter(i))
        self.button(438, 365, 183, f"Dummy damage: {self.dummy_damage}%",
                    lambda: setattr(self, "dummy_damage", (self.dummy_damage + 25) % 225))
        self.surface.blit(self.preview("battlefield"), (724, 276))
        self.button(790, 530, 244, "Start training",
                    lambda: start_training(tuple(self.local_lineup[:2]), self.dummy_damage), primary=True)

    def draw_pause(self, surface, resume, restart, back, *, training=False) -> None:
        self.surface = surface
        self.buttons.clear()
        surface.blit(self.dim, (0, 0))
        pygame.draw.rect(surface, PANEL, (421, 203, 438, 326), border_radius=14)
        self.label("TRAINING PAUSED" if training else "MATCH PAUSED", 471, 237, ACCENT, self.title)
        self.button(475, 328, 330, "Resume  /  Esc", resume, primary=True)
        self.button(475, 384, 330, "Reset positions and damage" if training else "Restart match", restart)
        self.button(475, 440, 330, "Return to menu", back)

    def handle(self, event, mouse_position) -> None:
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for index, (rect, callback) in enumerate(self.buttons):
                if rect.collidepoint(mouse_position):
                    self.selected = index
                    callback()
                    return
            self.blur()
        elif event.type == pygame.TEXTINPUT and self.focus:
            size = {"name": 18, "code": 6}[self.focus]
            text = event.text.upper() if self.focus == "code" else event.text
            setattr(self, self.focus, (getattr(self, self.focus) + text)[:size])
        elif event.type == pygame.KEYDOWN and self.focus:
            if event.key == pygame.K_BACKSPACE:
                setattr(self, self.focus, getattr(self, self.focus)[:-1])
            elif event.key == pygame.K_RETURN:
                self.blur()
        elif event.type == pygame.KEYDOWN and self.buttons:
            if event.key in (pygame.K_DOWN, pygame.K_RIGHT, pygame.K_TAB):
                self.selected = (self.selected + 1) % len(self.buttons)
            elif event.key in (pygame.K_UP, pygame.K_LEFT):
                self.selected = (self.selected - 1) % len(self.buttons) if self.selected >= 0 else len(self.buttons) - 1
            elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER) and 0 <= self.selected < len(self.buttons):
                self.buttons[self.selected][1]()
