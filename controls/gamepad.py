"""SDL and browser-standard gamepads, with per-slot tick edges."""

import json

import pygame

from controls.state import Button, InputState
from core.browser import IS_BROWSER, bridge
from core.config import DATA_DIR
from core.settings import read_json_object

MAPPING = {Button.JUMP: "a", Button.ATTACK: "x", Button.SPECIAL: "b", Button.SHIELD: "lb",
           Button.GRAB: "y", Button.AWAKEN: "rb", Button.FIGHTER_GRAB: "lt"}
KEYS = {"a": pygame.K_RETURN, "b": pygame.K_ESCAPE, "start": pygame.K_ESCAPE,
        "left": pygame.K_LEFT, "right": pygame.K_RIGHT, "up": pygame.K_UP, "down": pygame.K_DOWN}
WEB = dict(a=0, b=1, x=2, y=3, lb=4, rb=5, lt=6, rt=7, back=8, start=9,
           ls=10, rs=11, up=12, down=13, left=14, right=15)
SDL = dict(a="A", b="B", x="X", y="Y", lb="LEFTSHOULDER", rb="RIGHTSHOULDER",
           back="BACK", start="START", ls="LEFTSTICK", rs="RIGHTSTICK",
           up="DPAD_UP", down="DPAD_DOWN", left="DPAD_LEFT", right="DPAD_RIGHT")


class Gamepads:
    def __init__(self, path=DATA_DIR / "gamepad.json"):
        values = read_json_object(path)
        deadzone = values.get("deadzone")
        self.deadzone = deadzone if type(deadzone) in (int, float) and 0.1 <= deadzone <= 0.9 else 0.32
        overrides = values.get("buttons", {})
        self.bindings = dict(MAPPING)
        if isinstance(overrides, dict):
            for action in self.bindings:
                name = "item" if action == Button.GRAB else action.name.lower()
                value = overrides.get(name)
                if isinstance(value, str) and value in WEB:
                    self.bindings[action] = value
        self.api = None
        self.devices = {}
        self.slots = [None] * 4
        self.held = [Button.NONE] * 4
        self.pressed = [Button.NONE] * 4
        self.released = [Button.NONE] * 4
        self.ui = {}
        if not IS_BROWSER:
            try:
                from pygame._sdl2 import controller
                controller.init()
                self.api = controller
                self.refresh()
            except (ImportError, pygame.error):
                pass

    def refresh(self):
        if self.api:
            for index in range(self.api.get_count()):
                if self.api.is_controller(index):
                    try:
                        device = self.api.Controller(index)
                        self.devices.setdefault(device.id, device)
                    except pygame.error:
                        continue

    def handle(self, event):
        if event.type == pygame.CONTROLLERDEVICEADDED:
            self.refresh()
        elif event.type == pygame.CONTROLLERDEVICEREMOVED:
            self.devices.pop(getattr(event, "instance_id", None), None)

    def read(self):
        if IS_BROWSER:
            try:
                return {index: ({name for name, key in WEB.items() if key in pressed}, x, y)
                        for index, pressed, x, y in json.loads(str(bridge().gamepads()))}
            except (AttributeError, TypeError, ValueError):
                return {}
        pads = {}
        for index, device in self.devices.items():
            try:
                if not device.attached():
                    continue
                names = {name for name, label in SDL.items() if device.get_button(getattr(pygame, f"CONTROLLER_BUTTON_{label}"))}
                for name, label in (("lt", "TRIGGERLEFT"), ("rt", "TRIGGERRIGHT")):
                    if device.get_axis(getattr(pygame, f"CONTROLLER_AXIS_{label}")) > 12000:
                        names.add(name)
                x = device.get_axis(pygame.CONTROLLER_AXIS_LEFTX) / 32768
                y = device.get_axis(pygame.CONTROLLER_AXIS_LEFTY) / 32768
                pads[index] = names, x, y
            except pygame.error:
                continue
        return pads

    def sample(self, *, menus, local_setup=False, local_match=False):
        pads = self.read()
        events = []
        for slot, index in enumerate(self.slots):
            if index not in pads:
                self.slots[slot] = None
        current_ui = {}
        for index, (names, x, y) in pads.items():
            names |= {name for name, amount in (("left", -x), ("right", x), ("up", -y), ("down", y)) if amount >= self.deadzone}
            edges = names - self.ui.get(index, set())
            if local_setup and "back" in edges and index in self.slots:
                self.slots[self.slots.index(index)] = None
            elif self.slots[0] is None and index not in self.slots and names and not self.ui.get(index):
                self.slots[0] = index
            elif local_setup and index not in self.slots and "start" in edges and None in self.slots:
                self.slots[self.slots.index(None)] = index
            else:
                for name, key in KEYS.items():
                    if name in edges and (menus and name != "start" or local_match and name == "start"):
                        events.append(pygame.event.Event(pygame.KEYDOWN, key=key, controller=True))
            current_ui[index] = names
        self.ui = current_ui
        for slot, index in enumerate(self.slots):
            names = self.ui.get(index, set())
            held = Button.NONE
            for button, name in (*self.bindings.items(), (Button.LEFT, "left"), (Button.RIGHT, "right"),
                                 (Button.UP, "up"), (Button.DOWN, "down")):
                if name in names and not menus:
                    held |= button
            self.pressed[slot] |= held & ~self.held[slot]
            self.released[slot] |= self.held[slot] & ~held
            self.held[slot] = held
        return events

    def take_inputs(self, keys):
        states = []
        for i, keyboard in enumerate(keys):
            states.append(InputState(keyboard.held | self.held[i],
                                     keyboard.pressed | self.pressed[i],
                                     (keyboard.released & ~self.held[i]) | (self.released[i] & ~keyboard.held)))
            self.pressed[i] = self.released[i] = Button.NONE
        return tuple(states)
