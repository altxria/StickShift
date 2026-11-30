"""Shared client session with interchangeable desktop and browser transports."""

import asyncio
from collections import deque
from math import floor
from time import monotonic
from urllib.parse import urlsplit

from core.browser import IS_BROWSER, bridge, store, stored
from controls.state import InputState
from core.config import DATA_DIR, SIMULATION_HZ
from core.settings import read_json_object
from multiplayer.protocol import SERVER_LIMIT, VERSION, ProtocolVersionError, decode, encode, input_fields, unpack_snapshot

ONLINE_UNAVAILABLE = "Online play is unavailable in this build. You can still play locally."


def configured_url() -> str:
    value = read_json_object(DATA_DIR / "online.json").get("url")
    return value if isinstance(value, str) and value else ("" if IS_BROWSER else "ws://127.0.0.1:8765")


def validate_url(url: str) -> str:
    parts = urlsplit(url)
    if (len(url) > 240 or any(c.isspace() for c in url) or parts.scheme not in ("ws", "wss") or not parts.hostname
            or parts.username is not None or parts.password is not None or parts.fragment):
        raise ValueError("Enter a ws:// or wss:// server URL")
    if parts.port == 0:
        raise ValueError("Invalid server port")
    return url


class DesktopTransport:
    def __init__(self, url: str) -> None:
        self.status = 1
        self.inbox = deque(maxlen=128)
        self.outbox = asyncio.Queue(maxsize=96)
        self.task = asyncio.create_task(self._connect(url))

    async def _connect(self, url: str) -> None:
        from websockets.asyncio.client import connect
        from websockets.exceptions import WebSocketException

        async def receive(socket):
            async for message in socket:
                if len(self.inbox) >= self.inbox.maxlen:
                    break
                self.inbox.append(message)

        async def send(socket):
            while True:
                await socket.send(await self.outbox.get())

        try:
            async with connect(url, max_size=SERVER_LIMIT, max_queue=16, open_timeout=12, close_timeout=1,
                               compression=None) as socket:
                self.status = 2
                tasks = (asyncio.create_task(receive(socket)), asyncio.create_task(send(socket)))
                try:
                    await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
                finally:
                    for task in tasks:
                        task.cancel()
                    await asyncio.gather(*tasks, return_exceptions=True)
        except (OSError, TimeoutError, WebSocketException, ValueError):
            pass
        finally:
            self.status = 3

    def take(self):
        return self.inbox.popleft() if self.inbox else ""

    def send(self, text: str) -> bool:
        if self.status != 2 or self.outbox.full():
            return False
        self.outbox.put_nowait(text)
        return True

    def close(self) -> None:
        self.task.cancel()


class BrowserTransport:
    def __init__(self, url: str) -> None:
        bridge().open(url)

    @property
    def status(self) -> int:
        return int(bridge().status())

    def take(self) -> str:
        return str(bridge().take())

    def send(self, text: str) -> bool:
        return bool(bridge().send(text))

    def close(self) -> None:
        bridge().close()


class OnlineSession:
    def __init__(self) -> None:
        # Deployment configuration wins; don't revive an endpoint entered in an older build.
        self.url = configured_url()
        self.name = stored("name")
        self.token = stored("room:" + self.url, session=True) if self.url else ""
        self.transport = None
        self.pending = None
        self.lobby: dict = {}
        self.public_rooms: list[dict] = []
        self.player = 0
        self.match = 0
        self.sequence = 0
        self.ack = 0
        self.frames = deque(maxlen=16)
        self.effects = []
        self.status = "Create a room or enter a code."
        self.rtt = None
        self.last_pong = self.ping_at = 0.0
        self.retry_at = 0.0
        self.playhead = None
        self.accept_identity = False
        self.unsent = InputState()

    def connect(self, url: str, kind: str, **fields) -> None:
        if not url:
            self.status = ONLINE_UNAVAILABLE
            return
        try:
            url = validate_url(url)
        except ValueError:
            self.status = ONLINE_UNAVAILABLE
            return
        self.close()
        self.url = url
        self.accept_identity = kind != "list_rooms"
        self.retry_at = 0
        if kind != "resume":
            self.token = ""
            store("room:" + url, "", session=True)
        self.status = "Connecting…"
        self.pending = encode(kind, **fields)
        self.last_pong = monotonic()
        self.ping_at = 0
        self.transport = (BrowserTransport if IS_BROWSER else DesktopTransport)(url)

    def request(self, kind: str, **fields) -> None:
        self.connect(self.url, kind, **fields)

    def list_rooms(self) -> None:
        if not self.lobby and self.send("list_rooms"):
            self.status = "Finding public rooms…"
        else:
            self.public_rooms.clear()
            self.request("list_rooms")

    def close(self) -> None:
        if self.transport:
            self.transport.close()
        self.transport = self.pending = None

    def leave(self) -> None:
        self.send("leave")
        store("room:" + self.url, "", session=True)
        self.token = ""
        self.accept_identity = False
        self.lobby.clear()
        self.frames.clear()
        self.effects.clear()
        self.playhead = None
        self.match = self.sequence = self.ack = 0
        self.unsent = InputState()
        self.status = "Create a room or enter a code."
        self.pending = None
        self.retry_at = 0

    def send(self, kind: str, **fields) -> bool:
        return bool(self.transport and self.transport.send(encode(kind, **fields)))

    def input(self, state) -> None:
        if self.match and self.frames and not self.frames[-1].result:
            state = state.with_pending(self.unsent)
            if self.send("input", match=self.match, seq=self.sequence + 1, **input_fields(state)):
                self.sequence += 1
                self.unsent = InputState()
            else:
                self.unsent = state

    def poll(self, now: float) -> None:
        if not self.transport:
            if self.token and self.retry_at and now >= self.retry_at:
                self.retry_at = 0
                self.connect(self.url, "resume", token=self.token)
            return
        transport = self.transport
        if transport.status == 2:
            if self.pending and transport.send(self.pending):
                self.pending = None
            if now - self.ping_at >= 3:
                self.ping_at = now
                self.send("ping", id=int(now * 1000) % (2**30))
            for _ in range(48):
                raw = transport.take()
                if not raw:
                    break
                try:
                    self.receive(decode(raw, SERVER_LIMIT), now)
                except ProtocolVersionError as error:
                    self.close()
                    self.retry_at = 0
                    self.status = (f"Site v{VERSION}, server v{error.received}. Deploy matching builds, then reload."
                                   if error.received < VERSION else
                                   f"Site v{VERSION}, server v{error.received}. Reload the site to update.")
                    return
                except (KeyError, TypeError, ValueError, IndexError):
                    self.status = "Server sent an invalid message."
                    self.close()
                    return
        if transport.status == 3 or now - self.last_pong > 17:
            self.close()
            self.status = ("Connection lost. Reconnecting…" if self.token else
                           "Online rooms are temporarily unavailable. Try again or play locally.")
            if self.token:
                self.retry_at = now + 2

    def receive(self, message: dict, now: float) -> None:
        kind = message["type"]
        if kind == "identity":
            if not self.accept_identity:
                self.send("leave")
                return
            self.player, self.token = message["player"], message["token"]
            store("room:" + self.url, self.token, session=True)
            store("name", self.name)
        elif kind == "pong":
            self.last_pong = now
            self.rtt = max(0, round((now - self.ping_at) * 1000))
        elif kind == "room_list":
            self.public_rooms = message["rooms"]
            self.status = ""
        elif kind == "lobby":
            if not self.token:
                return
            self.lobby = message
            self.status = ""
            if not message["running"]:
                self.frames.clear()
                self.effects.clear()
                self.playhead = None
        elif kind == "error":
            self.status = message["text"]
            if self.status == "Room session expired":
                self.leave()
                self.status = ("The host removed you from the lobby." if message.get("reason") == "kicked"
                               else "Room session expired. Create or join a room.")
        elif kind == "replaced":
            self.leave()
            self.status = "This session was opened in another tab."
        elif kind == "state":
            if not self.token or not self.lobby.get("running"):
                return
            snapshot = unpack_snapshot(message["state"])
            if message["match"] != self.match:
                self.match = message["match"]
                self.sequence = 0
                self.unsent = InputState()
                self.frames.clear()
                self.effects.clear()
                self.playhead = None
            self.ack = message["ack"][self.player]
            if not self.frames or snapshot.tick > self.frames[-1].tick:
                self.frames.append(snapshot)
                if snapshot.effects:
                    self.effects.append((snapshot.tick, snapshot.effects))

    def sample(self, elapsed: float):
        """Advance a small buffered interpolation timeline, never extrapolating combat."""
        if not self.frames:
            return None
        newest = self.frames[-1]
        if newest.result:
            return newest, newest, 1.0
        target = max(self.frames[0].tick, newest.tick - 3)
        if self.playhead is None or self.playhead < target - 12:
            self.playhead = float(target)
        else:
            adjustment = max(0.7, min(1.25, 1 + (target - self.playhead) * 0.1))
            self.playhead = min(newest.tick, self.playhead + elapsed * SIMULATION_HZ * adjustment)
        previous = self.frames[0]
        for current in self.frames:
            if current.tick > floor(self.playhead):
                return previous, current, (self.playhead - previous.tick) / max(1, current.tick - previous.tick)
            previous = current
        return newest, newest, 1.0
