"""Read simulation measurements without invoking the score calculator."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from math import fsum, isfinite
from typing import TYPE_CHECKING

from backend.digital_sim.domain.board_zones import BoardZones
from backend.digital_sim.domain.package import PackageStatus
from backend.score.config import TRIP
from backend.score.stakeholder.catalogue import INDICATOR_CATALOGUE
from backend.score.stakeholder.models import IndicatorSet, IndicatorValue, IndicatorValues

if TYPE_CHECKING:
    from backend.digital_sim.domain.car_agent import CarAgent
    from backend.digital_sim.domain.car_model import CarModel
    from backend.digital_sim.domain.house import House
    from backend.digital_sim.domain.zone_tracker import CarZoneTracker


# Measurements available even when clients have no physical board metadata.
COLLECTED_CAR_INDICATORS = (
    "km_total",
    "idle_sec",
    "soc_used_pct",
    "packages_delivered",
    "revenue_eur",
    "cost_eur",
    "lane_departures",
)

SPATIAL_CAR_INDICATORS = (
    "km_residential",
    "passes_school_tiles",
    "junction_passes",
    "lane_departures_school_zone",
    "passes_per_house",
)

CAR_INDICATORS = COLLECTED_CAR_INDICATORS + SPATIAL_CAR_INDICATORS


@dataclass(frozen=True)
class SimulationTariffs:
    """Economic model inputs captured when a run's measurement source is created."""

    cost_per_km: float | None
    revenue_per_package: float | None


def _measurement(value: object, *, count: bool = False) -> IndicatorValue:
    """Treat absent or invalid source data as unknown rather than inventing zero."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        if not isfinite(value) or value < 0:
            return None
    except OverflowError:
        return None
    if count:
        return int(value) if int(value) == value else None
    return float(value)


def _entity_id(value: object) -> str:
    if type(value) not in (str, int) or not str(value).strip():
        raise ValueError("A simulation entity must have a valid ID.")
    return str(value)


def _soc_used(agent: CarAgent) -> IndicatorValue:
    start = _measurement(getattr(agent, "initial_state_of_charge", None))
    end = _measurement(getattr(agent, "state_of_charge", None))
    if start is None or end is None or start > 100 or end > start:
        # Charging or an invalid reading cannot represent known consumption.
        return None
    return start - end


def _estimate(value: IndicatorValue, tariff: IndicatorValue) -> IndicatorValue:
    if value is None or tariff is None:
        return None
    try:
        return _measurement(value * tariff)
    except OverflowError:
        return None


def _car_indicators(
    agent: CarAgent,
    tariffs: SimulationTariffs,
    tracker: CarZoneTracker | None,
) -> dict[str, IndicatorValue]:
    distance = _measurement(getattr(agent, "distance_travelled_km", None))
    packages = _measurement(getattr(agent, "packages_delivered", None), count=True)

    values = {
        "km_total": distance,
        "idle_sec": _measurement(getattr(agent, "time_idle_seconds", None)),
        "soc_used_pct": _soc_used(agent),
        "packages_delivered": packages,
        "revenue_eur": _estimate(packages, tariffs.revenue_per_package),
        "cost_eur": _estimate(distance, tariffs.cost_per_km),
        "lane_departures": _measurement(getattr(agent, "lane_departures", None), count=True),
    }
    for indicator in SPATIAL_CAR_INDICATORS:
        values[indicator] = _measurement(
            getattr(tracker, indicator, None),
            count=INDICATOR_CATALOGUE[indicator].is_count,
        )
    return values


def _delivered_at_house(house: House) -> IndicatorValue:
    packages = getattr(house, "packages", None)
    if packages is None:
        return None

    delivered = 0
    for package in packages:
        status = getattr(package, "status", None)
        if not isinstance(status, PackageStatus):
            return None
        if status is PackageStatus.DELIVERED:
            delivered += 1
    return delivered


def _aggregate(indicator: str, values: list[IndicatorValue]) -> IndicatorValue:
    """Apply the catalogue rule, preserving unknowns instead of partial totals."""
    definition = INDICATOR_CATALOGUE[indicator]
    if not values or any(value is None for value in values):
        return None

    try:
        if definition.aggregation == "mean":
            aggregate = fsum(values) / len(values)
        elif definition.aggregation == "sum":
            aggregate = sum(values) if definition.is_count else fsum(values)
        elif definition.aggregation == "max":
            aggregate = max(values)
        else:
            raise ValueError(f"Unsupported aggregation: {definition.aggregation!r}.")
    except OverflowError:
        return None
    return _measurement(aggregate, count=definition.is_count)


def _aggregate_car_indicators(
    cars: dict[str, IndicatorValues],
) -> dict[str, IndicatorValue]:
    return {
        indicator: _aggregate(
            indicator, [measurements[indicator] for measurements in cars.values()]
        )
        for indicator in CAR_INDICATORS
    }


def _matching_tracker(agent: CarAgent, board: BoardZones | None) -> CarZoneTracker | None:
    tracker = getattr(agent, "zone_tracker", None)
    if board is None or getattr(tracker, "board", None) is not board:
        return None
    return tracker


def _read_map(tracker: object, field: str) -> Mapping | None:
    value = getattr(tracker, field, None)
    return value if isinstance(value, Mapping) else None


def _map_value(
    values: Mapping | None, key: str, indicator: str,
) -> IndicatorValue:
    value = values.get(key) if values is not None else None
    return _measurement(value, count=INDICATOR_CATALOGUE[indicator].is_count)


def _collect_houses(
    model: CarModel,
    board: BoardZones | None,
    trackers: list[CarZoneTracker | None],
) -> dict[str, dict[str, IndicatorValue]]:
    houses = {}
    model_houses = getattr(model, "houses", None)
    if model_houses is not None:
        for raw_id, house in model_houses.items():
            entity_id = _entity_id(raw_id)
            if entity_id in houses:
                raise ValueError(f"Duplicate house ID: {entity_id!r}.")
            houses[entity_id] = {"packages_delivered": _delivered_at_house(house)}

    # Physical houses without deliveries still have traffic exposure. A house
    # outside the delivery scenario has no measured package result.
    if board is not None:
        visits = [_read_map(tracker, "house_passes") for tracker in trackers]
        for tile in board.tiles:
            for house_id in tile.house_ids:
                house_values = houses.setdefault(house_id, {"packages_delivered": None})
                house_values["passes_per_house"] = _aggregate(
                    "passes_per_house",
                    [_map_value(counts, house_id, "passes_per_house") for counts in visits],
                )
    return houses


def _collect_zones(
    model: CarModel,
    board: BoardZones | None,
    trackers: list[CarZoneTracker | None],
) -> dict[str, dict[str, IndicatorValue]]:
    """One zone vector per physical road tile, not overlapping zone totals."""
    if board is None:
        return {}

    entries = [_read_map(tracker, "entries_by_tile") for tracker in trackers]
    distances = [_read_map(tracker, "distance_by_tile_km") for tracker in trackers]
    departures = [_read_map(tracker, "school_departures_by_tile") for tracker in trackers]
    occupancy = getattr(model, "tile_occupancy", None)
    peaks = (
        _read_map(occupancy, "peak_by_tile")
        if getattr(occupancy, "board", None) is board and trackers
        else None
    )

    def contribution(indicator, variant, applicable, measurements):
        if not trackers:
            return None
        # A known tile outside the indicator's zone contributes exactly zero.
        if variant not in applicable:
            return _measurement(0, count=INDICATOR_CATALOGUE[indicator].is_count)
        return _aggregate(
            indicator, [_map_value(values, variant, indicator) for values in measurements]
        )

    zones = {}
    for tile in board.tiles:
        variant = tile.variant
        zones[variant] = {
            "km_residential": contribution(
                "km_residential", variant, board.residential_tiles, distances,
            ),
            "passes_school_tiles": contribution(
                "passes_school_tiles", variant, board.school_tiles, entries,
            ),
            "junction_passes": contribution(
                "junction_passes", variant, board.junction_tiles, entries,
            ),
            "lane_departures_school_zone": contribution(
                "lane_departures_school_zone", variant, board.school_zone_tiles, departures,
            ),
            "max_cars_same_tile": _map_value(peaks, variant, "max_cars_same_tile"),
        }
    return zones


class SimulationIndicatorSource:
    """ME-10 measurement adapter for the existing cumulative run statistics.

    Create this source for one CarModel. Reading a snapshot has no side effects
    and does not advance the model or invoke legacy scoring.
    """

    def __init__(
        self,
        model: CarModel,
        *,
        tariffs: SimulationTariffs | None = None,
    ):
        if model is None:
            raise ValueError("A simulation model is required.")
        self._model = model
        if tariffs is None:
            # Reuse the existing model tariffs, not the legacy score formulas.
            tariffs = SimulationTariffs(TRIP.cost_per_km, TRIP.revenue_per_package)
        self._tariffs = SimulationTariffs(
            cost_per_km=_measurement(tariffs.cost_per_km),
            revenue_per_package=_measurement(tariffs.revenue_per_package),
        )

    def collect_indicators(self, run_id: str) -> IndicatorSet:
        """Return the full versioned indicator snapshot for the current model."""
        board = getattr(self._model, "board_zones", None)
        cars = {}
        trackers = []
        agents = getattr(self._model, "agents", None)
        if agents is not None:
            for agent in agents:
                entity_id = _entity_id(getattr(agent, "id", None))
                if entity_id in cars:
                    raise ValueError(f"Duplicate car ID: {entity_id!r}.")
                tracker = _matching_tracker(agent, board)
                trackers.append(tracker)
                cars[entity_id] = _car_indicators(agent, self._tariffs, tracker)

        houses = _collect_houses(self._model, board, trackers)
        zones = _collect_zones(self._model, board, trackers)
        fleet = _aggregate_car_indicators(cars)
        # Peak occupancy is a spatial maximum, never a sum of car maxima.
        fleet["max_cars_same_tile"] = _aggregate(
            "max_cars_same_tile",
            [measurements["max_cars_same_tile"] for measurements in zones.values()],
        )

        return IndicatorSet(
            run_id=run_id,
            source="simulation",
            fleet=fleet,
            cars=cars,
            houses=houses,
            zones=zones,
        )
