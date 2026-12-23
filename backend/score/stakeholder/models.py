"""Immutable run measurements, independent of stakeholder formulas."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from math import isfinite
from types import MappingProxyType
from typing import Protocol

from backend.score.stakeholder.catalogue import (
    CATALOGUE_VERSION,
    INDICATOR_CATALOGUE,
    Scope,
)


INDICATOR_SCHEMA_VERSION = 1
IndicatorValue = int | float | None
IndicatorValues = Mapping[str, IndicatorValue]
ScopedValues = Mapping[str, IndicatorValues]


def _validate_id(value: str, label: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a non-empty string.")


def _freeze_values(values: IndicatorValues, scope: Scope) -> IndicatorValues:
    if not isinstance(values, Mapping):
        raise ValueError(f"{scope.value} values must be a mapping.")

    allowed = {
        key: definition
        for key, definition in INDICATOR_CATALOGUE.items()
        if scope in definition.scopes
    }
    for key in values:
        if key not in allowed:
            raise ValueError(f"Unknown indicator for {scope.value}: {key!r}.")

    # Missing measurements are unknown, not zero.
    normalized = {}
    for key, definition in allowed.items():
        value = values.get(key)
        if value is not None:
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(f"{key} must be a finite number or null.")
            try:
                finite = isfinite(value)
            except OverflowError:
                finite = False
            if not finite or value < 0:
                raise ValueError(f"{key} must be finite and non-negative.")
            if definition.is_count:
                if int(value) != value:
                    raise ValueError(f"{key} must be a whole number.")
                value = int(value)
            else:
                value = float(value)
        normalized[key] = value
    return MappingProxyType(normalized)


def _freeze_scoped(values: ScopedValues, scope: Scope) -> ScopedValues:
    if not isinstance(values, Mapping):
        raise ValueError(f"{scope.value} must be a mapping of entity IDs.")
    result = {}
    for entity_id, measurements in values.items():
        _validate_id(entity_id, f"{scope.value} ID")
        result[entity_id] = _freeze_values(measurements, scope)
    return MappingProxyType(result)


@dataclass(frozen=True)
class IndicatorSet:
    """A read-only snapshot of measurements for one simulation or live-twin run.

    The fleet vector is the input to stakeholder formulas. Car, house and
    zone vectors retain detail for later analysis. Values are not inferred
    from each other here; the measurement source owns aggregation.
    """

    run_id: str
    source: str
    fleet: IndicatorValues = field(default_factory=dict)
    cars: ScopedValues = field(default_factory=dict)
    houses: ScopedValues = field(default_factory=dict)
    zones: ScopedValues = field(default_factory=dict)
    schema_version: int = INDICATOR_SCHEMA_VERSION
    catalogue_version: int = CATALOGUE_VERSION

    def __post_init__(self) -> None:
        _validate_id(self.run_id, "Run ID")
        _validate_id(self.source, "Source")
        for label, value, supported in (
            ("schema", self.schema_version, INDICATOR_SCHEMA_VERSION),
            ("catalogue", self.catalogue_version, CATALOGUE_VERSION),
        ):
            if type(value) is not int or value != supported:
                raise ValueError(f"Unsupported indicator {label} version: {value!r}.")

        object.__setattr__(self, "fleet", _freeze_values(self.fleet, Scope.FLEET))
        object.__setattr__(self, "cars", _freeze_scoped(self.cars, Scope.CAR))
        object.__setattr__(self, "houses", _freeze_scoped(self.houses, Scope.HOUSE))
        object.__setattr__(self, "zones", _freeze_scoped(self.zones, Scope.ZONE))

    def to_dict(self) -> dict:
        """Serialize without rounding or exposing mutable internal state."""
        return {
            "schemaVersion": self.schema_version,
            "catalogueVersion": self.catalogue_version,
            "runId": self.run_id,
            "source": self.source,
            "fleet": dict(self.fleet),
            "cars": {key: dict(values) for key, values in self.cars.items()},
            "houses": {key: dict(values) for key, values in self.houses.items()},
            "zones": {key: dict(values) for key, values in self.zones.items()},
        }

    @classmethod
    def from_dict(cls, payload: Mapping) -> "IndicatorSet":
        """Read a versioned snapshot without silently accepting unknown fields."""
        fields = {
            "schemaVersion", "catalogueVersion", "runId", "source",
            "fleet", "cars", "houses", "zones",
        }
        if not isinstance(payload, Mapping) or set(payload) != fields:
            raise ValueError("Invalid indicator snapshot fields.")
        return cls(
            run_id=payload["runId"],
            source=payload["source"],
            fleet=payload["fleet"],
            cars=payload["cars"],
            houses=payload["houses"],
            zones=payload["zones"],
            schema_version=payload["schemaVersion"],
            catalogue_version=payload["catalogueVersion"],
        )


class IndicatorSource(Protocol):
    """Common measurement boundary for simulation now and live twin later."""

    def collect_indicators(self, run_id: str) -> IndicatorSet:
        """Return the raw indicator snapshot for the given run."""
        ...
