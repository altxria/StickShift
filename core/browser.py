"""Small boundary around Pygbag's browser window API."""

import sys

IS_BROWSER = sys.platform == "emscripten"


def bridge():
    import platform

    return platform.window.StickShift


def stored(key: str, *, session: bool = False) -> str:
    return str(bridge().read(key, session)) if IS_BROWSER else ""


def store(key: str, value: str, *, session: bool = False) -> None:
    if IS_BROWSER:
        bridge().write(key, value, session)
