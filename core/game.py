"""Pygame session loop: sample devices, tick the simulation, present its state."""

import asyncio
import logging
from dataclasses import replace
from pathlib import Path
from time import monotonic, perf_counter_ns

import pygame

from controls.cpu import CPU
from controls.keyboard import CONTROLS_PATH, FRAME_STEP_KEY, Keyboard, load_bindings, load_solo_binding
from controls.gamepad import Gamepads
from core.browser import IS_BROWSER, bridge
from characters import ROSTER
from core.clock import BrowserFrameCap, FixedStepClock, FramePacer
from core.config import TITLE, VIEW_SIZE
from core.game_modes import BOSS_NAME
from controls.state import InputState
from core.match import MATCH_COUNTDOWN, MATCH_PATH, MatchRules
from core.settings import DEFAULT_SOLO_KEYBOARD, SETTINGS_PATH, Settings
from core.simulation import Simulation
from multiplayer.client import OnlineSession
from rendering import ui
from rendering.audio import Audio
from rendering.lobby import LobbyPanel
from rendering.match_ui import PAUSE_BUTTON, RESULT_MENU, RESULT_REMATCH
from rendering.renderer import FighterArt, Renderer, fit_view, view_point
from stages.catalog import STAGES, stage_for

logger = logging.getLogger(__name__)


class Game:
    def __init__(self, settings_path: Path = SETTINGS_PATH, controls_path: Path = CONTROLS_PATH,
                 match_path: Path = MATCH_PATH, *, start_in_menu: bool = False) -> None:
        self.settings_path = settings_path
        self.controls_path = controls_path
        self.settings = Settings.load(settings_path)
        self.audio = None
        self.start_in_menu = start_in_menu or IS_BROWSER
        self.setup_rules = MatchRules.load(match_path)
        rules = self.setup_rules.for_mode()
        self.simulation = Simulation(stage_for(rules.stage_id, 2), rules=rules)

    def _open_display(self) -> None:
        if IS_BROWSER:
            pygame.display.set_mode(VIEW_SIZE)
            return
        if self.settings.fullscreen:
            try:
                pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
                return
            except pygame.error as error:
                logger.warning("Fullscreen unavailable; using a window: %s", error)
                self.settings = replace(self.settings, fullscreen=False)
        pygame.display.set_mode(self.settings.resolution, pygame.RESIZABLE)

    def apply_settings(self, settings: Settings) -> Settings:
        display_changed = (self.settings.resolution, self.settings.fullscreen) != (settings.resolution, settings.fullscreen)
        self.settings = settings
        if display_changed and not IS_BROWSER:
            self._open_display()
        self.settings.save(self.settings_path)
        if self.audio:
            self.audio.apply_volume(self.settings)
        return self.settings

    def run(self, frame_limit: int | None = None) -> None:
        asyncio.run(self.run_async(frame_limit))

    async def run_async(self, frame_limit: int | None = None) -> None:
        try:
            pygame.display.init()
            pygame.font.init()
            self.audio = Audio()
            if not IS_BROWSER:
                self.audio.start(self.settings)
            self._open_display()
            pygame.display.set_caption(TITLE)
            bindings = load_bindings(self.controls_path, count=4)
            solo_binding = load_solo_binding(self.controls_path)
            self.online = OnlineSession()
            try:
                await self._loop(bindings, solo_binding, frame_limit)
            finally:
                self.online.close()
        finally:
            ui.clear_text_cache()
            pygame.quit()

    async def _loop(self, bindings, solo_binding, frame_limit: int | None) -> None:
        render_clock = pygame.time.Clock()
        step_clock = FixedStepClock()
        pacer = FramePacer()
        browser_cap = BrowserFrameCap() if IS_BROWSER else None
        assets = FighterArt()
        pads = Gamepads()
        keyboard = Keyboard(bindings)
        initial_mode = self.simulation.mode
        renderer = Renderer(self.simulation.stage, self.simulation.rules.stocks, self.simulation.lineup,
                            ("P1", BOSS_NAME) if initial_mode == "boss" else (), mode=initial_mode, assets=assets)
        previous = current = self.simulation.snapshot()
        renderer.advance_animations(current)
        last_frame = perf_counter_ns()
        frames = 0
        running = True

        def quit_game():
            nonlocal running
            running = False

        panel = LobbyPanel(self.online, self.setup_rules, self.simulation.original_lineup,
                           settings=self.settings, save_settings=self.apply_settings, quit_game=quit_game,
                           bindings=bindings, solo_binding=solo_binding, assets=assets)
        panel.open("home")
        local_running = not self.start_in_menu
        mode = "local" if local_running else "lobby"
        online_renderer = None
        online_match = 0
        online_draw_tick = -1
        dummy_damage = 0
        cpus = {1: CPU(1, "Expert", seed=18)} if initial_mode == "boss" else {}
        training_cpu = None
        arcade = None
        using_solo = False

        def select_keyboard(solo, *, reset=False):
            nonlocal keyboard, using_solo
            use_solo = solo and self.settings.solo_keyboard == DEFAULT_SOLO_KEYBOARD
            if reset or use_solo != using_solo:
                # Keep all four slots for gamepads, but don't send solo keys to P2–P4.
                keyboard = Keyboard((solo_binding, {}, {}, {}) if use_solo else bindings)
                using_solo = use_solo

        def only_player_one_on_keyboard():
            return self.simulation.rules.training or all(
                i in cpus or pads.slots[i] is not None for i in range(1, len(self.simulation.fighters)))

        def resume_local():
            nonlocal mode
            self.online.leave()
            mode = "local"
            panel.blur()
            select_keyboard(only_player_one_on_keyboard(), reset=True)

        def restart_local(*, fresh=False):
            nonlocal previous, current, training_cpu
            if not fresh:
                self.simulation.restart()
            if self.simulation.rules.training:
                self.simulation.fighters[1].damage = dummy_damage
                training_cpu = None
                panel.training.drill_active = panel.training.drill_feedback = ""
                if panel.training.start_charged:
                    panel.training.charge(self.simulation)
            for index, cpu in cpus.items():
                cpus[index] = CPU(index, cpu.difficulty, seed=17 + index)
            previous = current = self.simulation.snapshot()
            if not renderer.set_lineup(self.simulation.lineup):
                renderer.reset_animations()
            renderer.advance_animations(current)
            resume_local()

        def start_local(rules, lineup, cpu_slots=(), difficulty="Standard"):
            nonlocal local_running, renderer, cpus
            rules = rules.for_mode()
            stage = stage_for(rules.stage_id, len(lineup))
            if rules.training:
                stage = replace(stage, spawns=((546.0, float(stage.main.y)), (686.0, float(stage.main.y))))
            self.simulation = Simulation(stage, rules, lineup)
            if rules.mode == "boss":
                cpus, names = {1: CPU(1, "Expert", seed=18)}, ("P1", BOSS_NAME)
            else:
                cpus = {i: CPU(i, difficulty, seed=17 + i) for i, enabled in enumerate(cpu_slots) if enabled}
                names = tuple(f"CPU {i + 1}" if i in cpus else f"P{i + 1}" for i in range(len(lineup)))
            renderer = Renderer(self.simulation.stage, rules.stocks, self.simulation.lineup, names, training=rules.training,
                                mode=self.simulation.mode, assets=assets)
            local_running = True
            restart_local(fresh=True)

        def start_match(rules, lineup, cpu_slots, difficulty):
            nonlocal arcade
            arcade = None
            start_local(replace(rules, countdown_ticks=MATCH_COUNTDOWN), lineup, cpu_slots, difficulty)

        def start_training(lineup, damage):
            nonlocal dummy_damage, arcade
            arcade = None
            dummy_damage = damage
            start_local(MatchRules(stocks=1, training=True, invincibility_ticks=0), lineup)

        def start_arcade(run):
            nonlocal arcade
            arcade = run
            start_local(run.rules, run.lineup, (False, True), run.difficulty)

        def proceed_local():
            if arcade and current.result:
                arcade.proceed(current.result)
                start_arcade(arcade)
            else:
                restart_local()

        def open_menu():
            nonlocal mode
            mode = "lobby"
            keyboard.clear()
            panel.open("home")

        def quit_room():
            self.online.leave()
            open_menu()

        def pause():
            nonlocal mode, previous
            mode = "pause"
            previous = current
            panel.selected = None
            panel.buttons.clear()
            panel.lab_picker = False
            panel.lab_status = ""
            keyboard.clear()

        def step_local(inputs):
            nonlocal previous, current, training_cpu
            previous = current
            if self.simulation.rules.training:
                dummy_mode = "Recover" if panel.training.drill_active == "Edgeguard" else panel.training.dummy
                if training_cpu is None or training_cpu.dummy != dummy_mode:
                    training_cpu = CPU(1, dummy=dummy_mode)
                commands = (inputs[0], training_cpu.controls(self.simulation))
            else:
                commands = tuple(cpus[i].controls(self.simulation) if i in cpus else inputs[i]
                                 for i in range(len(self.simulation.fighters)))
            self.simulation.step(commands)
            if self.simulation.rules.training:
                panel.training.update_drill(self.simulation)
            current = self.simulation.snapshot()
            if current.round_number != previous.round_number:
                renderer.set_lineup(self.simulation.lineup)
                for i, cpu in cpus.items():
                    cpus[i] = CPU(i, cpu.difficulty, seed=17 + i + current.round_number * 37)
            renderer.advance_animations(current)
            if current.tick != previous.tick:
                renderer.effects.record(current.tick, current.effects)
                self.audio.play(current.effects)

        def step_training():
            nonlocal previous
            step_local((InputState(), InputState()))
            previous = current

        def refresh_training():
            nonlocal previous, current
            previous = current = self.simulation.snapshot()

        def spawn_training(kind):
            spawned = panel.training.spawn(self.simulation, kind)
            refresh_training()
            return spawned

        def charge_training():
            panel.training.charge(self.simulation)
            refresh_training()
            panel.lab_status = "Awakening charged."

        def start_recovery_drill():
            nonlocal training_cpu
            panel.training.start_drill(self.simulation, dummy_damage)
            renderer.reset_animations()
            refresh_training()
            renderer.advance_animations(current)
            training_cpu = None
            panel.lab_status = "Drill set. Resume to try it."

        def return_from_results():
            if mode == "online" and self.online.player == 0:
                self.online.send("back_lobby")
            elif mode == "online":
                quit_room()
            else:
                open_menu()

        if self.online.token:
            mode = "lobby"
            self.online.request("resume", token=self.online.token)
        while running and (frame_limit is None or frames < frame_limit):
            frame_started = monotonic()
            if browser_cap and not browser_cap.ready(frame_started):
                await asyncio.sleep(0)
                continue
            now = perf_counter_ns()
            elapsed = min(0.10, (now - last_frame) / 1e9)
            self.online.poll(frame_started)
            lobby = self.online.lobby
            if mode in ("lobby", "online") and lobby.get("running") and self.online.frames:
                if online_match != self.online.match or online_renderer is None:
                    lineup = tuple(ROSTER[p["character"]] for p in lobby["players"])
                    names = tuple(p["name"] for p in lobby["players"])
                    stage_id = lobby.get("stage", "battlefield")
                    if stage_id not in STAGES:
                        stage_id = "battlefield"
                    online_renderer = Renderer(stage_for(stage_id, len(lineup)), lobby["stocks"], lineup, names,
                                                online=True, online_host=self.online.player == 0, assets=assets,
                                                mode=lobby.get("mode", "stock"))
                    online_match = self.online.match
                    online_draw_tick = -1
                    panel.blur()
                    select_keyboard(solo=True, reset=True)
                mode = "online"
            elif mode == "online":
                mode, online_renderer = "lobby", None
            events = pygame.event.get()
            for event in events:
                pads.handle(event)
            ended = (mode == "local" and current.result is not None or
                     mode == "online" and self.online.frames and self.online.frames[-1].result is not None)
            menu_input = mode in ("lobby", "pause") or ended
            local_setup = mode == "lobby" and panel.page == "local" and not lobby
            events += pads.sample(menus=menu_input, local_setup=local_setup, local_match=mode in ("local", "pause"))
            if mode == "local" and not ended:
                select_keyboard(only_player_one_on_keyboard())
            if local_setup:
                panel.local_count = max(panel.local_count, max((i + 1 for i, pad in enumerate(pads.slots) if pad is not None), default=2))
            if IS_BROWSER and not self.audio.attempted and bridge().audioActivated():
                self.audio.start(self.settings)
            for event in events:
                if event.type == pygame.QUIT:
                    return
                mouse_position = (-1, -1)
                if event.type == pygame.MOUSEBUTTONDOWN:
                    viewport = fit_view(pygame.display.get_surface().get_size())
                    mouse_position = view_point(event.pos, viewport)
                    if event.button == 1:
                        result = current.result if mode == "local" else self.online.frames[-1].result if mode == "online" else None
                        if result and RESULT_REMATCH.collidepoint(mouse_position):
                            self.online.send("rematch") if mode == "online" else proceed_local()
                            continue
                        if result and RESULT_MENU.collidepoint(mouse_position):
                            return_from_results()
                            continue
                        if mode in ("local", "online") and PAUSE_BUTTON.collidepoint(mouse_position):
                            if mode == "online":
                                return_from_results() if result else quit_room()
                            else:
                                open_menu() if result else pause()
                            continue
                if event.type == pygame.KEYDOWN and not getattr(event, "repeat", False):
                    if event.key in (pygame.K_ESCAPE, pygame.K_F4):
                        if mode == "local":
                            if event.key == pygame.K_ESCAPE and not current.result:
                                pause()
                            else:
                                open_menu()
                        elif mode == "pause":
                            if panel.lab_picker:
                                panel.show_lab_picker(False)
                            else:
                                resume_local()
                        elif mode == "online":
                            if self.online.frames[-1].result:
                                return_from_results()
                            else:
                                quit_room()
                        elif mode == "lobby" and panel.focus and event.key == pygame.K_ESCAPE:
                            panel.blur()
                        elif mode == "lobby" and panel.mode_picker:
                            panel.close_mode_picker()
                        elif self.online.lobby:
                            panel.leave_room()
                        elif panel.page != "home":
                            panel.go_back()
                        elif local_running:
                            resume_local()
                        else:
                            panel.blur()
                        continue
                    if event.key == pygame.K_F11:
                        if IS_BROWSER:
                            continue  # The browser layout already uses the full viewport.
                        panel.settings = self.apply_settings(replace(self.settings, fullscreen=not self.settings.fullscreen))
                    elif event.key == pygame.K_F3:
                        panel.settings = self.apply_settings(replace(self.settings, show_fps=not self.settings.show_fps))
                    elif event.key == pygame.K_F2:
                        panel.settings = self.apply_settings(replace(self.settings, show_hitboxes=not self.settings.show_hitboxes))
                    elif (event.key == FRAME_STEP_KEY and mode == "pause" and self.simulation.rules.training
                          and not panel.lab_picker):
                        step_training()
                    elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                        if mode == "online" and self.online.frames and self.online.frames[-1].result:
                            self.online.send("rematch")
                        elif mode == "local" and current.result is not None:
                            proceed_local()
                if mode in ("lobby", "pause"):
                    panel.handle(event, mouse_position)
                else:
                    keyboard.handle_event(event)

            for _ in range(step_clock.advance(now - last_frame)):
                if mode == "local":
                    step_local(pads.take_inputs(keyboard.take_inputs()))
                elif mode == "online":
                    self.online.input(pads.take_inputs(keyboard.take_inputs())[0])
            if menu_input:
                pads.take_inputs((InputState(),) * 4)
            last_frame = now

            fps = render_clock.get_fps() if self.settings.show_fps else None
            window = pygame.display.get_surface()
            mouse = view_point(pygame.mouse.get_pos(), fit_view(window.get_size()))
            options = dict(elapsed=elapsed, dynamic_camera=self.settings.dynamic_camera, particles=self.settings.particles,
                           screen_shake=self.settings.screen_shake, mouse=mouse)
            self.audio.music("menu" if mode == "lobby" else online_renderer.stage.id if mode == "online" else renderer.stage.id)
            if mode in ("local", "pause"):
                overlay = None
                if mode == "pause":
                    overlay = lambda canvas: panel.draw_pause(canvas, resume_local, restart_local, open_menu,
                                                                training=self.simulation.rules.training, mouse=mouse,
                                                                 frame_step=step_training if self.simulation.rules.training else None,
                                                                 spawn_item=spawn_training, charge=charge_training,
                                                                 recovery=start_recovery_drill)
                    options["elapsed"] = 0
                    options["screen_shake"] = False
                arcade_status = arcade.label if arcade else ""
                if self.simulation.rules.training and panel.training.drill_active:
                    arcade_status = panel.training.drill_feedback or f"DRILL: {panel.training.drill_active}"
                if arcade and current.result and arcade.cleared(current.result):
                    arcade_status = f"Ladder cleared · {arcade.difficulty}"
                renderer.draw(window, previous, current, step_clock.alpha, fps, self.settings.show_hitboxes,
                              arcade_status, overlay=overlay,
                              result_action=arcade.result_action(current.result) if arcade and current.result else None, **options)
            elif mode == "lobby":
                panel.draw(renderer.canvas, resume_local if local_running else None, start_match, start_training,
                           start_arcade=start_arcade, mouse=mouse)
                renderer.present(window)
            else:
                old, new, alpha = self.online.sample(elapsed)
                if new.mode == "mirror":
                    online_renderer.set_lineup(tuple(ROSTER[p.character_id] for p in new.fighters))
                for tick, effects in self.online.effects:
                    online_renderer.effects.record(tick, effects)
                    self.audio.play(effects)
                self.online.effects.clear()
                if online_draw_tick != new.tick or new.result:
                    online_renderer.advance_animations(new)
                    online_draw_tick = new.tick
                humans = [p for p in lobby["players"] if not p.get("cpu")]
                disconnected = any(not p["connected"] for p in humans)
                ping = f"  ·  {self.online.rtt} ms" if self.online.rtt is not None else ""
                status = self.online.status or ("Match paused: waiting for a player to reconnect" if disconnected else
                         f"Room {lobby['code']}  ·  You are P{self.online.player + 1}{ping}")
                if new.result and not disconnected:
                    votes = sum(p["rematch"] for p in humans)
                    status += f"  ·  Rematch {votes}/{len(humans)}"
                online_renderer.draw(window, old, new, alpha, fps, self.settings.show_hitboxes, status, **options)
            pygame.display.flip()
            if IS_BROWSER and frames == 0:
                bridge().ready()
            render_clock.tick()
            frames += 1
            if IS_BROWSER or not self.settings.render_fps:
                await asyncio.sleep(0)
            else:
                await asyncio.sleep(pacer.delay(self.settings.render_fps, frame_started, monotonic()))
