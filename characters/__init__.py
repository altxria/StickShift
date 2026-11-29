"""The playable roster; character data has no Pygame dependency."""

from characters.fire import FIRE
from characters.water import WATER

ROSTER = {character.id: character for character in (FIRE, WATER)}
DEFAULT_LINEUP = (FIRE, WATER)
