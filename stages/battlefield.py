"""The test arena: one main island and three pass-through platforms."""

from dataclasses import replace

from stages.base import Platform, Stage

MAIN = Platform(220, 518, 840, 62)
BATTLEFIELD = Stage(
    name="Elemental Battlefield",
    main=MAIN,
    floating=(Platform(294, 408, 198, 24, one_way=True), Platform(788, 408, 198, 24, one_way=True),
              Platform(535, 298, 210, 26, one_way=True)),
    spawns=((393.0, float(MAIN.y)), (887.0, float(MAIN.y))),
    blast_left=-96.0,
    blast_right=1376.0,
    blast_top=-100.0,
    blast_bottom=1060.0,
)


def battlefield_for(players: int) -> Stage:
    if not 2 <= players <= 4:
        raise ValueError("Battlefield supports two to four players")
    if players == 2:
        return BATTLEFIELD
    xs = (393.0, 887.0, 640.0) if players == 3 else (345.0, 935.0, 535.0, 745.0)
    return replace(BATTLEFIELD, spawns=tuple((x, float(MAIN.y)) for x in xs))
