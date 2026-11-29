"""Pygame session loop: sample devices, tick the simulation, present its state."""

import asyncio
import logging
from dataclasses import replace
from pathlib import Path
from time import monotonic, perf_counter_ns

import pygame

from controls.keyboard import CONTROLS_PATH, Keyboard, load_bindings
from core.browser import IS_BROWSER, bridge
from characters import ROSTER
from core.clock import FixedStepClock
from core.config import TITLE, VIEW_SIZE
from controls.state import InputState
from core.match import MATCH_COUNTDOWN, MATCH_PATH, MatchRules
from core.settings import SETTINGS_PATH, Settings
from core.simulation import Simulation
from multiplayer.client import OnlineSession
from rendering.audio import Audio
from rendering.lobby import LobbyPanel
from rendering.renderer import RESULT_MENU, RESULT_REMATCH, Renderer, fit_view, present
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
        rules = MatchRules.load(match_path)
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
            pygame.display.set_caption(f"{TITLE} | Elemental Battlefield")
            bindings = load_bindings(self.controls_path, count=4)
            keyboard = Keyboard(bindings)
            renderer = Renderer(self.simulation.stage, bindings, self.simulation.rules.stocks, self.simulation.lineup)
            self.online = OnlineSession()
            try:
                await self._loop(keyboard, renderer, bindings, frame_limit)
            finally:
                self.online.close()
        finally:
            pygame.quit()

    async def _loop(self, keyboard: Keyboard, renderer: Renderer, bindings, frame_limit: int | None) -> None:
        render_clock = pygame.time.Clock()
        step_clock = FixedStepClock()
        previous = current = self.simulation.snapshot()
        renderer.advance_animations(current)
        last_frame = perf_counter_ns()
        frames = 0
        running = True

        def quit_game():
            nonlocal running
            running = False

        panel = LobbyPanel(self.online, self.simulation.rules, self.simulation.lineup,
                           settings=self.settings, save_settings=self.apply_settings, quit_game=quit_game)
        local_running = not self.start_in_menu
        mode = "local" if local_running else "lobby"
        online_renderer = None
        online_match = 0
        online_draw_tick = -1
        dummy_damage = 0

        def resume_local():
            nonlocal mode
            self.online.leave()
            mode = "local"
            panel.blur()
            keyboard.clear()

        def restart_local():
            nonlocal previous, current
            self.simulation.restart()
            if self.simulation.rules.training:
                self.simulation.fighters[1].damage = dummy_damage
            previous = current = self.simulation.snapshot()
            renderer.reset_animations()
            renderer.advance_animations(current)
            renderer.effects.bursts.clear()
            resume_local()

        def start_local(rules, lineup):
            nonlocal local_running, renderer
            stage = stage_for(rules.stage_id, len(lineup))
            if rules.training:
                stage = replace(stage, spawns=((546.0, float(stage.main.y)), (686.0, float(stage.main.y))))
            self.simulation = Simulation(stage, rules, lineup)
            renderer = Renderer(stage, bindings, rules.stocks, lineup)
            local_running = True
            restart_local()

        def start_match(rules, lineup):
            start_local(replace(rules, countdown_ticks=MATCH_COUNTDOWN), lineup)

        def start_training(lineup, damage):
            nonlocal dummy_damage
            dummy_damage = damage
            start_local(MatchRules(stocks=1, training=True, invincibility_ticks=0), lineup)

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
            panel.selected = -1
            panel.buttons.clear()
            keyboard.clear()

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
                    online_renderer = Renderer(stage_for(stage_id, len(lineup)), bindings, lobby["stocks"], lineup, names, online=True)
                    online_match = self.online.match
                    online_draw_tick = -1
                    panel.blur()
                    keyboard.clear()
                mode = "online"
            elif mode == "online":
                mode, online_renderer = "lobby", None
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return
                if IS_BROWSER and event.type in (pygame.MOUSEBUTTONDOWN, pygame.KEYDOWN):
                    self.audio.start(self.settings)
                mouse_position = (0.0, 0.0)
                if event.type == pygame.MOUSEBUTTONDOWN:
                    viewport = fit_view(pygame.display.get_surface().get_size())
                    mouse_position = ((event.pos[0] - viewport.x) * VIEW_SIZE[0] / viewport.width,
                                      (event.pos[1] - viewport.y) * VIEW_SIZE[1] / viewport.height)
                    if event.button == 1:
                        result = current.result if mode == "local" else self.online.frames[-1].result if mode == "online" else None
                        if result and RESULT_REMATCH.collidepoint(mouse_position):
                            self.online.send("rematch") if mode == "online" else restart_local()
                            continue
                        if result and RESULT_MENU.collidepoint(mouse_position):
                            return_from_results()
                            continue
                        if mode == "local" and pygame.Rect(964, 27, 268, 51).collidepoint(mouse_position):
                            open_menu() if current.result else pause()
                            continue
                if event.type == pygame.KEYDOWN and not getattr(event, "repeat", False):
                    if event.key in (pygame.K_ESCAPE, pygame.K_F4):
                        if mode == "local":
                            if event.key == pygame.K_ESCAPE and not current.result:
                                pause()
                            else:
                                open_menu()
                        elif mode == "pause":
                            resume_local()
                        elif mode == "online":
                            if self.online.frames[-1].result:
                                return_from_results()
                            else:
                                quit_room()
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
                    elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                        if mode == "online" and self.online.frames and self.online.frames[-1].result:
                            self.online.send("rematch")
                        elif mode == "local" and current.result is not None:
                            restart_local()
                if mode in ("lobby", "pause"):
                    panel.handle(event, mouse_position)
                else:
                    keyboard.handle_event(event)

            for _ in range(step_clock.advance(now - last_frame)):
                if mode == "local":
                    previous = current
                    inputs = keyboard.take_inputs()
                    self.simulation.step((inputs[0], InputState()) if self.simulation.rules.training
                                         else inputs[:len(self.simulation.fighters)])
                    current = self.simulation.snapshot()
                    renderer.advance_animations(current)
                    if current.tick != previous.tick:
                        renderer.effects.record(current.tick, current.effects)
                        self.audio.play(current.effects)
                elif mode == "online":
                    self.online.input(keyboard.take_inputs()[0])
            last_frame = now

            fps = render_clock.get_fps() if self.settings.show_fps else None
            window = pygame.display.get_surface()
            options = dict(elapsed=elapsed, dynamic_camera=self.settings.dynamic_camera, particles=self.settings.particles)
            if mode in ("local", "pause"):
                overlay = None
                notice = "TRAINING  /  ESC TO RESET OR PAUSE" if self.simulation.rules.training else ""
                if mode == "pause":
                    overlay = lambda canvas: panel.draw_pause(canvas, resume_local, restart_local, open_menu,
                                                               training=self.simulation.rules.training)
                    options["elapsed"] = 0
                renderer.draw(window, previous, current, step_clock.alpha, fps, self.settings.show_hitboxes,
                              notice, overlay=overlay, **options)
            elif mode == "lobby":
                panel.draw(renderer.canvas, resume_local if local_running else None, start_match, start_training)
                present(window, renderer.canvas)
            else:
                old, new, alpha = self.online.sample(elapsed)
                for tick, effects in self.online.effects:
                    online_renderer.effects.record(tick, effects)
                    self.audio.play(effects)
                self.online.effects.clear()
                if online_draw_tick != new.tick or new.result:
                    online_renderer.advance_animations(new)
                    online_draw_tick = new.tick
                disconnected = any(not p["connected"] for p in lobby["players"])
                status = self.online.status or ("Match paused: waiting for player to reconnect" if disconnected else
                         f"ROOM {lobby['code']}  /  YOU ARE P{self.online.player + 1}  /  {self.online.rtt or 0} ms")
                if new.result and not disconnected:
                    votes = sum(p["rematch"] for p in lobby["players"])
                    status += f"  /  REMATCH {votes}/{len(lobby['players'])}"
                online_renderer.draw(window, old, new, alpha, fps, self.settings.show_hitboxes, status, **options)
            pygame.display.flip()
            if IS_BROWSER and frames == 0:
                bridge().ready()
            render_clock.tick()
            frames += 1
            if IS_BROWSER or not self.settings.render_fps:
                await asyncio.sleep(0)
            else:
                await asyncio.sleep(max(0, 1 / self.settings.render_fps - (monotonic() - frame_started)))
