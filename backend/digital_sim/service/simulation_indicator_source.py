"""Read simulation measurements without invoking the score calculator."""

from __future__ import annotations

from dataclasses import dataclass
from math import fsum, isfinite
from typing import TYPE_CHECKING

from backend.digital_sim.domain.package import PackageStatus
from backend.score.config import TRIP
from backend.score.stakeholder.catalogue import INDICATOR_CATALOGUE
from backend.score.stakeholder.models import IndicatorSet, IndicatorValue, IndicatorValues

if TYPE_CHECKING:
    from backend.digital_sim.domain.car_agent import CarAgent
    from backend.digital_sim.domain.car_model import CarModel
    from backend.digital_sim.domain.house import House


# The remaining catalogue entries require spatial tracking.
COLLECTED_CAR_INDICATORS = (
    "km_total",
    "idle_sec",
    "soc_used_pct",
    "packages_delivered",
    "revenue_eur",
    "cost_eur",
    "lane_departures",
)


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


def _car_indicators(agent: CarAgent, tariffs: SimulationTariffs) -> dict[str, IndicatorValue]:
    distance = _measurement(getattr(agent, "distance_travelled_km", None))
    packages = _measurement(getattr(agent, "packages_delivered", None), count=True)

    return {
        "km_total": distance,
        "idle_sec": _measurement(getattr(agent, "time_idle_seconds", None)),
        "soc_used_pct": _soc_used(agent),
        "packages_delivered": packages,
        "revenue_eur": _estimate(packages, tariffs.revenue_per_package),
        "cost_eur": _estimate(distance, tariffs.cost_per_km),
        "lane_departures": _measurement(getattr(agent, "lane_departures", None), count=True),
    }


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


def _aggregate_car_indicators(
    cars: dict[str, IndicatorValues],
) -> dict[str, IndicatorValue]:
    fleet = {}
    for indicator in COLLECTED_CAR_INDICATORS:
        definition = INDICATOR_CATALOGUE[indicator]
        values = [measurements[indicator] for measurements in cars.values()]

        # A partial sum/mean must not be presented as a complete fleet value.
        if not values or any(value is None for value in values):
            fleet[indicator] = None
            continue

        try:
            if definition.aggregation == "mean":
                aggregate = fsum(values) / len(values)
            elif definition.aggregation == "sum":
                aggregate = sum(values) if definition.is_count else fsum(values)
            else:
                raise ValueError(f"Unsupported car aggregation: {definition.aggregation!r}.")
        except OverflowError:
            fleet[indicator] = None
            continue

        fleet[indicator] = _measurement(aggregate, count=definition.is_count)
    return fleet


class SimulationIndicatorSource:
    """ME-10 measurement adapter for the existing cumulative run statistics.

    Create this source for one CarModel. Reading a snapshot has no side effects
    and does not advance the model. Zone tracking will be added separately.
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
        """Return basic measurements with unimplemented tracking fields set to null."""
        cars = {}
        agents = getattr(self._model, "agents", None)
        if agents is not None:
            for agent in agents:
                entity_id = _entity_id(getattr(agent, "id", None))
                if entity_id in cars:
                    raise ValueError(f"Duplicate car ID: {entity_id!r}.")
                cars[entity_id] = _car_indicators(agent, self._tariffs)

        houses = {}
        model_houses = getattr(self._model, "houses", None)
        if model_houses is not None:
            for raw_id, house in model_houses.items():
                entity_id = _entity_id(raw_id)
                if entity_id in houses:
                    raise ValueError(f"Duplicate house ID: {entity_id!r}.")
                houses[entity_id] = {"packages_delivered": _delivered_at_house(house)}

        return IndicatorSet(
            run_id=run_id,
            source="simulation",
            fleet=_aggregate_car_indicators(cars),
            cars=cars,
            houses=houses,
        )
