"""Versioned learner-defined stakeholder roles and criterion formulas."""

from collections.abc import Mapping
from dataclasses import dataclass
from math import fsum, isfinite

from backend.score.stakeholder.catalogue import CATALOGUE_VERSION, CRITERION_CATALOGUE


ROLE_SCHEMA_VERSION = 1
WEIGHTED_SUM = "weighted_sum"


def _require_text(value: str, label: str, *, optional: bool = False) -> None:
    if not isinstance(value, str) or (not optional and not value.strip()):
        raise ValueError(f"{label} must be a {'string' if optional else 'non-empty string'}.")


def _require_fields(payload: Mapping, required: set[str], optional=()) -> None:
    if (
        not isinstance(payload, Mapping)
        or not required.issubset(payload)
        or not set(payload).issubset(required.union(optional))
    ):
        raise ValueError("Invalid stakeholder payload fields.")


def _non_negative_number(value: float, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label} must be a finite non-negative number.")
    try:
        valid = isfinite(value) and value >= 0
    except OverflowError:
        valid = False
    if not valid:
        raise ValueError(f"{label} must be a finite non-negative number.")
    return float(value)


@dataclass(frozen=True)
class CriterionFormula:
    """One selected criterion, including the learner's formula and reasoning."""

    criterion: str
    formula: str
    weight: float
    why: str

    def __post_init__(self) -> None:
        _require_text(self.criterion, "Criterion")
        if self.criterion not in CRITERION_CATALOGUE:
            raise ValueError(f"Unknown criterion: {self.criterion!r}.")
        _require_text(self.formula, "Formula")
        _require_text(self.why, "Justification")
        object.__setattr__(self, "weight", _non_negative_number(self.weight, "Weight"))

    @property
    def value(self) -> str:
        # The value tag is a developer-owned property, not a learner setting.
        return CRITERION_CATALOGUE[self.criterion].value

    def to_dict(self) -> dict:
        return {
            "criterion": self.criterion,
            "value": self.value,
            "weight": self.weight,
            "formula": self.formula,
            "why": self.why,
        }

    @classmethod
    def from_dict(cls, payload: Mapping) -> "CriterionFormula":
        _require_fields(payload, {"criterion", "value", "weight", "formula", "why"})
        criterion = cls(
            criterion=payload["criterion"],
            formula=payload["formula"],
            weight=payload["weight"],
            why=payload["why"],
        )
        if payload["value"] != criterion.value:
            raise ValueError(f"Incorrect value tag for {criterion.criterion!r}.")
        return criterion


@dataclass(frozen=True)
class StakeholderRole:
    """A complete, independent definition for one stakeholder perspective.

    This model validates structure and relative weights. Formula parsing and
    evaluation are deliberately outside the model.
    """

    name: str
    criteria: tuple[CriterionFormula, ...]
    description: str = ""
    author: str = ""
    cohort: str = ""
    aggregation: str = WEIGHTED_SUM
    schema_version: int = ROLE_SCHEMA_VERSION
    catalogue_version: int = CATALOGUE_VERSION

    def __post_init__(self) -> None:
        _require_text(self.name, "Stakeholder")
        for label in ("description", "author", "cohort"):
            _require_text(getattr(self, label), label, optional=True)
        for label, version, supported in (
            ("schema", self.schema_version, ROLE_SCHEMA_VERSION),
            ("catalogue", self.catalogue_version, CATALOGUE_VERSION),
        ):
            if type(version) is not int or version != supported:
                raise ValueError(f"Unsupported role {label} version: {version!r}.")
        if self.aggregation != WEIGHTED_SUM:
            raise ValueError("Only weighted_sum aggregation is supported.")
        if not isinstance(self.criteria, (tuple, list)) or not self.criteria:
            raise ValueError("A stakeholder must select at least one criterion.")
        criteria = tuple(self.criteria)
        if any(not isinstance(criterion, CriterionFormula) for criterion in criteria):
            raise ValueError("Invalid criterion definition.")
        if len({criterion.criterion for criterion in criteria}) != len(criteria):
            raise ValueError("A criterion may only be selected once per stakeholder.")
        object.__setattr__(self, "criteria", criteria)

        try:
            total_weight = self.total_weight
        except OverflowError:
            raise ValueError("Total criterion weight must be finite.") from None
        if not isfinite(total_weight) or total_weight <= 0:
            raise ValueError("Total criterion weight must be finite and greater than zero.")

    @property
    def total_weight(self) -> float:
        return fsum(criterion.weight for criterion in self.criteria)

    @property
    def normalized_weights(self) -> tuple[float, ...]:
        """Return relative weights in criterion order without changing the role."""
        total = self.total_weight
        return tuple(criterion.weight / total for criterion in self.criteria)

    def to_dict(self) -> dict:
        """Return a versioned, JSON-compatible copy of this role."""
        return {
            "schemaVersion": self.schema_version,
            "catalogueVersion": self.catalogue_version,
            "stakeholder": self.name,
            "description": self.description,
            "author": self.author,
            "cohort": self.cohort,
            "criteria": [criterion.to_dict() for criterion in self.criteria],
            "aggregation": self.aggregation,
        }

    @classmethod
    def from_dict(cls, payload: Mapping) -> "StakeholderRole":
        """Accept the pilot JSON shape, including the example in the design."""
        _require_fields(
            payload,
            {"schemaVersion", "stakeholder", "criteria", "aggregation"},
            {"catalogueVersion", "description", "author", "cohort"},
        )
        if not isinstance(payload["criteria"], list):
            raise ValueError("Criteria must be a JSON array.")
        return cls(
            name=payload["stakeholder"],
            criteria=tuple(CriterionFormula.from_dict(item) for item in payload["criteria"]),
            description=payload.get("description", ""),
            author=payload.get("author", ""),
            cohort=payload.get("cohort", ""),
            aggregation=payload["aggregation"],
            schema_version=payload["schemaVersion"],
            catalogue_version=payload.get("catalogueVersion", 1),
        )
