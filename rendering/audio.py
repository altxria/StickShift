"""Optional OGG audio. No mixer is opened if no audio assets are installed."""

import logging

import pygame

from core.config import ASSET_DIR

logger = logging.getLogger(__name__)
CUES = frozenset(("attack", "heavy", "air_attack", "special", "hit", "block", "parry", "ko", "cast",
                  "shield_break", "vent_hit", "item", "awakening"))


class Audio:
    def __init__(self, root=ASSET_DIR) -> None:
        self.files = {name: root / "sounds" / f"{name}.ogg" for name in CUES
                      if (root / "sounds" / f"{name}.ogg").is_file()}
        self.playlist = {path.stem: path for path in (root / "music").glob("*.ogg")}
        self.track = None
        self.sounds = {}
        self.started = False
        self.attempted = False

    def start(self, settings) -> None:
        if self.attempted or not (self.files or self.playlist):
            return
        self.attempted = True
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init()
        except pygame.error as error:
            logger.info("Audio unavailable: %s", error)
            return
        self.started = True
        for name, path in self.files.items():
            try:
                self.sounds[name] = pygame.mixer.Sound(str(path))
            except (OSError, pygame.error) as error:
                logger.warning("Skipping %s: %s", path.name, error)
        self.apply_volume(settings)

    def music(self, track):
        if not self.started or track == self.track:
            return
        self.track = track
        pygame.mixer.music.stop()
        path = self.playlist.get(track)
        if path:
            try:
                pygame.mixer.music.load(str(path))
                pygame.mixer.music.play(-1, fade_ms=220)
            except (OSError, pygame.error) as error:
                logger.warning("Skipping %s: %s", path.name, error)

    def apply_volume(self, settings) -> None:
        if self.started:
            pygame.mixer.music.set_volume(settings.master_volume * settings.music_volume / 10000)
            for sound in self.sounds.values():
                sound.set_volume(settings.master_volume * settings.effects_volume / 10000)

    def play(self, effects) -> None:
        kinds = {"shield_break" if effect.kind == "break" else effect.kind for effect in effects}
        for kind in kinds & self.sounds.keys():
            self.sounds[kind].play()
