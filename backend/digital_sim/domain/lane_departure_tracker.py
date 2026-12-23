"""Count distinct observed lane departures independently of steering."""

from dataclasses import dataclass


@dataclass(frozen=True)
class LaneDepartureEvent:
    """The first observed off-lane position of a new departure."""

    sequence: int
    x: float
    y: float


class LaneDepartureTracker:
    """A cumulative event counter for one vehicle during one simulation run."""

    def __init__(self):
        self._active = False
        self._count = 0
        self._last_event: LaneDepartureEvent | None = None

    @property
    def count(self) -> int:
        return self._count

    @property
    def last_event(self) -> LaneDepartureEvent | None:
        return self._last_event

    def observe(self, outside: bool, *, x: float, y: float) -> None:
        """Observe the measured lane state at a movement step, before moving."""
        if outside and not self._active:
            self._count += 1
            self._last_event = LaneDepartureEvent(self._count, x, y)
        self._active = outside

    def end_episode(self) -> None:
        """Close the current episode without clearing run-level measurements."""
        self._active = False
