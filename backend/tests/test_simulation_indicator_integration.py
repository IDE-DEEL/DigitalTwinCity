"""Lifecycle and WebSocket contract for on-demand simulation indicators."""

import asyncio
import unittest
from importlib.util import find_spec
from unittest.mock import patch

from backend.score.config import TRIP
from backend.score.stakeholder.models import IndicatorSet
from backend.tests.test_spatial_indicator_source import board


def parameters(*, demo=True, layout=True):
    points = [{"x": 0.8, "y": 0.5}, {"x": 4.5, "y": 0.5}]
    result = {
        "carTargetSpeed": 100,
        "simulationSpeed": 1,
        "cars": [{
            "id": 1, "maxPackages": 1, "routeName": "route",
            "routeWaypoints": points,
        }],
        "scenario": {"name": "indicator-test", "houses": [{
            "houseInstanceId": "home-1", "expectedPackages": 0,
            "roadCoords": [{"x": 1, "y": 0}, {"x": 2, "y": 0},
                           {"x": 2, "y": 1}, {"x": 1, "y": 1}],
        }]},
        "housesOnRoutes": {"route": ["home-1"]},
        "mapRows": 7,
        "demoMode": demo,
        "demoRoutes": [{"carId": 1, "routeName": "route",
                        "routeWaypoints": points}] if demo else [],
    }
    if layout:
        result["boardTiles"] = [{
            "variant": tile.variant, "type": tile.type, "x": tile.x, "y": tile.y,
            "rotation": tile.rotation, "connections": list(tile.connections),
            "houseIds": list(tile.house_ids),
        } for tile in board().tiles]
    return result


@unittest.skipUnless(find_spec("mesa"), "Mesa is required for simulation lifecycle tests")
class SimulationIndicatorLifecycleTests(unittest.TestCase):
    def setUp(self):
        from backend.digital_sim.service.simulation_service import SimulationService

        self.service = SimulationService()
        self.addCleanup(self.service.dispose)

    def test_run_id_tariffs_pause_stop_and_new_run(self):
        self.assertIsNone(self.service.get_current_indicators())
        with patch.object(TRIP, "cost_per_km", 2):
            self.service.start_simulation(parameters())
        before = self.service.get_current_indicators()
        self.assertEqual(before.fleet["km_total"], 0)
        self.assertEqual(before.fleet["passes_school_tiles"], 0)
        self.assertEqual(before.fleet["max_cars_same_tile"], 1)

        # The run-owned tariff survives unrelated default configuration changes.
        with patch.object(TRIP, "cost_per_km", 10):
            for _ in range(3):
                self.service.execute_step()
            after = self.service.get_current_indicators()
        self.assertEqual(after.run_id, before.run_id)
        self.assertAlmostEqual(after.fleet["km_total"], 0.021)
        self.assertAlmostEqual(after.fleet["km_residential"], 0.001)
        self.assertEqual(after.fleet["passes_school_tiles"], 1)
        self.assertAlmostEqual(after.fleet["cost_eur"], 0.042)
        self.assertEqual(after.cars["1"]["passes_per_house"], 2)

        self.service.is_paused = True
        self.assertEqual(self.service.execute_step(), {"status": "simulation_paused"})
        self.assertEqual(self.service.get_current_indicators(), after)
        self.service.is_paused = False
        self.service.execute_step()
        resumed = self.service.get_current_indicators()
        self.assertGreater(resumed.fleet["km_total"], after.fleet["km_total"])
        self.assertEqual(resumed.run_id, before.run_id)

        self.service.stop_simulation()
        self.assertEqual(self.service.get_current_indicators(), resumed)
        self.assertEqual(self.service.execute_step(), {"status": "simulation_not_running"})
        self.assertEqual(self.service.get_current_indicators(), resumed)
        self.service.start_simulation(parameters())
        fresh = self.service.get_current_indicators()
        self.assertNotEqual(fresh.run_id, before.run_id)
        self.assertEqual(fresh.fleet["km_total"], 0)
        self.assertEqual(fresh.fleet["passes_school_tiles"], 0)
        self.assertEqual(fresh.fleet["lane_departures_school_zone"], 0)
        self.assertEqual(before.fleet["km_total"], 0)
        self.assertEqual(after.fleet["passes_school_tiles"], 1)
        self.service.dispose()
        self.assertIsNone(self.service.get_current_indicators())

    def test_invalid_start_does_not_replace_existing_measurement_source(self):
        self.service.start_simulation(parameters())
        before = self.service.get_current_indicators()
        invalid = parameters()
        invalid["boardTiles"][0]["x"] = 20
        with self.assertRaises(ValueError):
            self.service.start_simulation(invalid)
        self.assertEqual(self.service.get_current_indicators(), before)

    def test_legacy_client_and_reading_without_scoring(self):
        self.service.start_simulation(parameters(layout=False))
        with patch(
            "backend.digital_sim.service.simulation_service.calculate_simulation_scores",
            side_effect=AssertionError("Indicator reads must not invoke legacy scoring"),
        ):
            first = self.service.get_current_indicators()
            self.assertEqual(first, self.service.get_current_indicators())
        self.assertEqual(first.fleet["km_total"], 0)
        self.assertIsNone(first.fleet["km_residential"])
        self.assertIsNone(first.fleet["max_cars_same_tile"])
        self.assertEqual(dict(first.zones), {})
        self.assertEqual(set(self.service.get_current_statistics()),
                         {"simulation_stats", "trip_scores", "score_config"})

    def test_completed_and_deadlocked_runs_keep_their_indicator_snapshot(self):
        for completed, expected in ((True, "simulation_completed"),
                                    (False, "simulation_deadlocked")):
            with self.subTest(status=expected):
                self.service.start_simulation(parameters(demo=False))
                run_id = self.service.get_current_indicators().run_id
                with patch.object(self.service.model, "is_simulation_complete",
                                  return_value=completed), patch.object(
                    self.service.model, "is_deadlocked", return_value=not completed,
                ):
                    self.assertEqual(self.service.execute_step()["status"], expected)
                self.assertFalse(self.service.is_running)
                ended = self.service.get_current_indicators()
                self.assertEqual(ended.run_id, run_id)
                self.assertEqual(self.service.execute_step(),
                                 {"status": "simulation_not_running"})
                self.assertEqual(self.service.get_current_indicators(), ended)


@unittest.skipUnless(find_spec("mesa"), "Mesa is required for WebSocket integration")
class SimulationIndicatorWebSocketTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        from backend.digital_sim.controller.v1 import digital_sim_api
        from backend.tests.test_simulation_score_config_integration import QueueSocket

        self.socket = QueueSocket()
        self.endpoint = asyncio.create_task(
            digital_sim_api.websocket_simulation_endpoint(self.socket)
        )
        self.addAsyncCleanup(self.close_endpoint)

    async def close_endpoint(self):
        await self.socket.incoming.put(None)
        await asyncio.wait_for(self.endpoint, timeout=3)

    async def get_indicators(self):
        await self.socket.send("get_indicators")
        message = await self.socket.receive("get_indicators")
        self.assertEqual(message["status"], "success")
        return IndicatorSet.from_dict(message["data"])

    async def test_on_demand_contract_across_pause_stop_and_restart(self):
        await self.socket.send("get_indicators")
        message = await self.socket.receive("get_indicators")
        self.assertEqual(message["status"], "error")
        self.assertNotIn("data", message)

        await self.socket.send("start", parameters=parameters())
        started = await self.socket.receive("simulation_started")
        self.assertNotIn("indicator_set", started["result"])
        update = await self.socket.receive("simulation_update")
        self.assertNotIn("indicator_set", update["result"])

        await self.socket.send("pause")
        await self.socket.receive("simulation_paused")
        paused = await self.get_indicators()
        self.assertEqual(paused, await self.get_indicators())
        self.assertEqual(paused.source, "simulation")
        self.assertEqual(len(paused.fleet), 13)
        self.assertEqual(paused.fleet["max_cars_same_tile"], 1)
        self.assertIsNotNone(paused.fleet["km_residential"])

        await self.socket.send("get_stats")
        stats = await self.socket.receive("get_stats")
        self.assertEqual(set(stats["data"]), {"simulation_stats", "trip_scores", "score_config"})

        await self.socket.send("resume")
        await self.socket.receive("simulation_resumed")
        await self.socket.receive("simulation_update")
        await self.socket.send("stop")
        await self.socket.receive("simulation_stopped")
        ended = await self.get_indicators()
        self.assertEqual(ended.run_id, paused.run_id)
        self.assertGreater(ended.fleet["km_total"], paused.fleet["km_total"])
        self.assertEqual(ended, await self.get_indicators())

        await self.socket.send("start", parameters=parameters(layout=False))
        await self.socket.receive("simulation_started")
        again = await self.get_indicators()
        self.assertNotEqual(again.run_id, ended.run_id)
        self.assertIsNone(again.fleet["km_residential"])
        self.assertEqual(dict(again.zones), {})

    async def test_indicator_error_does_not_stop_existing_simulation(self):
        await self.socket.send("start", parameters=parameters())
        await self.socket.receive("simulation_started")
        with patch(
            "backend.digital_sim.service.simulation_service.SimulationService.get_current_indicators",
            side_effect=ValueError("invalid test measurement"),
        ):
            await self.socket.send("get_indicators")
            message = await self.socket.receive("get_indicators")
            self.assertEqual(message["status"], "error")
            self.assertNotIn("data", message)
        await self.socket.receive("simulation_update")
        self.assertIsNotNone((await self.get_indicators()).fleet["km_total"])


if __name__ == "__main__":
    unittest.main()
