import asyncio
from contextlib import AsyncExitStack
import unittest
from unittest.mock import patch

from websockets.asyncio.client import connect
from websockets.asyncio.server import serve
from websockets.exceptions import ConnectionClosed

from controls.state import Button, InputState
from core.simulation import Simulation
from multiplayer.client import ONLINE_UNAVAILABLE, OnlineSession
from multiplayer.protocol import SERVER_LIMIT, client_message, decode, encode, input_fields, pack_snapshot, unpack_snapshot
from multiplayer.server import MatchServer


class ProtocolTests(unittest.TestCase):
    def test_queued_special_keeps_its_aim_until_consumed(self):
        tap = InputState(held=Button.UP | Button.SPECIAL | Button.LEFT, pressed=Button.SPECIAL)
        move = InputState(held=Button.RIGHT)
        queued = move.with_pending(tap)
        self.assertTrue(queued.is_held(Button.UP))
        self.assertTrue(queued.just_pressed(Button.SPECIAL))
        self.assertEqual(queued.horizontal, -1)
        fresh = InputState(held=Button.DOWN, pressed=Button.SPECIAL)
        self.assertEqual(fresh.with_pending(queued), fresh)

    def test_unconfigured_browser_room_actions_report_unavailable_instead_of_requesting_an_endpoint(self):
        with patch("multiplayer.client.configured_url", return_value=""), patch("multiplayer.client.stored", return_value="old-server"):
            client = OnlineSession()
        self.assertEqual(client.url, "")
        client.request("create", name="Host")
        self.assertEqual(client.status, ONLINE_UNAVAILABLE)
        client.list_rooms()
        self.assertEqual(client.status, ONLINE_UNAVAILABLE)
        self.assertIsNone(client.transport)

    def test_snapshot_round_trip(self):
        sim = Simulation()
        sim.step((InputState(pressed=Button.ATTACK), InputState()))
        snapshot = sim.snapshot()
        message = decode(encode("state", data=pack_snapshot(snapshot)), SERVER_LIMIT)
        self.assertEqual(unpack_snapshot(message["data"]), snapshot)

    def test_rejects_invalid_payloads(self):
        bad = ("{" * 2000, b"{}", encode("join", name="Friend", code=".."), encode("choose", character=[]),
               encode("input", match=1, seq=1, held=1000000, pressed=0, released=0),
               '{"v":true,"type":"start"}', encode("rules", stocks=0, seconds=0), encode("create", name="<user>"))
        for raw in bad:
            with self.subTest(raw=str(raw)[:70]), self.assertRaises(ValueError):
                client_message(raw)

    def test_custom_room_code_is_only_valid_for_private_creation(self):
        msg = encode("create", name="Host", visibility="private", code="FRIEND")
        self.assertEqual(client_message(msg)["code"], "FRIEND")
        for visibility, code in (("public", "FRIEND"), ("private", "A12345"), ("friends", "FRIEND")):
            with self.assertRaises(ValueError):
                client_message(encode("create", name="Host", visibility=visibility, code=code))


class OnlineTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.stack = await self.enterAsyncContext(AsyncExitStack())
        self.app = MatchServer()
        self.server = await self.stack.enter_async_context(serve(self.app.connection, "127.0.0.1", 0, close_timeout=0.2))
        self.url = f"ws://127.0.0.1:{self.server.sockets[0].getsockname()[1]}"
        self.clock = asyncio.create_task(self.app.clock())
        self.addAsyncCleanup(self.stop_clock)

    async def stop_clock(self):
        self.clock.cancel()
        await asyncio.gather(self.clock, return_exceptions=True)

    async def open(self):
        return await self.stack.enter_async_context(connect(self.url, close_timeout=0.2))

    async def next(self, socket, kind, condition=lambda _: True, *, timeout=5):
        async with asyncio.timeout(timeout):
            while True:
                message = decode(await socket.recv(), SERVER_LIMIT)
                if message["type"] == kind and condition(message):
                    return message

    async def room(self, count):
        host = await self.open()
        await host.send(encode("create", name="Host"))
        identity = await self.next(host, "identity")
        self.assertEqual(identity["player"], 0)
        code = (await self.next(host, "lobby"))["code"]
        clients = [host]
        tokens = [identity["token"]]
        for number in range(1, count):
            guest = await self.open()
            await guest.send(encode("join", name=f"Guest{number}", code=code))
            identity = await self.next(guest, "identity")
            self.assertEqual(identity["player"], number)
            tokens.append(identity["token"])
            clients.append(guest)
        return clients, tokens

    async def test_four_clients_get_same_state_and_host_rules(self):
        clients, _ = await self.room(4)
        host = clients[0]
        await host.send(encode("start"))
        self.assertIn("ready", (await self.next(host, "error"))["text"])
        await host.send(encode("rules", stocks=2, seconds=60))
        await clients[-1].send(encode("choose", character="fire"))
        await self.next(host, "lobby", lambda m: m["stocks"] == 2 and m["players"][3]["character"] == "fire")
        for socket in clients:
            await socket.send(encode("ready", ready=True))
        await self.next(host, "lobby", lambda m: all(p["ready"] for p in m["players"]))
        await host.send(encode("start"))
        initial = await asyncio.gather(*(self.next(socket, "state") for socket in clients))
        self.assertTrue(all(message == initial[0] for message in initial))
        self.assertEqual([p["stocks"] for p in initial[0]["state"]["fighters"]], [2] * 4)
        self.assertEqual(initial[0]["state"]["countdown_ticks"], 180)
        countdown_end = await self.next(host, "state", lambda m: m["state"]["countdown_ticks"] == 0)
        self.assertEqual(countdown_end["state"]["remaining_ticks"], 3600)
        await clients[2].send(encode("input", match=1, seq=2, **input_fields(InputState(held=Button.LEFT))))
        await clients[2].send(encode("input", match=1, seq=1, **input_fields(InputState(held=Button.RIGHT))))
        moved = await self.next(host, "state", lambda m: m["ack"][2] == 2)
        self.assertLess(moved["state"]["fighters"][2]["x"], initial[0]["state"]["fighters"][2]["x"])

    async def test_host_item_rules_and_spawn_are_shared_by_both_clients(self):
        (host, guest), _ = await self.room(2)
        await host.send(encode("rules", stocks=3, seconds=0, item_frequency="chaos", item_set="shift"))
        lobby = await self.next(guest, "lobby", lambda m: m.get("item_frequency") == "chaos")
        self.assertEqual(lobby["item_set"], "shift")
        await guest.send(encode("choose", character="shadow"))
        await self.next(host, "lobby", lambda m: m["players"][1]["character"] == "shadow")
        for socket in (host, guest):
            await socket.send(encode("ready", ready=True))
        await self.next(host, "lobby", lambda m: all(p["ready"] for p in m["players"]))
        await host.send(encode("start"))

        def spawned(message):
            return bool(message["state"]["items"])

        first, second = await asyncio.gather(*(self.next(socket, "state", spawned, timeout=9) for socket in (host, guest)))
        self.assertEqual(first["state"]["items"], second["state"]["items"])
        self.assertEqual(first["state"]["items"][0]["kind"], "shift")

    async def test_public_directory_omits_private_and_started_rooms(self):
        private, host, guest = await self.open(), await self.open(), await self.open()
        await private.send(encode("create", name="PrivateHost", visibility="private", code="FRIEND"))
        self.assertEqual((await self.next(private, "lobby"))["code"], "FRIEND")
        await host.send(encode("create", name="PublicHost", visibility="public"))
        lobby = await self.next(host, "lobby")
        code = lobby["code"]
        await guest.send(encode("list_rooms"))
        listed = (await self.next(guest, "room_list"))["rooms"]
        self.assertEqual([(r["code"], r["host"], r["count"]) for r in listed], [(code, "PublicHost", 1)])
        await guest.send(encode("join", name="Guest", visibility="public", code="FRIEND"))
        self.assertIn("not found", (await self.next(guest, "error"))["text"])
        await guest.send(encode("join", name="Guest", visibility="public", code=code))
        await self.next(guest, "lobby", lambda msg: len(msg["players"]) == 2)
        await host.send(encode("ready", ready=True))
        await guest.send(encode("ready", ready=True))
        await self.next(host, "lobby", lambda msg: all(p["ready"] for p in msg["players"]))
        await host.send(encode("start"))
        await self.next(guest, "state")
        await guest.send(encode("list_rooms"))
        self.assertEqual((await self.next(guest, "room_list"))["rooms"], [])

    async def test_online_cpu_can_play_with_one_human_and_does_not_need_a_rematch_vote(self):
        from dataclasses import replace

        (host,), _ = await self.room(1)
        await host.send(encode("cpu_add"))
        await self.next(host, "lobby", lambda m: len(m["players"]) == 2)
        await host.send(encode("cpu_config", slot=1, character="shadow", difficulty="Expert"))
        lobby = await self.next(host, "lobby", lambda m: m["players"][1].get("cpu") == "Expert")
        self.assertEqual(lobby["players"][1]["character"], "shadow")
        self.assertTrue(lobby["players"][1]["connected"] and lobby["players"][1]["ready"])
        room = next(iter(self.app.rooms.values()))
        room.rules = replace(room.rules, countdown_ticks=0, duration_seconds=1)
        await host.send(encode("ready", ready=True))
        await host.send(encode("start"))
        initial = await self.next(host, "state")
        x = initial["state"]["fighters"][1]["x"]
        moved = await self.next(host, "state", lambda m: m["state"]["fighters"][1]["x"] < x - 15)
        self.assertEqual(moved["ack"][1], 0)
        await self.next(host, "state", lambda m: m["state"]["result"] is not None)
        await host.send(encode("rematch"))
        restart = await self.next(host, "state", lambda m: m["match"] == 2)
        self.assertEqual(restart["state"]["fighters"][1]["character_id"], "shadow")

    async def test_guest_cannot_manage_cpu_and_becomes_host_when_original_host_leaves(self):
        host, guest = await self.open(), await self.open()
        await host.send(encode("create", name="Host"))
        lobby = await self.next(host, "lobby")
        await host.send(encode("cpu_add"))
        await self.next(host, "lobby", lambda m: len(m["players"]) == 2)
        await guest.send(encode("join", name="Guest", code=lobby["code"]))
        self.assertEqual((await self.next(guest, "identity"))["player"], 2)
        await guest.send(encode("cpu_remove", slot=1))
        self.assertIn("host", (await self.next(guest, "error"))["text"])
        await host.send(encode("leave"))
        self.assertEqual((await self.next(guest, "identity"))["player"], 0)
        lobby = await self.next(guest, "lobby", lambda m: m["players"][0]["name"] == "Guest")
        self.assertTrue(lobby["players"][1].get("cpu"))
        await guest.send(encode("cpu_remove", slot=1))
        await self.next(guest, "lobby", lambda m: len(m["players"]) == 1)

    async def test_private_host_can_choose_code_but_cannot_take_an_existing_room(self):
        host, guest = await self.open(), await self.open()
        await host.send(encode("create", name="Host", visibility="private", code="SECRET"))
        await self.next(host, "lobby")
        await guest.send(encode("create", name="Other", visibility="private", code="SECRET"))
        self.assertIn("already in use", (await self.next(guest, "error"))["text"])
        await guest.send(encode("join", name="Guest", visibility="private", code="SECRET"))
        lobby = await self.next(guest, "lobby")
        self.assertEqual([p["name"] for p in lobby["players"]], ["Host", "Guest"])

    async def test_disconnect_pauses_and_resume_then_rematch(self):
        clients, tokens = await self.room(2)
        host, guest = clients
        await host.send(encode("rules", stocks=1, seconds=1))
        await self.next(host, "lobby", lambda m: m["seconds"] == 1)
        await host.send(encode("ready", ready=True))
        await guest.send(encode("ready", ready=True))
        await self.next(host, "lobby", lambda m: all(p["ready"] for p in m["players"]))
        await host.send(encode("start"))
        await self.next(host, "state")
        await guest.close()
        await self.next(host, "lobby", lambda m: not m["players"][1]["connected"])
        fresh = await self.open()
        await fresh.send(encode("resume", token=tokens[1]))
        self.assertEqual((await self.next(fresh, "identity"))["player"], 1)
        ended = await self.next(fresh, "state", lambda m: m["state"]["result"] is not None)
        self.assertEqual(ended["state"]["result"]["reason"], "time")
        await host.send(encode("rematch"))
        await fresh.send(encode("rematch"))
        start = await self.next(fresh, "state", lambda m: m["match"] == 2)
        self.assertIsNone(start["state"]["result"])

    async def test_host_can_return_everyone_to_lobby_after_results(self):
        clients, _ = await self.room(2)
        host, guest = clients
        # A short countdown and timer keep the test focused on the result transition.
        from dataclasses import replace

        room = next(iter(self.app.rooms.values()))
        room.rules = replace(room.rules, countdown_ticks=0, duration_seconds=1)
        for socket in clients:
            await socket.send(encode("ready", ready=True))
        await self.next(host, "lobby", lambda m: all(p["ready"] for p in m["players"]))
        await host.send(encode("start"))
        await self.next(host, "state", lambda m: m["state"]["result"] is not None)
        await host.send(encode("back_lobby"))
        lobby = await self.next(guest, "lobby", lambda m: m["match"] == 1 and not m["running"])
        self.assertEqual(len(lobby["players"]), 2)
        self.assertFalse(any(p["ready"] for p in lobby["players"]))

    async def test_expanded_roster_and_arena_are_authoritative(self):
        (host, guest), _ = await self.room(2)
        await guest.send(encode("rules", stocks=1, seconds=0, stage="sky"))
        await host.send(encode("rules", stocks=3, seconds=0, stage="volcanic", hazards=True))
        configured = await self.next(guest, "lobby", lambda m: m.get("stage") == "volcanic")
        self.assertIs(configured["hazards"], True)
        await host.send(encode("choose", character="earth"))
        await guest.send(encode("choose", character="lightning"))
        await self.next(host, "lobby", lambda m: [p["character"] for p in m["players"]] == ["earth", "lightning"])
        for socket in (host, guest):
            await socket.send(encode("ready", ready=True))
        await self.next(host, "lobby", lambda m: all(p["ready"] for p in m["players"]))
        await host.send(encode("start"))
        initial = (await self.next(guest, "state"))["state"]
        self.assertEqual([pose["character_id"] for pose in initial["fighters"]], ["earth", "lightning"])
        self.assertEqual([pose["y"] for pose in initial["fighters"]], [524.0, 524.0])

    async def test_desktop_transport_can_create_and_ping_the_server(self):
        from time import monotonic

        client = OnlineSession()
        self.addCleanup(client.close)
        client.connect(self.url, "create", name="Desktop")
        async with asyncio.timeout(3):
            while not (client.lobby and client.rtt is not None):
                client.poll(monotonic())
                await asyncio.sleep(0.01)
        self.assertEqual(client.lobby["players"][0]["name"], "Desktop")

    async def test_rate_limit_disconnects_excess_messages(self):
        socket = await self.open()
        with self.assertRaises(ConnectionClosed):
            for i in range(250):
                await socket.send(encode("ping", id=i))
            while True:
                await asyncio.wait_for(socket.recv(), 2)
