"""Capture a terminal IndicatorSet without coupling scoring to persistence."""

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime

from backend.core.error_logging import log_unexpected_error
from backend.score.stakeholder.run_history import SavedSimulationRun, utc_now


logger = logging.getLogger(__name__)


def _persist(owner, run):
    # The legacy simulator can run without opening a database connection.
    from backend.data.repositories.run_history_repo import persist_run

    persist_run(owner, run)


@dataclass
class RunRecorder:
    owner: str | None
    scenario: str
    demo_mode: bool
    started_at: datetime = field(default_factory=utc_now)
    _snapshot: SavedSimulationRun | None = field(default=None, init=False)
    _task: asyncio.Task | None = field(default=None, init=False)
    _status: str | None = field(default=None, init=False)

    async def finish(self, service, status: str) -> dict:
        if self.owner is None:
            return {"status": "not_authorized"}

        # The first terminal event fixes the status and measurements. Retrying
        # storage cannot replace a completed run with a later stop/disconnect.
        if self._status is None:
            self._status = status
        try:
            if self._snapshot is None:
                self._snapshot = SavedSimulationRun(
                    indicators=service.get_current_indicators(),
                    scenario=self.scenario,
                    started_at=self.started_at,
                    ended_at=utc_now(),
                    status=self._status,
                    demo_mode=self.demo_mode,
                )
            if self._task is None or (
                self._task.done() and not self._task.result()
            ):
                self._task = asyncio.create_task(self._save())
            # A stop/restart may cancel the loop awaiting storage. Never cancel
            # the database operation or collect a second snapshot in that case.
            saved = await asyncio.shield(self._task)
            return {"status": "saved" if saved else "error", "runId": self._snapshot.run_id}
        except Exception as error:
            log_unexpected_error(logger, "Simulation history capture failed", error)
            return {"status": "error"}

    async def _save(self) -> bool:
        try:
            await asyncio.to_thread(_persist, self.owner, self._snapshot)
            return True
        except Exception as error:
            log_unexpected_error(logger, "Simulation history storage failed", error)
            return False
