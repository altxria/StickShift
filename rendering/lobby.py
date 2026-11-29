"""Mouse-driven in-game room panel shared by desktop and browser."""

import pygame

from core.browser import IS_BROWSER

INK = (10, 20, 33)
PANEL = (18, 35, 52)
PAPER = (230, 246, 245)
MUTED = (150, 186, 201)
ACCENT = (109, 221, 210)


class LobbyPanel:
    def __init__(self, session) -> None:
        self.session = session
        self.name = session.name or "Player"
        self.url = session.url
        self.code = ""
        self.focus = ""
        self.font = pygame.font.Font(None, 26)
        self.small = pygame.font.Font(None, 21)
        self.title = pygame.font.Font(None, 49)
        self.buttons = []

    def label(self, text, x, y, color=PAPER, font=None) -> None:
        self.surface.blit((font or self.font).render(text, True, color), (x, y))

    def button(self, x, y, width, text, callback) -> None:
        rect = pygame.Rect(x, y, width, 39)
        pygame.draw.rect(self.surface, (26, 61, 78), rect, border_radius=5)
        pygame.draw.rect(self.surface, (66, 111, 126), rect, 1, border_radius=5)
        label = self.small.render(text, True, PAPER)
        self.surface.blit(label, label.get_rect(center=rect.center))
        self.buttons.append((rect, callback))

    def field(self, name, label, x, y, width) -> None:
        self.label(label, x, y - 20, MUTED, self.small)
        self.button(x, y, width, getattr(self, name)[-46:] + ("|" if self.focus == name else ""),
                    lambda: self.select(name))

    def select(self, name: str) -> None:
        self.focus = name
        pygame.key.start_text_input()

    def blur(self) -> None:
        self.focus = ""
        pygame.key.stop_text_input()

    def create_or_join(self, kind: str) -> None:
        self.blur()
        self.session.name = self.name.strip()
        fields = {"name": self.session.name}
        if kind == "join":
            fields["code"] = self.code.strip().upper()
        try:
            self.session.connect(self.url.strip(), kind, **fields)
        except ValueError as error:
            self.session.status = str(error)

    def draw(self, surface: pygame.Surface, back, local_size) -> None:
        self.surface = surface
        self.buttons.clear()
        session = self.session
        surface.fill(INK)
        pygame.draw.rect(surface, PANEL, (202, 64, 876, 596), border_radius=12)
        self.label("STICKSHIFT / ONLINE", 244, 95, ACCENT, self.title)
        self.button(895, 97, 140, "Back to local", back)
        self.label("ELEMENTAL BATTLEFIELD  /  PRIVATE ROOMS  /  2–4 PLAYERS", 246, 154, MUTED, self.small)
        lobby = session.lobby
        if not lobby:
            self.field("name", "PLAYER NAME", 246, 215, 260)
            self.field("code", "ROOM CODE", 522, 215, 145)
            self.field("url", "SERVER URL", 246, 296, 445)
            self.button(246, 363, 167, "Create private room", lambda: self.create_or_join("create"))
            self.button(425, 363, 155, "Join by code", lambda: self.create_or_join("join"))
            if session.token:
                self.button(592, 363, 157, "Resume room", lambda: session.connect(session.url, "resume", token=session.token))
            self.label("LOCAL KEYBOARD MATCH", 246, 463, MUTED, self.small)
            for count in (2, 3, 4):
                self.button(246 + (count - 2) * 135, 492, 125, f"{count} players", lambda n=count: local_size(n))
            if not self.url and IS_BROWSER:
                self.label("Online needs a server URL (wss:// on HTTPS). Local play is available now.", 246, 420, MUTED, self.small)
        else:
            self.label(f"ROOM  {lobby['code']}   /   SHARE THIS CODE", 246, 203, ACCENT)
            self.label(f"{lobby['stocks']} STOCKS    /    {lobby['seconds'] or 'NO'} TIME LIMIT (SECONDS)", 246, 241, MUTED, self.small)
            for i, player in enumerate(lobby["players"]):
                state = "OFFLINE" if not player["connected"] else "READY" if player["ready"] else "WAITING"
                suffix = ("  HOST" if i == 0 else "") + ("  YOU" if i == session.player else "")
                self.label(f"P{i + 1}   {player['name']}    /    {player['character'].upper()}    /    {state}{suffix}",
                           246, 284 + i * 36)
            player = lobby["players"][session.player]
            self.button(246, 450, 100, "Fire", lambda: session.send("choose", character="fire"))
            self.button(358, 450, 100, "Water", lambda: session.send("choose", character="water"))
            self.button(470, 450, 110, "Unready" if player["ready"] else "Ready", lambda: session.send("ready", ready=not player["ready"]))
            if session.player == 0:
                self.button(596, 450, 130, "Start match", lambda: session.send("start"))
                self.button(246, 507, 134, "Cycle stocks", lambda: session.send("rules", stocks=lobby["stocks"] % 9 + 1, seconds=lobby["seconds"]))
                times = (0, 60, 180, 300)
                seconds = next((value for value in times if value > lobby["seconds"]), 0)
                self.button(394, 507, 134, "Cycle timer", lambda: session.send("rules", stocks=lobby["stocks"], seconds=seconds))
            self.button(895, 550, 140, "Leave room", session.leave)
        self.label(session.status[:88] or "All online players use A/D, W/S, F/G/H.", 246, 606, ACCENT, self.small)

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
