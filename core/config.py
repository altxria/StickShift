"""Defaults shared by the game and its tools."""

from pathlib import Path

from core.browser import IS_BROWSER
TITLE = "StickShift"
SIMULATION_HZ = 60
VIEW_SIZE = (1280, 720)
ROOT_DIR = Path(".") if IS_BROWSER else Path(__file__).resolve().parents[1]
DATA_DIR = ROOT_DIR / "data"
ASSET_DIR = ROOT_DIR / "assets"
