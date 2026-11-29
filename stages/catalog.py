"""The playable layouts. Rendering is supplied separately."""

from dataclasses import replace

from stages.base import Platform, Stage, Vent
from stages.battlefield import BATTLEFIELD, battlefield_for


def arena(key: str, name: str, theme: str, top: tuple[int, int, int, int], ledges, vent: Vent | None = None) -> Stage:
    main = Platform(*top)
    return Stage(name, main, tuple(Platform(x, y, w, 22, one_way=True) for x, y, w in ledges),
                 ((main.x + main.width * 0.23, float(main.y)), (main.x + main.width * 0.77, float(main.y))),
                 -96, 1376, -130, 1070, key, theme, vent)


STAGES = {stage.id: stage for stage in (
    BATTLEFIELD,
    arena("volcanic", "Volcanic Ruins", "Basalt ruins above a lava lake", (194, 524, 892, 59),
          ((240, 400, 176), (847, 423, 188), (544, 307, 192)), Vent(586)),
    arena("frozen", "Frozen Summit", "Snow drifts and blue glacial cliffs", (212, 534, 856, 56),
          ((354, 416, 225), (700, 416, 226), (558, 297, 164))),
    arena("sky", "Sky Temple", "Sunlit columns above the clouds", (265, 526, 750, 58),
          ((195, 405, 220), (865, 405, 220), (500, 362, 280), (550, 248, 180))),
    arena("forest", "Ancient Forest", "Lantern fungi and floating roots", (175, 531, 930, 61),
          ((291, 424, 207), (753, 389, 241), (510, 299, 178))),
)}


def stage_for(key: str, players: int) -> Stage:
    if not 2 <= players <= 4:
        raise ValueError("Stages support two to four players")
    if key == BATTLEFIELD.id:
        return battlefield_for(players)
    stage = STAGES[key]
    if players == 2:
        return stage
    fractions = (0.23, 0.77, 0.5) if players == 3 else (0.17, 0.83, 0.39, 0.61)
    return replace(stage, spawns=tuple((stage.main.x + stage.main.width * fraction, float(stage.main.y))
                                        for fraction in fractions))
