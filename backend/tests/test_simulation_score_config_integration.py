"""Integration tests for the simulation WebSocket score configuration contract."""

import asyncio
import csv
import io
import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import pandas as pd
from fastapi import WebSocketDisconnect

from backend.digital_sim.controller.v1 import digital_sim_api
from backend.digital_sim.controller.v1.score_config_validator import ScoreConfigPayload


def start_parameters(config=None):
    parameters = {
        "carTargetSpeed": 50,
        "simulationSpeed": 1,
        "cars": [{
            "id": 1, "maxPackages": 5, "routeName": "test-route",
            "routeWaypoints": [{"x": 1, "y": 1}, {"x": 2, "y": 1}],
        }],
        "scenario": {"name": "integration", "houses": [{"roadCoords": []}]},
        "housesOnRoutes": {"test-route": ["house-1"]},
        "mapRows": 7,
    }
    if config is not None:
        parameters["scoreConfig"] = config
    return parameters


class DeterministicCarModel:
    """Replace only the physical simulation; reporting and scoring remain real."""

    def __init__(self, **kwargs):
        self.steps = 0
        self.demo_mode = kwargs["demo_mode"]
        self.car_target_speed = 0.5
        self.agents = [SimpleNamespace(
            id=1, distance_travelled_km=2.0, packages_delivered=4,
            time_driving_seconds=20.0, time_idle_seconds=60.0,
            initial_state_of_charge=100.0, state_of_charge=90.0,
            went_out_of_lane=True,
        )]
        self.datacollector = SimpleNamespace(
            get_agent_vars_dataframe=self.agent_data,
            get_model_vars_dataframe=self.model_data,
        )
        self.final_status = None

    def step(self):
        self.steps += 1

    def is_simulation_complete(self):
        return self.final_status == "simulation_ended"

    def is_deadlocked(self):
        return self.final_status == "simulation_deadlocked"

    def get_simulation_state(self):
        return {"step": self.steps, "agents": [], "houses": []}

    def get_total_packages_undelivered(self):
        return 0

    def agent_data(self):
        return pd.DataFrame(
            {"distance_travelled": [2.0] * self.steps},
            index=pd.MultiIndex.from_tuples(
                [(step, 1) for step in range(self.steps)], names=["Step", "AgentID"]
            ),
        )

    def model_data(self):
        return pd.DataFrame({"total_packages_undelivered": [0] * self.steps})


class QueueSocket:
    """Model the WebSocket JSON boundary with bounded receive times."""

    def __init__(self):
        self.incoming = asyncio.Queue()
        self.outgoing = asyncio.Queue()

    async def accept(self):
        pass

    async def receive_json(self):
        message = await self.incoming.get()
        if message is None:
            raise WebSocketDisconnect()
        return json.loads(json.dumps(message))

    async def send_json(self, message):
        await self.outgoing.put(json.loads(json.dumps(message)))

    async def send(self, command, **kwargs):
        await self.incoming.put({"command": command, **kwargs})

    async def receive(self, command):
        async with asyncio.timeout(3):
            while True:
                message = await self.outgoing.get()
                if message["command"] == command:
                    return message
                if message["command"] == "error":
                    raise AssertionError(f"Unexpected WebSocket error: {message}")
                if message["command"] != "simulation_update":
                    raise AssertionError(f"Expected {command}, received {message['command']}")


class SimulationScoreConfigIntegrationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.models = []

        def build_model(**kwargs):
            model = DeterministicCarModel(**kwargs)
            self.models.append(model)
            return model

        model_patch = patch(
            "backend.digital_sim.service.simulation_service.CarModel",
            side_effect=build_model,
        )
        model_patch.start()
        self.addCleanup(model_patch.stop)
        self.socket = QueueSocket()
        self.endpoint = asyncio.create_task(
            digital_sim_api.websocket_simulation_endpoint(self.socket)
        )
        self.addAsyncCleanup(self.close_endpoint)

    async def close_endpoint(self):
        await self.socket.incoming.put(None)
        await asyncio.wait_for(self.endpoint, timeout=3)

    async def start(self, config=None):
        await self.socket.send("start", parameters=start_parameters(config))
        message = await self.socket.receive("simulation_started")
        return message["result"]["score_config"]

    async def get_stats(self):
        await self.socket.send("get_stats")
        message = await self.socket.receive("get_stats")
        self.assertEqual(message["status"], "success")
        return message["data"]

    async def export_rows(self):
        await self.socket.send("export_data")
        message = await self.socket.receive("export_data")
        self.assertEqual(message["status"], "success")
        return list(csv.DictReader(io.StringIO(message["data"])))

    def assert_export_matches(self, rows, expected):
        self.assertTrue(rows)
        for row in rows:
            for group, prefix in (
                ("weights", "score_weight"),
                ("advanced", "score_advanced"),
                ("fixed", "score_fixed"),
            ):
                for name, value in expected[group].items():
                    self.assertEqual(float(row[f"{prefix}_{name}"]), value)

    async def test_custom_run_pause_resume_stop_export_and_next_default_run(self):
        config = ScoreConfigPayload().model_dump()
        config["weights"].update(environment=0.0, safety=20.0)
        config["advanced"]["wrongWayPenalty"] = 70.0
        first = await self.start(config)
        self.assertEqual(first["weights"], config["weights"])
        self.assertEqual(first["advanced"], config["advanced"])
        update = (await self.socket.receive("simulation_update"))["result"]
        self.assertEqual(update["score_config"], first)

        await self.socket.send("pause")
        await self.socket.receive("simulation_paused")
        paused = await self.get_stats()
        self.assertEqual(paused["score_config"], first)
        await self.socket.send("resume")
        await self.socket.receive("simulation_resumed")
        await self.socket.receive("simulation_update")

        await self.socket.send("stop")
        stopped = (await self.socket.receive("simulation_stopped"))["result"]
        self.assertEqual(stopped["score_config"], first)
        self.assertEqual((await self.get_stats())["trip_scores"], stopped["trip_scores"])
        first_export = await self.export_rows()
        self.assert_export_matches(first_export, first)

        second = await self.start()
        defaults = ScoreConfigPayload().model_dump()
        self.assertEqual(second["weights"], defaults["weights"])
        self.assertEqual(second["advanced"], defaults["advanced"])
        second_update = (await self.socket.receive("simulation_update"))["result"]
        self.assertEqual(second_update["score_config"], second)
        self.assertNotEqual(second_update["trip_scores"], stopped["trip_scores"])
        await self.socket.send("stop")
        await self.socket.receive("simulation_stopped")
        self.assert_export_matches(await self.export_rows(), second)
        self.assert_export_matches(first_export, first)

    async def test_natural_completion_and_deadlock_keep_the_run_configuration(self):
        for command in ("simulation_ended", "simulation_deadlocked"):
            with self.subTest(command=command):
                config = ScoreConfigPayload().model_dump()
                config["advanced"]["idleTimeReferenceSec"] = 30.0
                expected = await self.start(config)
                self.models[-1].final_status = command
                result = (await self.socket.receive(command))["result"]
                self.assertEqual(result["score_config"], expected)
                self.assertEqual((await self.get_stats())["score_config"], expected)
                self.assert_export_matches(await self.export_rows(), expected)


if __name__ == "__main__":
    unittest.main()
