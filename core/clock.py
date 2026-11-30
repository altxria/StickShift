"""Convert wall-clock time into whole simulation steps and a render fraction."""

from core.config import SIMULATION_HZ

NANOSECONDS_PER_SECOND = 1_000_000_000
# Don't try to simulate several seconds at once after a suspend or a stall.
MAX_FRAME_NS = 100_000_000
BROWSER_RENDER_FPS = 60


class FramePacer:
    """Schedule against the original cadence, rather than adding sleep overshoot to every frame."""

    def __init__(self) -> None:
        self.deadline: float | None = None
        self.rate = 0

    def delay(self, rate: int, frame_started: float, now: float) -> float:
        interval = 1 / rate
        if self.deadline is None or self.rate != rate or now - self.deadline >= interval * 3:
            self.deadline = frame_started
        self.rate = rate
        self.deadline += interval
        return max(0.0, self.deadline - now)


class BrowserFrameCap:
    """Skip browser animation frames above 60 Hz without sleeping across a paint."""

    def __init__(self) -> None:
        self.deadline: float | None = None

    def ready(self, now: float) -> bool:
        interval = 1 / BROWSER_RENDER_FPS
        if self.deadline is None or now - self.deadline >= interval:
            self.deadline = now  # Don't catch up on rendering after a suspended tab.
        if now + 1e-6 < self.deadline:
            return False
        self.deadline += interval
        return True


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
