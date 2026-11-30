"""Versioned JSON messages and the presentation snapshot wire format."""

import json
import re
from dataclasses import asdict

from characters import ROSTER
from controls.cpu import DIFFICULTIES
from controls.state import Button, InputState
from core.game_modes import MODES
from core.match import MatchResult
from core.simulation import FighterPose, Snapshot
from gameplay.attacks import Action
from gameplay.combat import Effect, ProjectilePose
from gameplay.fighter import Motion
from gameplay.hitboxes import Box
from gameplay.item_rules import ITEM_INTERVALS, ITEM_SETS, valid_weights
from gameplay.items import ItemPose
from stages.catalog import STAGES

VERSION = 3  # Game mode selection and objective/round state.
CLIENT_LIMIT = 1024
SERVER_LIMIT = 32768
BUTTON_MASK = sum(Button)
CODE = re.compile(r"[A-Z2-9]{6}")
TOKEN = re.compile(r"[a-zA-Z0-9_-]{20,64}")
SEAT_ID = re.compile(r"[a-f0-9]{16}")
ROOM_TYPES = ("public", "private")


class ProtocolVersionError(ValueError):
    def __init__(self, received: int):
        self.received = received
        super().__init__(f"Protocol mismatch (expected v{VERSION}, received v{received})")


def encode(kind: str, **fields) -> str:
    return json.dumps({"v": VERSION, "type": kind, **fields}, separators=(",", ":"), allow_nan=False)


def decode(raw, limit: int) -> dict:
    if not isinstance(raw, str) or len(raw) > limit or len(raw.encode("utf-8", errors="replace")) > limit:
        raise ValueError("Invalid message size or encoding")
    try:
        message = json.loads(raw)
    except (ValueError, RecursionError) as error:
        raise ValueError("Invalid JSON message") from error
    if (not isinstance(message, dict) or type(message.get("v")) is not int
            or not isinstance(message.get("type"), str)):
        raise ValueError("Invalid message envelope")
    if message["v"] != VERSION:
        raise ProtocolVersionError(message["v"])
    return message


def integer(value, low: int, high: int) -> bool:
    return type(value) is int and low <= value <= high


def client_message(raw) -> dict:
    message = decode(raw, CLIENT_LIMIT)
    kind = message["type"]
    fields = set(message) - {"v", "type"}
    valid = False
    if kind in {"create", "join"}:
        name = message.get("name")
        valid = (isinstance(name, str)
                 and 1 <= len(name.strip()) <= 18 and all(c.isascii() and (c.isalnum() or c in " _-.") for c in name))
        if valid and kind == "join":
            code = message.get("code")
            valid = (fields in ({"name", "code"}, {"name", "code", "visibility"}) and isinstance(code, str)
                     and CODE.fullmatch(code) is not None and ("visibility" not in fields or message["visibility"] in ROOM_TYPES))
        elif valid:
            visibility = message.get("visibility", "private")
            code = message.get("code")
            valid = (fields <= {"name", "visibility", "code", "mode"} and visibility in ROOM_TYPES
                     and valid_mode(message)
                     and ("code" not in fields or (visibility == "private" and isinstance(code, str)
                                                    and CODE.fullmatch(code) is not None)))
    elif kind == "resume":
        token = message.get("token")
        valid = fields == {"token"} and isinstance(token, str) and TOKEN.fullmatch(token) is not None
    elif kind == "choose":
        choice = message.get("character")
        valid = fields == {"character"} and isinstance(choice, str) and choice in ROSTER
    elif kind == "ready":
        valid = fields == {"ready"} and type(message["ready"]) is bool
    elif kind == "kick":
        target = message.get("seat_id")
        valid = fields == {"seat_id"} and isinstance(target, str) and SEAT_ID.fullmatch(target) is not None
    elif kind == "cpu_add":
        valid = not fields
    elif kind == "cpu_remove":
        valid = fields == {"slot"} and integer(message["slot"], 1, 3)
    elif kind == "cpu_config":
        character, difficulty = message.get("character"), message.get("difficulty")
        valid = (fields == {"slot", "character", "difficulty"} and integer(message["slot"], 1, 3)
                 and isinstance(character, str) and character in ROSTER
                 and isinstance(difficulty, str) and difficulty in DIFFICULTIES)
    elif kind == "rules":
        valid = ({"stocks", "seconds"} <= fields <= {"stocks", "seconds", "stage", "hazards", "item_frequency", "item_weights", "item_set", "mode"}
                 and integer(message["stocks"], 1, 9) and integer(message["seconds"], 0, 3600)
                 and valid_mode(message)
                 and ("stage" not in fields or isinstance(message["stage"], str) and message["stage"] in STAGES)
                 and ("hazards" not in fields or type(message["hazards"]) is bool)
                 and ("item_frequency" not in fields or isinstance(message["item_frequency"], str) and message["item_frequency"] in ITEM_INTERVALS)
                 and ("item_set" not in fields or isinstance(message["item_set"], str) and message["item_set"] in ITEM_SETS)
                 and ("item_weights" not in fields or valid_weights(message["item_weights"])))
    elif kind in {"leave", "start", "rematch", "list_rooms", "back_lobby"}:
        valid = not fields
    elif kind == "ping":
        valid = fields == {"id"} and integer(message["id"], 0, 2**31 - 1)
    elif kind == "input":
        valid = (fields == {"match", "seq", "held", "pressed", "released"}
                 and all(integer(message[k], 1, 2**31 - 1) for k in ("match", "seq"))
                 and all(integer(message[k], 0, BUTTON_MASK) for k in ("held", "pressed", "released")))
    if not valid:
        raise ValueError("Invalid fields for this message")
    return message


def valid_mode(message: dict) -> bool:
    value = message.get("mode", "stock")
    return isinstance(value, str) and value in MODES


def input_fields(state: InputState) -> dict:
    return {"held": int(state.held), "pressed": int(state.pressed), "released": int(state.released)}


def unpack_input(message: dict) -> InputState:
    return InputState(*(Button(message[key]) for key in ("held", "pressed", "released")))


def pack_snapshot(snapshot: Snapshot) -> dict:
    return asdict(snapshot)


def unpack_snapshot(payload: dict) -> Snapshot:
    data = dict(payload)
    poses = []
    for raw in data["fighters"]:
        player = dict(raw)
        for name in ("guard_box", "hurtbox"):
            player[name] = Box(**player[name]) if player[name] is not None else None
        player["motion"] = Motion(player["motion"])
        player["action"] = Action(player["action"])
        player["velocity"] = tuple(player["velocity"])
        player["item_buffs"] = tuple(player.get("item_buffs", ()))
        player["attack_timing"] = tuple(player["attack_timing"]) if player["attack_timing"] is not None else None
        poses.append(FighterPose(**player))
    data["fighters"] = tuple(poses)
    data["projectiles"] = tuple(ProjectilePose(p["owner"], Box(**p["box"]), p["facing"], p.get("kind", "")) for p in data["projectiles"])
    data["items"] = tuple(ItemPose(**entry) for entry in data.get("items", ()))
    data["hitboxes"] = tuple((i, Box(**box)) for i, box in data["hitboxes"])
    data["effects"] = tuple(Effect(**e) for e in data["effects"])
    data["result"] = MatchResult(**data["result"]) if data["result"] else None
    data["scores"] = tuple(data.get("scores", ()))
    data["zone"] = Box(**data["zone"]) if data.get("zone") else None
    return Snapshot(**data)
