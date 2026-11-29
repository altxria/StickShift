"""The playable roster; character data has no Pygame dependency."""

from characters.air import AIR
from characters.earth import EARTH
from characters.expansion import LIGHT, METAL, NATURE, SHADOW
from characters.fire import FIRE
from characters.ice import ICE
from characters.lightning import LIGHTNING
from characters.water import WATER

ROSTER = {character.id: character for character in (FIRE, WATER, EARTH, AIR, LIGHTNING, ICE, METAL, NATURE, SHADOW, LIGHT)}
DEFAULT_LINEUP = (FIRE, WATER)
