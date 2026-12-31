"""Reassessment uses only committed measurements, never a live simulation."""

from backend.score.stakeholder.catalogue import CRITERION_CATALOGUE
from backend.score.stakeholder.definitions import StakeholderRole
from backend.score.stakeholder.run_history import SavedStakeholderAssessment
from backend.score.stakeholder.stakeholder_calculator import StakeholderCalculator


class RunHistoryService:
    def __init__(self, repository):
        self.repository = repository

    def _require_run(self, owner, run_id):
        run = self.repository.get_run(owner, run_id)
        if run is None:
            raise LookupError("Simulation run not found.")
        return run

    def list_runs(self, owner):
        return [run.summary() for run in self.repository.list_runs(owner)]

    def get_run(self, owner, run_id):
        run = self._require_run(owner, run_id)
        return {
            **run.to_dict(),
            "assessments": [
                assessment.to_dict()
                for assessment in self.repository.list_assessments(owner, run_id)
            ],
        }

    def reassess(self, owner, run_id, definition):
        run = self._require_run(owner, run_id)
        if isinstance(definition, dict) and isinstance(definition.get("criteria"), list):
            if len(definition["criteria"]) > len(CRITERION_CATALOGUE):
                raise ValueError("Too many criteria; select each catalogue criterion at most once.")
        role = StakeholderRole.from_dict(definition)
        result = StakeholderCalculator().calculate(role, run.indicators)
        assessment = SavedStakeholderAssessment.create(result)
        self.repository.append_assessment(owner, assessment)
        return assessment.to_dict()
