"""In-game local setup, public directory, and private room screens."""

from dataclasses import replace

import pygame

from characters import DEFAULT_LINEUP
from multiplayer.protocol import CODE

INK = (10, 20, 33)
PANEL = (18, 35, 52)
PAPER = (230, 246, 245)
MUTED = (150, 186, 201)
ACCENT = (109, 221, 210)
PAGE_SIZE = 5


def next_timer(seconds: int) -> int:
    return next((value for value in (0, 60, 180, 300, 480) if value > seconds), 0)


def timer_label(seconds: int) -> str:
    return f"{seconds // 60}:{seconds % 60:02}" if seconds else "Untimed"


class LobbyPanel:
    def __init__(self, session, rules, lineup=DEFAULT_LINEUP) -> None:
        self.session = session
        self.name = session.name or "Player"
        self.url = session.url
        self.code = ""
        self.focus = ""
        self.page = "home"
        self.list_page = 0
        self.local_rules = rules
        self.local_count = len(lineup)
        self.local_lineup = list(lineup) + [DEFAULT_LINEUP[i % 2] for i in range(len(lineup), 4)]
        self.font = pygame.font.Font(None, 27)
        self.small = pygame.font.Font(None, 22)
        self.title = pygame.font.Font(None, 57)
        self.buttons = []

    def label(self, text, x, y, color=PAPER, font=None) -> None:
        self.surface.blit((font or self.font).render(text, True, color), (x, y))

    def button(self, x, y, width, text, callback, *, primary=False) -> None:
        rect = pygame.Rect(x, y, width, 40)
        bg = (102, 207, 196) if primary and callback else (26, 61, 78) if callback else (24, 44, 60)
        fg = INK if primary and callback else PAPER if callback else MUTED
        pygame.draw.rect(self.surface, bg, rect, border_radius=5)
        pygame.draw.rect(self.surface, (66, 111, 126), rect, 1, border_radius=5)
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
        if clear_status:
            self.session.status = ""
        if page == "public":
            self.list_page = 0
            if self.url:
                self.refresh_rooms()
        elif page in ("private_create", "private_join"):
            self.code = ""

    def refresh_rooms(self) -> None:
        self.blur()
        try:
            self.session.list_rooms(self.url.strip())
        except ValueError as error:
            self.session.status = str(error)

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
        try:
            self.session.connect(self.url.strip(), kind, **fields)
        except ValueError as error:
            self.session.status = str(error)

    def room_action(self, kind: str, **fields) -> None:
        if not self.session.send(kind, **fields):
            self.session.status = "Not connected. Wait for the room to reconnect."

    def draw(self, surface: pygame.Surface, resume_local, start_local) -> None:
        self.surface = surface
        self.buttons.clear()
        surface.fill(INK)
        pygame.draw.rect(surface, PANEL, (202, 61, 876, 598), border_radius=13)
        pygame.draw.rect(surface, (44, 78, 96), (202, 61, 876, 598), 1, border_radius=13)
        lobby = self.session.lobby
        headings = {"home": "StickShift", "local": "Local match", "public": "Public rooms",
                    "private": "Private rooms", "private_create": "Create private room",
                    "private_join": "Join private room", "help": "Controls"}
        title = f"{lobby.get('visibility', 'private').title()} lobby" if lobby else headings[self.page]
        self.label(title.upper(), 244, 91, ACCENT, self.title)
        self.label("ELEMENTAL BATTLEFIELD  /  FIRE & WATER  /  2–4 PLAYERS", 246, 151, MUTED, self.small)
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
        self.label("Share a keyboard. Set up a new match.", 515, 242, MUTED)
        self.button(246, 302, 246, "Public rooms", lambda: self.open("public"))
        self.label("Host a listed room or join an open one.", 515, 315, MUTED)
        self.button(246, 375, 246, "Private rooms", lambda: self.open("private"))
        self.label("Play with friends using a six-character code.", 515, 388, MUTED)
        self.button(246, 448, 246, "Controls", lambda: self.open("help"))
        self.label("Movement, combat, and keyboard layouts.", 515, 461, MUTED)
        if resume_local:
            self.button(246, 535, 246, "Resume local match", resume_local)
        elif self.session.token and not self.session.transport:
            self.button(246, 535, 246, "Resume online room",
                        lambda: self.session.connect(self.session.url, "resume", token=self.session.token))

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
        self.label("MATCH SETTINGS", 640, 213, MUTED, self.small)
        rules = self.local_rules
        self.button(640, 238, 170, f"Stocks: {rules.stocks}",
                    lambda: setattr(self, "local_rules", replace(self.local_rules, stocks=self.local_rules.stocks % 9 + 1)))
        self.button(826, 238, 170, f"Timer: {timer_label(rules.duration_seconds)}",
                    lambda: setattr(self, "local_rules", replace(self.local_rules,
                                                                 duration_seconds=next_timer(self.local_rules.duration_seconds))))
        self.label("Arena: Elemental Battlefield", 640, 305, MUTED)
        self.button(790, 530, 244, "Start match",
                    lambda: start_local(self.local_rules, tuple(self.local_lineup[:self.local_count])), primary=True)

    def cycle_fighter(self, index: int) -> None:
        self.local_lineup[index] = DEFAULT_LINEUP[int(self.local_lineup[index] == DEFAULT_LINEUP[0])]

    def online_fields(self) -> None:
        self.field("name", "PLAYER NAME", 246, 223, 230)
        self.field("url", "SERVER URL", 500, 223, 534, "Enter the room server's wss:// URL")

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
        self.label("Arena: Elemental Battlefield", 720, 306, MUTED, self.small)
        self.button(246, 461, 103, "Fire", lambda: self.room_action("choose", character="fire"), primary=player["character"] == "fire")
        self.button(361, 461, 103, "Water", lambda: self.room_action("choose", character="water"), primary=player["character"] == "water")
        self.button(477, 461, 118, "Unready" if player["ready"] else "Ready",
                    lambda: self.room_action("ready", ready=not player["ready"]))
        startable = host and len(players) >= 2 and all(p["ready"] and p["connected"] for p in players)
        self.button(834, 461, 200, "Start match", (lambda: self.room_action("start")) if startable else None, primary=True)
        self.label("Waiting for at least two ready players." if host else "The host starts the match when everyone is ready.",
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
        self.label("F4 opens this menu. Enter rematches on the results screen.", 246, 495, MUTED)

    def handle(self, event, mouse_position) -> None:
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for rect, callback in self.buttons:
                if rect.collidepoint(mouse_position):
                    callback()
                    return
            self.blur()
        elif event.type == pygame.TEXTINPUT and self.focus:
            size = {"name": 18, "code": 6, "url": 240}[self.focus]
            text = event.text.upper() if self.focus == "code" else event.text
            setattr(self, self.focus, (getattr(self, self.focus) + text)[:size])
        elif event.type == pygame.KEYDOWN and self.focus:
            if event.key == pygame.K_BACKSPACE:
                setattr(self, self.focus, getattr(self, self.focus)[:-1])
            elif event.key == pygame.K_RETURN:
                self.blur()
