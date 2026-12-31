"""Versioned, immutable simulation runs and stakeholder assessments."""

from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import UUID, uuid4

from backend.score.stakeholder.definitions import _require_fields, _require_text
from backend.score.stakeholder.models import IndicatorSet
from backend.score.stakeholder.results import StakeholderScore


HISTORY_SCHEMA_VERSION = 1
RUN_STATUSES = frozenset({"completed", "stopped", "deadlocked", "disconnected", "replaced", "failed"})


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _identifier(value: str) -> None:
    if not isinstance(value, str):
        raise ValueError("Invalid history identifier.")
    try:
        if UUID(value).hex != value:
            raise ValueError("Non-canonical history identifier.")
    except ValueError:
        raise ValueError("Invalid history identifier.") from None


def _timestamp(value: str) -> datetime:
    if not isinstance(value, str):
        raise ValueError("Invalid history timestamp.")
    timestamp = datetime.fromisoformat(value)
    if timestamp.tzinfo is None:
        raise ValueError("History timestamp must include a timezone.")
    return timestamp.astimezone(timezone.utc)


def _version(value: int) -> None:
    if type(value) is not int or value != HISTORY_SCHEMA_VERSION:
        raise ValueError("Unsupported history schema version.")


@dataclass(frozen=True)
class SavedSimulationRun:
    """Final measurements, captured once for one simulation run."""

    indicators: IndicatorSet
    scenario: str
    started_at: datetime
    ended_at: datetime
    status: str
    demo_mode: bool = False
    schema_version: int = HISTORY_SCHEMA_VERSION

    def __post_init__(self):
        _version(self.schema_version)
        if not isinstance(self.indicators, IndicatorSet) or self.indicators.source != "simulation":
            raise ValueError("A simulation IndicatorSet is required.")
        _identifier(self.indicators.run_id)
        _require_text(self.scenario, "Scenario")
        if not isinstance(self.status, str) or self.status not in RUN_STATUSES:
            raise ValueError("Unknown terminal run status.")
        if type(self.demo_mode) is not bool:
            raise ValueError("Invalid demo mode.")
        for timestamp in (self.started_at, self.ended_at):
            if not isinstance(timestamp, datetime) or timestamp.utcoffset() is None:
                raise ValueError("History timestamps must include a timezone.")
        if self.ended_at < self.started_at:
            raise ValueError("Run ended before it started.")

    @property
    def run_id(self) -> str:
        return self.indicators.run_id

    def summary(self) -> dict:
        return {
            "schemaVersion": self.schema_version,
            "runId": self.run_id,
            "scenario": self.scenario,
            "startedAt": self.started_at.astimezone(timezone.utc).isoformat(),
            "endedAt": self.ended_at.astimezone(timezone.utc).isoformat(),
            "status": self.status,
            "demoMode": self.demo_mode,
        }

    def to_dict(self) -> dict:
        return {**self.summary(), "indicatorSet": self.indicators.to_dict()}

    @classmethod
    def from_dict(cls, payload) -> "SavedSimulationRun":
        _require_fields(payload, {
            "schemaVersion", "runId", "scenario", "startedAt", "endedAt",
            "status", "demoMode", "indicatorSet",
        })
        result = cls(
            indicators=IndicatorSet.from_dict(payload["indicatorSet"]),
            scenario=payload["scenario"],
            started_at=_timestamp(payload["startedAt"]),
            ended_at=_timestamp(payload["endedAt"]),
            status=payload["status"],
            demo_mode=payload["demoMode"],
            schema_version=payload["schemaVersion"],
        )
        if result.run_id != payload["runId"]:
            raise ValueError("Run and IndicatorSet identifiers must match.")
        return result


@dataclass(frozen=True)
class SavedStakeholderAssessment:
    """An append-only evaluation; the result already owns the role snapshot."""

    assessment_id: str
    created_at: datetime
    result: StakeholderScore
    schema_version: int = HISTORY_SCHEMA_VERSION

    def __post_init__(self):
        _version(self.schema_version)
        _identifier(self.assessment_id)
        if not isinstance(self.result, StakeholderScore):
            raise ValueError("A stakeholder score is required.")
        _identifier(self.result.run_id)
        if not isinstance(self.created_at, datetime) or self.created_at.utcoffset() is None:
            raise ValueError("History timestamps must include a timezone.")

    @classmethod
    def create(cls, result: StakeholderScore) -> "SavedStakeholderAssessment":
        return cls(uuid4().hex, utc_now(), result)

    @property
    def run_id(self) -> str:
        return self.result.run_id

    def to_dict(self) -> dict:
        return {
            "schemaVersion": self.schema_version,
            "assessmentId": self.assessment_id,
            "runId": self.run_id,
            "createdAt": self.created_at.astimezone(timezone.utc).isoformat(),
            "definition": self.result.role.to_dict(),
            "result": self.result.to_dict(),
        }

    @classmethod
    def from_dict(cls, payload) -> "SavedStakeholderAssessment":
        _require_fields(payload, {
            "schemaVersion", "assessmentId", "runId", "createdAt", "definition", "result",
        })
        assessment = cls(
            payload["assessmentId"], _timestamp(payload["createdAt"]),
            StakeholderScore.from_dict(payload["result"]), payload["schemaVersion"],
        )
        if assessment.run_id != payload["runId"] or assessment.result.role.to_dict() != payload["definition"]:
            raise ValueError("Assessment snapshot does not match its result.")
        return assessment
