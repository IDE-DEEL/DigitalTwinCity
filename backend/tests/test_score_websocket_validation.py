import asyncio
import unittest
from unittest.mock import patch

from backend.digital_sim.controller.v1 import digital_sim_api
from backend.tests.test_error_logging import FakeSocket
from backend.tests.test_score_config_validator import DEFAULT_WEIGHTS, valid_start_payload


class ScoreWebSocketValidationTests(unittest.IsolatedAsyncioTestCase):
    async def test_invalid_score_weights_are_rejected_before_start(self):
        parameters = valid_start_payload()
        parameters["scoreConfig"] = {"weights": dict.fromkeys(DEFAULT_WEIGHTS, 0)}
        socket = FakeSocket()
        await socket.commands.put({"command": "start", "parameters": parameters})
        await socket.commands.put(None)
        with patch.object(digital_sim_api.SimulationService, "start_simulation") as start:
            await asyncio.wait_for(digital_sim_api.websocket_simulation_endpoint(socket), timeout=2)
            start.assert_not_called()
        response = await socket.receive("error")
        self.assertEqual(response["result"]["type"], "validation_error")
        self.assertEqual(response["result"]["request"], "start")
        self.assertIn("Invalid score settings", response["result"]["message"])
