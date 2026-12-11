"""Validation models for simulation score category settings."""

from pydantic import BaseModel, ConfigDict, Field, model_validator

from math import isclose

from backend.score.config import WEIGHTS, ADVANCED_CONFIG
from backend.score.models import ScoreAdvancedConfig


class ScoreWeightsPayload(BaseModel):
    """Six independently configurable, non-negative category weights."""

    model_config = ConfigDict(extra="forbid")

    environment: float = Field(strict=True, ge=0, le=20, allow_inf_nan=False)
    economic: float = Field(strict=True, ge=0, le=20, allow_inf_nan=False)
    social: float = Field(strict=True, ge=0, le=20, allow_inf_nan=False)
    energy: float = Field(strict=True, ge=0, le=20, allow_inf_nan=False)
    safety: float = Field(strict=True, ge=0, le=20, allow_inf_nan=False)
    maintenance: float = Field(strict=True, ge=0, le=20, allow_inf_nan=False)

    @model_validator(mode="after")
    def require_positive_total(self):
        """Prevent a zero denominator in the weighted average."""
        if sum((
            self.environment,
            self.economic,
            self.social,
            self.energy,
            self.safety,
            self.maintenance,
        )) <= 0:
            raise ValueError("At least one score category weight must be greater than zero")
        return self


def default_score_weights() -> ScoreWeightsPayload:
    """Build independent defaults from the backend's canonical weights."""
    return ScoreWeightsPayload(
        environment=WEIGHTS.environment,
        economic=WEIGHTS.economic,
        social=WEIGHTS.social,
        energy=WEIGHTS.energy,
        safety=WEIGHTS.safety,
        maintenance=WEIGHTS.maintenance,
    )


class ScoreAdvancedPayload(BaseModel):
    """Active simulation calculation parameters, supplied as a complete group."""

    model_config = ConfigDict(extra="forbid")

    co2EmissionDivisor: float = Field(strict=True, gt=0, allow_inf_nan=False)
    profitWeight: float = Field(strict=True, ge=0, le=1, allow_inf_nan=False)
    budgetWeight: float = Field(strict=True, ge=0, le=1, allow_inf_nan=False)
    wrongWayPenalty: float = Field(strict=True, ge=0, le=100, allow_inf_nan=False)
    idleTimeReferenceSec: float = Field(strict=True, gt=0, allow_inf_nan=False)
    maxIdleTimePenalty: float = Field(strict=True, ge=0, le=100, allow_inf_nan=False)
    speedWearFactor: float = Field(strict=True, ge=0, allow_inf_nan=False)
    speedWeight: float = Field(strict=True, ge=0, le=1, allow_inf_nan=False)
    pidWearWeight: float = Field(strict=True, ge=0, le=1, allow_inf_nan=False)

    @model_validator(mode="after")
    def validate_internal_weights(self):
        for first, second in ((self.profitWeight, self.budgetWeight),
                              (self.speedWeight, self.pidWearWeight)):
            if not isclose(first + second, 1.0, rel_tol=0, abs_tol=1e-9):
                raise ValueError("Internal weights must sum to 1.0")
        return self

    def to_domain(self) -> ScoreAdvancedConfig:
        from dataclasses import replace
        return replace(ADVANCED_CONFIG, **{
            domain: getattr(self, api) for api, domain in ADVANCED_FIELDS.items()
        })


ADVANCED_FIELDS = {
    "co2EmissionDivisor": "co2_emission_divisor",
    "profitWeight": "profit_weight",
    "budgetWeight": "budget_weight",
    "wrongWayPenalty": "wrong_way_penalty",
    "idleTimeReferenceSec": "idle_time_reference_sec",
    "maxIdleTimePenalty": "max_idle_time_penalty",
    "speedWearFactor": "speed_wear_factor",
    "speedWeight": "speed_weight",
    "pidWearWeight": "pid_wear_weight",
}


def default_score_advanced() -> ScoreAdvancedPayload:
    return ScoreAdvancedPayload(**{
        api: getattr(ADVANCED_CONFIG, domain) for api, domain in ADVANCED_FIELDS.items()
    })


class ScoreConfigPayload(BaseModel):
    """Score settings received when a simulation starts."""

    model_config = ConfigDict(extra="forbid")

    weights: ScoreWeightsPayload = Field(default_factory=default_score_weights)
    advanced: ScoreAdvancedPayload = Field(default_factory=default_score_advanced)
