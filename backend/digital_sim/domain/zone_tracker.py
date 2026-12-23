"""Run-local geometric measurements, independent of scoring and Mesa."""

from collections import Counter
from collections.abc import Iterable, Mapping
from math import fsum, hypot, isfinite
from types import MappingProxyType

from backend.digital_sim.constants import METERS_PER_TILE
from backend.digital_sim.domain.board_zones import BoardZones
from backend.digital_sim.domain.lane_departure_tracker import LaneDepartureEvent


Point = tuple[float, float]
KM_PER_TILE = METERS_PER_TILE / 1000


def _finite_point(point: Point) -> bool:
    try:
        return len(point) == 2 and all(
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and isfinite(value)
            for value in point
        )
    except (TypeError, OverflowError):
        return False


def _tile_segments(board: BoardZones, start: Point, end: Point):
    """Yield tile and distance for each positive-length piece of a straight step.

    Split at every board grid boundary; midpoint classification avoids counting
    tiles merely touched at a corner. Outside/empty pieces have no road tile.
    """
    x, y = start
    dx, dy = end[0] - x, end[1] - y
    length = hypot(dx, dy)
    if length == 0:
        return

    cuts = {0.0, 1.0}
    for axis, delta in ((x, dx), (y, dy)):
        if delta:
            for boundary in range(board.map_rows + 1):
                fraction = (boundary - axis) / delta
                if 0 < fraction < 1:
                    cuts.add(fraction)

    ordered = sorted(cuts)
    for left, right in zip(ordered, ordered[1:]):
        middle = (left + right) / 2
        tile = board.tile_at(x + dx * middle, y + dy * middle)
        yield tile, length * (right - left) * KM_PER_TILE


class CarZoneTracker:
    """Track actual movements and departure origins for one car and one board."""

    def __init__(self, board: BoardZones):
        self.board = board
        self._entry_counts = Counter()
        self._distance_km = Counter()
        self._school_departures = Counter()
        self._last_departure_sequence = 0
        self._departure_complete = True
        self._movement_complete = True

    def observe_movement(self, start: Point, end: Point) -> None:
        """Observe only a real movement, never a spawn, snap or route reset."""
        if not _finite_point(start) or not _finite_point(end):
            # Do not publish a partial movement history as a complete measurement.
            self._movement_complete = False
            return
        if start == end:
            return
        if not isfinite(hypot(end[0] - start[0], end[1] - start[1])):
            self._movement_complete = False
            return

        previous = self.board.tile_at(*start)
        for tile, distance in _tile_segments(self.board, start, end):
            if tile is not None:
                self._distance_km[tile.variant] += distance
                if tile != previous:
                    self._entry_counts[tile.variant] += 1
            previous = tile

        # A step can finish exactly on a half-open grid boundary.
        # Count the actual destination tile once, even before distance is
        # accumulated in that tile on a subsequent step.
        destination = self.board.tile_at(*end)
        if destination is not None and destination != previous:
            self._entry_counts[destination.variant] += 1

    def observe_departure(self, event: LaneDepartureEvent | None) -> None:
        """Count a new event once, using its original measured position."""
        if event is None or event.sequence <= self._last_departure_sequence:
            return
        if event.sequence != self._last_departure_sequence + 1:
            self._departure_complete = False
        self._last_departure_sequence = event.sequence

        if not _finite_point((event.x, event.y)):
            self._departure_complete = False
            return
        tile = self.board.tile_at(event.x, event.y)
        if tile is not None and tile.variant in self.board.school_zone_tiles:
            self._school_departures[tile.variant] += 1

    @property
    def entries_by_tile(self) -> Mapping[str, int] | None:
        if not self._movement_complete:
            return None
        return MappingProxyType({
            tile.variant: self._entry_counts[tile.variant] for tile in self.board.tiles
        })

    @property
    def distance_by_tile_km(self) -> Mapping[str, float] | None:
        if not self._movement_complete:
            return None
        return MappingProxyType({
            tile.variant: float(self._distance_km[tile.variant]) for tile in self.board.tiles
        })

    @property
    def school_departures_by_tile(self) -> Mapping[str, int] | None:
        if not self._departure_complete:
            return None
        return MappingProxyType({
            variant: self._school_departures[variant]
            for variant in self.board.school_zone_tiles
        })

    @property
    def km_residential(self) -> float | None:
        if not self._movement_complete:
            return None
        return fsum(self._distance_km[v] for v in self.board.residential_tiles)

    @property
    def passes_school_tiles(self) -> int | None:
        if not self._movement_complete:
            return None
        return sum(self._entry_counts[v] for v in self.board.school_tiles)

    @property
    def junction_passes(self) -> int | None:
        if not self._movement_complete:
            return None
        return sum(self._entry_counts[v] for v in self.board.junction_tiles)

    @property
    def house_passes(self) -> Mapping[str, int] | None:
        """Each visit to a house-bearing tile counts for all its physical homes."""
        if not self._movement_complete:
            return None
        return MappingProxyType({
            house_id: self._entry_counts[tile.variant]
            for tile in self.board.tiles
            for house_id in tile.house_ids
        })

    @property
    def passes_per_house(self) -> int | None:
        houses = self.house_passes
        return sum(houses.values()) if houses is not None else None

    @property
    def lane_departures_school_zone(self) -> int | None:
        if not self._departure_complete:
            return None
        return sum(self._school_departures.values())


class TileOccupancyTracker:
    """Observe simultaneous positions at a common model timestamp."""

    def __init__(self, board: BoardZones):
        self.board = board
        self._peaks = Counter()
        self._has_observation = False
        self._complete = True

    def observe(self, positions: Iterable[Mapping[str, float] | None]) -> None:
        counts = Counter()
        has_vehicle = False
        for position in positions:
            has_vehicle = True
            if not isinstance(position, Mapping) or "x" not in position or "y" not in position:
                self._complete = False
                return
            point = (position["x"], position["y"])
            if not _finite_point(point):
                self._complete = False
                return
            tile = self.board.tile_at(*point)
            if tile is not None:
                counts[tile.variant] += 1

        if not has_vehicle:
            return
        self._has_observation = True
        for variant, count in counts.items():
            self._peaks[variant] = max(self._peaks[variant], count)

    @property
    def peak_by_tile(self) -> Mapping[str, int] | None:
        if not self._has_observation or not self._complete:
            return None
        return MappingProxyType({
            tile.variant: self._peaks[tile.variant] for tile in self.board.tiles
        })

    @property
    def max_cars_same_tile(self) -> int | None:
        if not self._has_observation or not self._complete:
            return None
        return max(self._peaks.values(), default=0)
