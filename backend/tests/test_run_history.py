"""Domain, snapshot, reassessment, and terminal-capture regression tests."""

import asyncio
import copy
import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

from backend.digital_sim.service.run_recorder import RunRecorder
from backend.score.stakeholder.definitions import CriterionFormula, StakeholderRole
from backend.score.stakeholder.models import IndicatorSet
from backend.score.stakeholder.run_history import SavedSimulationRun, SavedStakeholderAssessment
from backend.score.stakeholder.stakeholder_calculator import StakeholderCalculationError
from backend.services.run_history_service import RunHistoryService


def run_snapshot(status="completed", *, fleet=None):
    now = datetime.now(timezone.utc)
    return SavedSimulationRun(
        IndicatorSet(uuid4().hex, "simulation", fleet={"km_total": 5} if fleet is None else fleet,
                     cars={"1": {"km_total": 2}}),
        "Scenario 1", now - timedelta(seconds=15), now, status,
    )


def definition(formula="scale(km_total, 20, 0)", name="Mobility"):
    return StakeholderRole(name, [
        CriterionFormula("road_safety", formula, 3, "The learner explains this formula and its bounds."),
    ]).to_dict()


class MemoryRepository:
    """A serialization boundary for service tests without a live database."""

    def __init__(self):
        self.runs = {}
        self.assessments = {}

    def save_run(self, owner, run):
        self.runs.setdefault((owner, run.run_id), run.to_dict())

    def get_run(self, owner, run_id):
        payload = self.runs.get((owner, run_id))
        return SavedSimulationRun.from_dict(copy.deepcopy(payload)) if payload else None

    def list_runs(self, owner):
        return [SavedSimulationRun.from_dict(copy.deepcopy(payload))
                for (principal, _), payload in self.runs.items() if owner == principal]

    def list_assessments(self, owner, run_id):
        return [SavedStakeholderAssessment.from_dict(copy.deepcopy(item))
                for item in self.assessments.get((owner, run_id), [])]

    def append_assessment(self, owner, assessment):
        if not self.get_run(owner, assessment.run_id):
            raise LookupError("Not found")
        self.assessments.setdefault((owner, assessment.run_id), []).append(assessment.to_dict())


class RunHistoryTests(unittest.TestCase):
    def setUp(self):
        self.run = run_snapshot()
        self.repo = MemoryRepository()
        self.repo.save_run("code_1", self.run)
        self.service = RunHistoryService(self.repo)

    def test_roundtrip_preserves_all_measurements_and_versions(self):
        payload = self.run.to_dict()
        self.assertEqual(SavedSimulationRun.from_dict(payload), self.run)
        self.assertEqual(payload["schemaVersion"], 1)
        self.assertEqual(payload["indicatorSet"]["schemaVersion"], 1)
        self.assertIsNone(payload["indicatorSet"]["fleet"]["km_residential"])
        payload["indicatorSet"]["fleet"]["km_total"] = 100
        self.assertEqual(self.run.indicators.fleet["km_total"], 5)

    def test_unique_run_ids_and_explicit_terminal_status(self):
        for status in ("completed", "stopped", "deadlocked", "disconnected", "replaced", "failed"):
            other = run_snapshot(status)
            self.assertNotEqual(other.run_id, self.run.run_id)
            self.assertEqual(SavedSimulationRun.from_dict(other.to_dict()).status, status)
        with self.assertRaises(ValueError):
            run_snapshot("running")

    def test_invalid_run_version_id_and_dates_rejected(self):
        for field, value in (("schemaVersion", 2), ("runId", uuid4().hex),
                             ("endedAt", "2000-01-01T00:00:00+00:00"),
                             ("startedAt", "2026-01-01T00:00:00")):
            with self.subTest(field=field):
                payload = self.run.to_dict()
                payload[field] = value
                with self.assertRaises(ValueError):
                    SavedSimulationRun.from_dict(payload)

    def test_reassessment_is_append_only_and_deterministic(self):
        original = self.run.to_dict()
        role = definition()
        first = self.service.reassess("code_1", self.run.run_id, role)
        same = self.service.reassess("code_1", self.run.run_id, role)
        self.assertNotEqual(first["assessmentId"], same["assessmentId"])
        self.assertEqual(first["result"], same["result"])
        self.assertEqual(first["result"]["total"], 75)
        role["criteria"][0]["formula"] = "scale(km_total, 10, 0)"
        second = self.service.reassess("code_1", self.run.run_id, role)
        third = self.service.reassess("code_1", self.run.run_id, definition("100", "Energy"))
        self.assertEqual(second["result"]["total"], 50)
        self.assertEqual(third["result"]["total"], 100)
        details = self.service.get_run("code_1", self.run.run_id)
        self.assertEqual(details["assessments"], [first, same, second, third])
        self.assertEqual({key: details[key] for key in original}, original)
        self.assertEqual(first["definition"]["criteria"][0]["formula"], "scale(km_total, 20, 0)")
        self.assertEqual(first["result"]["criteria"][0]["indicatorValues"], {"km_total": 5})
        self.assertEqual(SavedStakeholderAssessment.from_dict(first).to_dict(), first)

    def test_invalid_or_missing_data_does_not_save_a_score(self):
        for role in (definition("km_residential"), definition("10 / 0"), definition("unknown")):
            with self.subTest(role=role):
                with self.assertRaises(StakeholderCalculationError):
                    self.service.reassess("code_1", self.run.run_id, role)
        role = definition()
        role["criteria"][0]["weight"] = -1
        with self.assertRaises(ValueError):
            self.service.reassess("code_1", self.run.run_id, role)
        self.assertEqual(self.service.get_run("code_1", self.run.run_id)["assessments"], [])
        self.assertEqual(self.repo.get_run("code_1", self.run.run_id), self.run)

    def test_other_owner_cannot_list_view_or_score_run(self):
        self.assertEqual(self.service.list_runs("code_2"), [])
        self.assertEqual(self.service.list_runs("code_1"), [self.run.summary()])
        with self.assertRaises(LookupError):
            self.service.get_run("code_2", self.run.run_id)
        with self.assertRaises(LookupError):
            self.service.reassess("code_2", self.run.run_id, definition())

    def test_assessment_rejects_different_snapshot_or_run(self):
        assessment = self.service.reassess("code_1", self.run.run_id, definition())
        for field, value in (("runId", uuid4().hex), ("definition", definition("0")), ("schemaVersion", 2)):
            payload = {**assessment, field: value}
            with self.assertRaises(ValueError):
                SavedStakeholderAssessment.from_dict(payload)


class RunRecorderTests(unittest.IsolatedAsyncioTestCase):
    async def test_terminal_capture_is_once_and_immutable(self):
        source = run_snapshot().indicators
        service = SimpleNamespace(get_current_indicators=lambda: source)
        recorder = RunRecorder("code_1", "Scenario 1", False)
        with patch("backend.digital_sim.service.run_recorder._persist") as persist:
            result = await recorder.finish(service, "completed")
            service.get_current_indicators = lambda: self.fail("Snapshot was collected again")
            self.assertEqual(await recorder.finish(service, "stopped"), result)
        persist.assert_called_once()
        owner, saved = persist.call_args.args
        self.assertEqual(owner, "code_1")
        self.assertEqual(saved.indicators, source)
        self.assertEqual(saved.status, "completed")

    async def test_retry_uses_the_same_ended_snapshot(self):
        source = run_snapshot().indicators
        service = SimpleNamespace(get_current_indicators=lambda: source)
        recorder = RunRecorder("code_1", "Scenario 1", False)
        with patch("backend.digital_sim.service.run_recorder._persist",
                   side_effect=[RuntimeError("database down"), None]) as persist:
            with self.assertLogs("backend.digital_sim.service.run_recorder", level="ERROR"):
                self.assertEqual((await recorder.finish(service, "deadlocked"))["status"], "error")
            self.assertEqual((await recorder.finish(service, "disconnected"))["status"], "saved")
        self.assertIs(persist.call_args_list[0].args[1], persist.call_args_list[1].args[1])
        self.assertEqual(persist.call_args.args[1].status, "deadlocked")

    async def test_cancellation_does_not_cancel_storage_or_change_status(self):
        service = SimpleNamespace(get_current_indicators=lambda: run_snapshot().indicators)
        recorder = RunRecorder("code_1", "Scenario 1", False)
        started = asyncio.Event()
        release = asyncio.Event()

        async def pending_save():
            started.set()
            await release.wait()
            return True

        with patch.object(recorder, "_save", side_effect=pending_save) as save:
            capture = asyncio.create_task(recorder.finish(service, "completed"))
            await started.wait()
            capture.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await capture
            release.set()
            self.assertEqual((await recorder.finish(service, "stopped"))["status"], "saved")
        save.assert_awaited_once()
        self.assertEqual(recorder._snapshot.status, "completed")

    async def test_anonymous_legacy_run_is_not_saved(self):
        recorder = RunRecorder(None, "Scenario 1", False)
        with patch("backend.digital_sim.service.run_recorder._persist") as persist:
            self.assertEqual(await recorder.finish(None, "stopped"), {"status": "not_authorized"})
        persist.assert_not_called()
