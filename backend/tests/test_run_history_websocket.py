"""Integration with the simulation WebSocket's actual terminal paths."""

import asyncio
import unittest
from importlib.util import find_spec
from unittest.mock import patch


@unittest.skipUnless(find_spec("mesa"), "Mesa is required for run history WebSocket integration")
class RunHistoryWebSocketTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        from backend.digital_sim.controller.v1 import digital_sim_api
        from backend.tests.test_simulation_score_config_integration import QueueSocket
        from backend.tests.test_simulation_indicator_integration import parameters

        self.parameters = parameters
        self.saved = {}
        self.socket = QueueSocket()

        def persist(owner, run):
            key = (owner, run.run_id)
            if key in self.saved:
                raise AssertionError("Run saved twice")
            self.saved[key] = run

        owner_patch = patch.object(digital_sim_api, "websocket_owner", return_value="code_1")
        persist_patch = patch("backend.digital_sim.service.run_recorder._persist", side_effect=persist)
        owner_patch.start()
        persist_patch.start()
        self.addCleanup(owner_patch.stop)
        self.addCleanup(persist_patch.stop)
        self.task = asyncio.create_task(digital_sim_api.websocket_simulation_endpoint(self.socket))
        self.addAsyncCleanup(self.disconnect)

    async def disconnect(self):
        if not self.task.done():
            await self.socket.incoming.put(None)
        await asyncio.wait_for(self.task, timeout=5)

    async def start(self, demo=True):
        await self.socket.send("start", parameters=self.parameters(demo=demo))
        return await self.socket.receive("simulation_started")

    async def test_manual_stop_pause_new_run_and_disconnect(self):
        await self.start()
        await self.socket.receive("simulation_update")
        await self.socket.send("pause")
        await self.socket.receive("simulation_paused")
        self.assertEqual(self.saved, {})
        await self.socket.send("resume")
        await self.socket.receive("simulation_resumed")
        await self.socket.send("stop")
        stopped = (await self.socket.receive("simulation_stopped"))["result"]
        first = self.saved[("code_1", stopped["runStorage"]["runId"])]
        self.assertEqual(first.status, "stopped")
        self.assertEqual(stopped["runStorage"]["status"], "saved")
        await self.socket.send("get_indicators")
        indicators = (await self.socket.receive("get_indicators"))["data"]
        self.assertEqual(indicators, first.indicators.to_dict())
        await self.start()
        await self.socket.receive("simulation_update")
        await self.disconnect()
        self.assertEqual(len(self.saved), 2)
        self.assertEqual({run.status for run in self.saved.values()}, {"stopped", "disconnected"})

    async def test_natural_completion_and_deadlock(self):
        from backend.digital_sim.domain.car_model import CarModel

        for complete, command, status in (
            (True, "simulation_ended", "completed"),
            (False, "simulation_deadlocked", "deadlocked"),
        ):
            with self.subTest(status=status), patch.object(
                CarModel, "is_simulation_complete", return_value=complete,
            ), patch.object(CarModel, "is_deadlocked", return_value=not complete):
                await self.start(demo=False)
                result = (await self.socket.receive(command))["result"]
                run = self.saved[("code_1", result["runStorage"]["runId"])]
                self.assertEqual(run.status, status)
                self.assertIn("trip_scores", result)
        self.assertEqual(len(self.saved), 2)

    async def test_replacing_active_run_preserves_both_snapshots(self):
        await self.start()
        await self.socket.receive("simulation_update")
        await self.start()
        await self.socket.receive("simulation_update")
        self.assertEqual([run.status for run in self.saved.values()], ["replaced"])
        await self.disconnect()
        self.assertEqual({run.status for run in self.saved.values()}, {"replaced", "disconnected"})
