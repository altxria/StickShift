"""Standalone asyncio match server. Run with python -m multiplayer.server."""

import asyncio
from dataclasses import asdict, dataclass, field, replace
from http import HTTPStatus
import os
import secrets

from websockets.asyncio.server import serve
from websockets.exceptions import ConnectionClosed

from characters import ROSTER
from controls.cpu import CPU
from controls.state import InputState
from core.config import SIMULATION_HZ
from core.game_modes import BOSS_NAME
from core.match import MATCH_COUNTDOWN, MatchRules
from core.simulation import Simulation
from multiplayer.protocol import CLIENT_LIMIT, client_message, encode, pack_snapshot, unpack_input
from stages.catalog import stage_for

GRACE = 40.0
IDLE_TIMEOUT = 22.0
INPUT_TIMEOUT = 0.4
SNAPSHOT_INTERVAL = 2
MAX_ROOMS = 80
MAX_ROOM_RESULTS = 40
ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
IDLE = InputState()


@dataclass(eq=False)
class Peer:
    queue: asyncio.Queue = field(default_factory=lambda: asyncio.Queue(maxsize=24))
    room: str = ""
    seat: "Seat | None" = None
    overloaded: bool = False

    def send(self, text: str) -> None:
        if not self.overloaded:
            try:
                self.queue.put_nowait(text)
            except asyncio.QueueFull:
                self.overloaded = True


@dataclass(eq=False)
class Seat:
    name: str
    character: str
    token: str = field(default_factory=secrets.token_urlsafe)
    peer: Peer | None = None
    ready: bool = False
    rematch: bool = False
    until: float = 0.0
    input: InputState = IDLE
    last_input: float = 0.0
    seq: int = 0
    ack: int = 0
    difficulty: str | None = None
    seat_id: str = field(default_factory=lambda: secrets.token_hex(8))

    def reset_input(self) -> None:
        self.input, self.seq, self.ack, self.last_input = IDLE, 0, 0, 0.0


@dataclass
class Room:
    code: str
    visibility: str = "private"
    seats: list[Seat] = field(default_factory=list)
    rules: MatchRules = field(default_factory=lambda: MatchRules(countdown_ticks=MATCH_COUNTDOWN))
    sim: Simulation | None = None
    match: int = 0
    effects: list = field(default_factory=list)
    cpus: dict[int, CPU] = field(default_factory=dict)

    @property
    def humans(self) -> list[Seat]:
        return [seat for seat in self.seats if seat.difficulty is None]

    @property
    def connected(self) -> bool:
        return all(seat.peer is not None for seat in self.humans)

    def send(self, text: str) -> None:
        for seat in self.seats:
            if seat.peer:
                seat.peer.send(text)

    def announce(self) -> None:
        rules = self.sim.rules if self.sim else self.rules
        self.send(encode("lobby", code=self.code, visibility=self.visibility, match=self.match, running=self.sim is not None,
                          mode=rules.mode, stocks=rules.stocks, seconds=rules.duration_seconds, stage=rules.stage_id, hazards=rules.hazards,
                          item_frequency=self.rules.item_frequency, item_weights=self.rules.item_weights, item_set=self.rules.item_set,
                         players=[dict(name=s.name if s.difficulty is None or rules.mode == "boss" else f"CPU {i + 1}",
                                       character=self.sim.lineup[i].id if self.sim else s.character,
                                       ready=s.ready or s.difficulty is not None, connected=s.peer is not None or s.difficulty is not None,
                                        rematch=s.rematch, cpu=s.difficulty, seat_id=s.seat_id) for i, s in enumerate(self.seats)]))

    @property
    def joinable(self) -> bool:
        return self.rules.mode != "boss" and self.sim is None and len(self.seats) < 4 and any(seat.peer for seat in self.humans)

    def set_mode(self, mode: str) -> None:
        if mode == self.rules.mode:
            return
        if mode == "boss" and len(self.seats) != 1:
            raise ValueError("Boss Bout is solo. Use a room with just the host.")
        if self.rules.mode == "boss":
            self.seats.pop()  # Remove only the mode's reserved CPU seat.
        if mode == "boss":
            self.seats.append(Seat(BOSS_NAME, "earth", token="", difficulty="Expert"))
        self.rules = replace(self.rules, mode=mode)

    def status(self, recipient=None) -> None:
        snapshot = pack_snapshot(self.sim.snapshot())
        snapshot["effects"] = self.effects
        text = encode("state", match=self.match, ack=[s.ack for s in self.seats], state=snapshot)
        if recipient:
            recipient.send(text)
        else:
            self.send(text)
            self.effects.clear()

    def launch(self) -> None:
        self.match += 1
        self.effects.clear()
        for seat in self.seats:
            seat.rematch = False
            seat.reset_input()
        lineup = tuple(ROSTER[s.character] for s in self.seats)
        rules = self.rules.for_mode()
        self.sim = Simulation(stage_for(rules.stage_id, len(lineup)), rules, lineup)
        self.cpus = {i: CPU(i, seat.difficulty, seed=self.match * 17 + i)
                     for i, seat in enumerate(self.seats) if seat.difficulty is not None}
        self.announce()
        self.status()


class MatchServer:
    def __init__(self) -> None:
        self.rooms: dict[str, Room] = {}
        self.tokens: dict[str, tuple[Room, Seat]] = {}
        self.connections = 0

    def handle(self, peer: Peer, message: dict, now: float) -> None:
        kind = message["type"]
        if kind == "ping":
            peer.send(encode("pong", id=message["id"]))
            return
        if kind == "list_rooms":
            rooms = [dict(code=r.code, host=r.seats[0].name, count=len(r.seats), cpus=len(r.seats) - len(r.humans),
                          stocks=r.rules.for_mode().stocks, seconds=r.rules.for_mode().duration_seconds, mode=r.rules.mode)
                     for r in self.rooms.values() if r.visibility == "public" and r.joinable]
            peer.send(encode("room_list", rooms=rooms[-MAX_ROOM_RESULTS:][::-1]))
            return
        if kind in ("create", "join", "resume"):
            if peer.seat:
                raise ValueError("Leave your current room first")
            if kind == "resume":
                room, seat = self.tokens.get(message["token"], (None, None))
                if seat is None or (seat.peer is None and seat.until <= now):
                    raise ValueError("Room session expired")
                if seat.peer:
                    seat.peer.send(encode("replaced"))
                    seat.peer.seat = None
                seat.reset_input()
            else:
                if kind == "create":
                    if len(self.rooms) >= MAX_ROOMS:
                        raise ValueError("Server is full")
                    code = message.get("code")
                    if code in self.rooms:
                        raise ValueError("That room code is already in use")
                    while not code or code in self.rooms:
                        code = "".join(secrets.choice(ALPHABET) for _ in range(6))
                    room = self.rooms[code] = Room(code, message.get("visibility", "private"))
                else:
                    room = self.rooms.get(message["code"])
                    if (room is None or not room.joinable
                            or room.visibility != message.get("visibility", room.visibility)):
                        raise ValueError("Room not found, full, or already playing")
                seat = Seat(message["name"].strip(), "water" if len(room.seats) % 2 else "fire")
                room.seats.append(seat)
                if kind == "create":
                    room.set_mode(message.get("mode", "stock"))
                self.tokens[seat.token] = room, seat
            peer.seat, peer.room, seat.peer = seat, room.code, peer
            self._identity(room, peer)
            room.announce()
            if room.sim:
                room.status(peer)
            return

        seat = peer.seat
        if seat is None:
            return
        room = self.rooms[peer.room]
        if kind == "input":
            if (room.sim and not room.sim.result and room.connected
                    and message["match"] == room.match and message["seq"] > seat.seq):
                state = unpack_input(message)
                seat.input = state.with_pending(seat.input)
                seat.seq, seat.last_input = message["seq"], now
            return
        if kind == "leave":
            self.remove(room, seat)
            return
        if kind == "kick":
            if seat is not room.seats[0] or room.sim is not None:
                raise ValueError("Only the host can kick players, and only in the lobby.")
            target = next((guest for guest in room.humans if guest.seat_id == message["seat_id"]), None)
            if target is None or target is seat:
                raise ValueError("Select a guest in this lobby.")
            if target.peer:
                # Older v3 clients also clear the room on session expiration.
                target.peer.send(encode("error", text="Room session expired", reason="kicked"))
            self.remove(room, target)
            return
        if kind == "back_lobby" and room.sim and room.sim.result and seat is room.seats[0]:
            room.sim = None
            room.cpus.clear()
            for player in room.humans:
                player.ready = player.rematch = False
            room.announce()
            return
        if kind == "rematch" and room.sim and room.sim.result:
            seat.rematch = not seat.rematch
            if all(s.peer and s.rematch for s in room.humans):
                room.launch()
            else:
                room.announce()
        elif not room.sim:
            if kind == "choose":
                seat.character, seat.ready = message["character"], False
            elif kind == "ready":
                seat.ready = message["ready"]
            elif kind == "rules" and seat is room.seats[0]:
                room.set_mode(message.get("mode", room.rules.mode))
                stage = message.get("stage", room.rules.stage_id)
                room.rules = replace(room.rules, stocks=message["stocks"], duration_seconds=message["seconds"],
                                      stage_id=stage, hazards=message.get("hazards", room.rules.hazards) and stage == "volcanic",
                                      item_frequency=message.get("item_frequency", room.rules.item_frequency),
                                      item_weights=tuple(message.get("item_weights", room.rules.item_weights)),
                                      item_set=message.get("item_set", room.rules.item_set))
                for player in room.humans:
                    player.ready = False
            elif kind in ("cpu_add", "cpu_remove", "cpu_config"):
                if seat is not room.seats[0]:
                    raise ValueError("Only the host can manage CPUs")
                self.edit_cpu(room, kind, message)
            elif kind == "start" and seat is room.seats[0]:
                if len(room.seats) < 2 or not all(s.peer and s.ready for s in room.humans):
                    raise ValueError("Add at least two fighters and have all human players ready")
                room.launch()
                return
            else:
                return
            room.announce()

    def edit_cpu(self, room: Room, kind: str, message: dict) -> None:
        if room.rules.mode == "boss":
            raise ValueError("Boss Bout uses Volcanic Earth as the only opponent")
        if kind == "cpu_add":
            if len(room.seats) >= 4:
                raise ValueError("The room is full")
            taken = {seat.character for seat in room.seats}
            character = next(key for key in ROSTER if key not in taken)
            room.seats.append(Seat("CPU", character, token="", difficulty="Standard"))
        else:
            slot = message["slot"]
            if slot >= len(room.seats) or room.seats[slot].difficulty is None:
                raise ValueError("Pick a CPU slot")
            if kind == "cpu_remove":
                self.remove(room, room.seats[slot], announce=False)
            else:
                bot = room.seats[slot]
                bot.character, bot.difficulty = message["character"], message["difficulty"]
        for player in room.humans:
            player.ready = False

    @staticmethod
    def _identity(room: Room, peer: Peer) -> None:
        peer.send(encode("identity", player=room.seats.index(peer.seat), token=peer.seat.token))

    def remove(self, room: Room, seat: Seat, *, announce=True) -> None:
        if seat.peer:
            seat.peer.seat = None
        room.seats.remove(seat)
        self.tokens.pop(seat.token, None)
        humans = room.humans
        if not humans:
            self.rooms.pop(room.code, None)
            return
        if room.seats[0].difficulty is not None:
            # A CPU cannot become host when the host leaves before an invited guest.
            room.seats.remove(humans[0])
            room.seats.insert(0, humans[0])
        # Keep connected players together when a seat is permanently lost.
        room.sim = None
        room.cpus.clear()
        for player in humans:
            player.ready = player.rematch = False
            if player.peer:
                self._identity(room, player.peer)
        if announce:
            room.announce()

    def disconnect(self, peer: Peer, now: float) -> None:
        if peer.seat and peer.seat.peer is peer:
            seat = peer.seat
            seat.peer = None
            seat.ready = seat.rematch = False
            seat.until = now + GRACE
            seat.reset_input()
            self.rooms[peer.room].announce()

    def tick(self, now: float) -> None:
        for room in tuple(self.rooms.values()):
            for seat in room.humans:
                if not seat.peer and seat.until <= now:
                    self.remove(room, seat)
            if not room.sim or room.sim.result or not room.connected:
                continue
            inputs = []
            for i, seat in enumerate(room.seats):
                if i in room.cpus:
                    inputs.append(room.cpus[i].controls(room.sim))
                    continue
                state = seat.input if now - seat.last_input <= INPUT_TIMEOUT else IDLE
                inputs.append(state)
                seat.input = InputState(held=state.held)
                seat.ack = seat.seq
            round_number = room.sim.round_number
            room.sim.step(tuple(inputs))
            if room.sim.round_number != round_number:
                for i, cpu in room.cpus.items():
                    room.cpus[i] = CPU(i, cpu.difficulty, seed=room.match * 17 + i + room.sim.round_number * 37)
            room.effects.extend(asdict(effect) for effect in room.sim.combat.effects)
            if room.sim.result or room.sim.tick % SNAPSHOT_INTERVAL == 0:
                room.status()
                if room.sim.result:
                    room.announce()

    async def clock(self) -> None:
        loop = asyncio.get_running_loop()
        interval = 1.0 / SIMULATION_HZ
        deadline = loop.time()
        while True:
            now = loop.time()
            self.tick(now)
            deadline = max(deadline + interval, now - interval * 3)
            await asyncio.sleep(max(0, deadline - loop.time()))

    async def connection(self, socket) -> None:
        if self.connections >= MAX_ROOMS * 4:
            await socket.close(1013, "Server full")
            return
        self.connections += 1
        peer = Peer()
        loop = asyncio.get_running_loop()

        async def writer():
            try:
                while not peer.overloaded:
                    await asyncio.wait_for(socket.send(await peer.queue.get()), 4)
                await socket.close(1013, "Client too slow")
            except asyncio.TimeoutError:
                await socket.close(1013, "Client too slow")

        task = asyncio.create_task(writer())
        allowance, last = 90.0, loop.time()
        try:
            while not task.done():
                raw = await asyncio.wait_for(socket.recv(), IDLE_TIMEOUT)
                now = loop.time()
                allowance = min(90, allowance + (now - last) * 100) - 1
                last = now
                if allowance < 0:
                    await socket.close(1008, "Too many messages")
                    break
                try:
                    self.handle(peer, client_message(raw), now)
                except ValueError as error:
                    peer.send(encode("error", text=str(error)))
        except (ConnectionClosed, asyncio.TimeoutError, asyncio.QueueFull):
            pass
        finally:
            self.connections -= 1
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
            self.disconnect(peer, loop.time())


async def main() -> None:
    server = MatchServer()
    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "8765"))
    origins = [origin.strip() for origin in os.getenv("ALLOWED_ORIGINS", "").split(",") if origin.strip()]

    def health(connection, request):
        if request.path == "/healthz":
            return connection.respond(HTTPStatus.OK, "StickShift online\n")

    async with serve(server.connection, host, port, origins=[None, *origins] if origins else None,
                     process_request=health, max_size=CLIENT_LIMIT, max_queue=16, compression=None,
                     ping_interval=15, ping_timeout=10, close_timeout=2):
        print(f"StickShift WebSocket server listening on {host}:{port}", flush=True)
        await server.clock()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
