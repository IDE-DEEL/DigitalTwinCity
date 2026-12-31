"""Persist immutable history snapshots using the existing database metadata."""

from sqlalchemy import ForeignKey, Index, JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from backend.data.db.database import Base


class SimulationRunRecord(Base):
    __tablename__ = "simulation_runs"

    run_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    owner: Mapped[str] = mapped_column(String(64), nullable=False)
    ended_at: Mapped[str] = mapped_column(String(40), nullable=False)
    snapshot: Mapped[dict] = mapped_column(JSON, nullable=False)

    __table_args__ = (Index("ix_simulation_runs_owner_ended", "owner", "ended_at"),)


class StakeholderAssessmentRecord(Base):
    __tablename__ = "stakeholder_assessments"

    assessment_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    run_id: Mapped[str] = mapped_column(
        ForeignKey("simulation_runs.run_id"), nullable=False,
    )
    created_at: Mapped[str] = mapped_column(String(40), nullable=False)
    snapshot: Mapped[dict] = mapped_column(JSON, nullable=False)

    __table_args__ = (Index("ix_stakeholder_assessments_run_created", "run_id", "created_at"),)
