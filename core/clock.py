"""Convert wall-clock time into whole simulation steps and a render fraction."""

from core.config import SIMULATION_HZ

NANOSECONDS_PER_SECOND = 1_000_000_000
# Don't try to simulate several seconds at once after a suspend or a stall.
MAX_FRAME_NS = 100_000_000


class FixedStepClock:
    def __init__(self) -> None:
        self._remainder = 0

    def advance(self, elapsed_ns: int) -> int:
        """Return the number of 60 Hz steps to run, regardless of render rate."""
        elapsed_ns = max(0, min(elapsed_ns, MAX_FRAME_NS))
        progress = self._remainder + elapsed_ns * SIMULATION_HZ
        steps, self._remainder = divmod(progress, NANOSECONDS_PER_SECOND)
        return steps

    @property
    def alpha(self) -> float:
        """Interpolation fraction between the previous and current snapshots."""
        return self._remainder / NANOSECONDS_PER_SECOND
