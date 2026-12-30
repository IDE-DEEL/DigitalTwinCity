"""Transparent result snapshots for one role evaluated against one run."""

from collections.abc import Mapping
from dataclasses import dataclass
from math import fsum, isclose
from types import MappingProxyType

from backend.score.stakeholder.catalogue import Scope
from backend.score.stakeholder.definitions import (
    CriterionFormula,
    StakeholderRole,
    _non_negative_number,
    _require_fields,
    _require_text,
)
from backend.score.stakeholder.models import IndicatorValues, _freeze_values


SCORE_SCHEMA_VERSION = 1
# Compare unrounded score components with tolerance for floating-point arithmetic.
_SCORE_TOLERANCE = 1e-9


def _score_number(value: float, label: str) -> float:
    value = _non_negative_number(value, label)
    if value > 100:
        raise ValueError(f"{label} must be between 0 and 100.")
    return value


@dataclass(frozen=True)
class CriterionScore:
    """One already-evaluated criterion and the measurements used by its formula."""

    definition: CriterionFormula
    indicator_values: IndicatorValues
    score: float
    contribution: float

    def __post_init__(self) -> None:
        if not isinstance(self.definition, CriterionFormula):
            raise ValueError("Invalid scored criterion definition.")

        # Use the same measurement validation as IndicatorSet, but keep only the
        # values actually used by the formula in the result breakdown.
        validated = _freeze_values(self.indicator_values, Scope.FLEET)
        used = {key: validated[key] for key in self.indicator_values}
        if any(value is None for value in used.values()):
            raise ValueError("A scored criterion cannot use an unknown measurement.")

        object.__setattr__(self, "indicator_values", MappingProxyType(used))
        object.__setattr__(self, "score", _score_number(self.score, "Criterion score"))
        object.__setattr__(self, "contribution", _score_number(self.contribution, "Contribution"))

    def to_dict(self) -> dict:
        return {
            **self.definition.to_dict(),
            "indicatorValues": dict(self.indicator_values),
            "score": self.score,
            "contribution": self.contribution,
        }

    @classmethod
    def from_dict(cls, payload: Mapping) -> "CriterionScore":
        definition_fields = {"criterion", "value", "weight", "formula", "why"}
        _require_fields(payload, definition_fields | {"indicatorValues", "score", "contribution"})
        return cls(
            definition=CriterionFormula.from_dict({key: payload[key] for key in definition_fields}),
            indicator_values=payload["indicatorValues"],
            score=payload["score"],
            contribution=payload["contribution"],
        )


@dataclass(frozen=True)
class StakeholderScore:
    """A historical result with the exact role definition and score breakdown.

    The future evaluation service supplies the scores and contributions. This
    object checks their structural and numerical consistency without executing
    formulas or calculating criterion scores.
    """

    run_id: str
    role: StakeholderRole
    criteria: tuple[CriterionScore, ...]
    total: float
    schema_version: int = SCORE_SCHEMA_VERSION

    def __post_init__(self) -> None:
        _require_text(self.run_id, "Run ID")
        if type(self.schema_version) is not int or self.schema_version != SCORE_SCHEMA_VERSION:
            raise ValueError(f"Unsupported score schema version: {self.schema_version!r}.")
        if not isinstance(self.role, StakeholderRole):
            raise ValueError("Invalid stakeholder role.")
        if not isinstance(self.criteria, (tuple, list)):
            raise ValueError("Invalid criterion scores.")
        criteria = tuple(self.criteria)
        if any(not isinstance(item, CriterionScore) for item in criteria):
            raise ValueError("Invalid criterion score.")
        if tuple(item.definition for item in criteria) != self.role.criteria:
            raise ValueError("Criterion scores must match the role's criteria in order.")
        object.__setattr__(self, "criteria", criteria)
        object.__setattr__(self, "total", _score_number(self.total, "Total score"))

        # Check the result supplied by the evaluator; do not silently repair it.
        for item, weight in zip(criteria, self.role.normalized_weights, strict=True):
            expected = weight * item.score
            if not isclose(item.contribution, expected, rel_tol=0, abs_tol=_SCORE_TOLERANCE):
                raise ValueError(f"Inconsistent contribution for {item.definition.criterion!r}.")
        if not isclose(
            self.total,
            fsum(item.contribution for item in criteria),
            rel_tol=0,
            abs_tol=_SCORE_TOLERANCE,
        ):
            raise ValueError("Total score does not match the criterion contributions.")

    def to_dict(self) -> dict:
        return {
            "schemaVersion": self.schema_version,
            "runId": self.run_id,
            "role": self.role.to_dict(),
            "criteria": [item.to_dict() for item in self.criteria],
            "total": self.total,
        }

    @classmethod
    def from_dict(cls, payload: Mapping) -> "StakeholderScore":
        _require_fields(payload, {"schemaVersion", "runId", "role", "criteria", "total"})
        if not isinstance(payload["criteria"], list):
            raise ValueError("Criterion scores must be a JSON array.")
        return cls(
            run_id=payload["runId"],
            role=StakeholderRole.from_dict(payload["role"]),
            criteria=tuple(CriterionScore.from_dict(item) for item in payload["criteria"]),
            total=payload["total"],
            schema_version=payload["schemaVersion"],
        )
