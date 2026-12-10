"""Validation models for simulation score category settings."""

from pydantic import BaseModel, ConfigDict, Field, model_validator

from backend.score.config import WEIGHTS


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


class ScoreConfigPayload(BaseModel):
    """Score settings received when a simulation starts."""

    model_config = ConfigDict(extra="forbid")

    weights: ScoreWeightsPayload = Field(default_factory=default_score_weights)
