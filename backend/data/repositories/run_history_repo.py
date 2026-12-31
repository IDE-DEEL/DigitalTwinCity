"""Owner-scoped, append-only database access for simulation history."""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.domain.run_history import SimulationRunRecord, StakeholderAssessmentRecord
from backend.score.stakeholder.run_history import SavedSimulationRun, SavedStakeholderAssessment


class RunHistoryRepository:
    def __init__(self, db: Session):
        self.db = db

    def _runs(self, owner):
        return select(SimulationRunRecord).where(SimulationRunRecord.owner == owner)

    def save_run(self, owner: str, run: SavedSimulationRun) -> None:
        snapshot = run.to_dict()
        self.db.add(SimulationRunRecord(
            run_id=run.run_id, owner=owner, ended_at=snapshot["endedAt"], snapshot=snapshot,
        ))
        try:
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            # A terminal event may be retried after an ambiguous commit.
            # Only the identical snapshot owned by the same principal is idempotent.
            existing = self.get_run(owner, run.run_id)
            if existing is None or existing.to_dict() != snapshot:
                raise

    def list_runs(self, owner: str) -> list[SavedSimulationRun]:
        records = self.db.scalars(self._runs(owner).order_by(
            SimulationRunRecord.ended_at.desc(), SimulationRunRecord.run_id,
        ))
        return [SavedSimulationRun.from_dict(record.snapshot) for record in records]

    def get_run(self, owner: str, run_id: str) -> SavedSimulationRun | None:
        record = self.db.scalar(self._runs(owner).where(SimulationRunRecord.run_id == run_id))
        return SavedSimulationRun.from_dict(record.snapshot) if record is not None else None

    def list_assessments(self, owner: str, run_id: str) -> list[SavedStakeholderAssessment]:
        records = self.db.scalars(
            select(StakeholderAssessmentRecord).join(SimulationRunRecord)
            .where(SimulationRunRecord.owner == owner, SimulationRunRecord.run_id == run_id)
            .order_by(StakeholderAssessmentRecord.created_at.desc(),
                      StakeholderAssessmentRecord.assessment_id)
        )
        return [SavedStakeholderAssessment.from_dict(record.snapshot) for record in records]

    def append_assessment(self, owner: str, assessment: SavedStakeholderAssessment) -> None:
        # Authorize against the owning run, never against a client-supplied owner.
        if self.get_run(owner, assessment.run_id) is None:
            raise LookupError("Simulation run not found.")
        snapshot = assessment.to_dict()
        self.db.add(StakeholderAssessmentRecord(
            assessment_id=assessment.assessment_id, run_id=assessment.run_id,
            created_at=snapshot["createdAt"], snapshot=snapshot,
        ))
        self.db.commit()


def persist_run(owner: str, run: SavedSimulationRun) -> None:
    """Use a separate session for a completed WebSocket run."""
    from backend.data.db.database import SessionLocal

    with SessionLocal() as db:
        RunHistoryRepository(db).save_run(owner, run)
