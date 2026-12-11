"""Integration checks for advanced score settings across the simulation API."""
import asyncio
import unittest
from pathlib import Path
import re
from unittest.mock import patch

from backend.digital_sim.controller.v1 import digital_sim_api
from backend.digital_sim.controller.v1.score_config_validator import ScoreConfigPayload
from backend.digital_sim.service.simulation_service import SimulationService
from backend.tests.test_simulation_pause_resume import FakeSocket
from backend.tests.test_simulation_score_config import model, SERVICE
from backend.tests.test_score_config_validator import valid_start_payload


def advanced(**changes):
    return {**ScoreConfigPayload().advanced.model_dump(), **changes}


class AdvancedScoreIntegrationTests(unittest.IsolatedAsyncioTestCase):
    async def test_invalid_advanced_rejected_before_start(self):
        for settings in (advanced(co2EmissionDivisor=0), advanced(profitWeight=0.9), {}, None):
            with self.subTest(settings=settings):
                socket = FakeSocket()
                payload = valid_start_payload()
                payload['scoreConfig'] = {'advanced': settings}
                await socket.commands.put({'command': 'start', 'parameters': payload})
                await socket.commands.put(None)
                with patch.object(digital_sim_api.SimulationService, 'start_simulation') as start:
                    await asyncio.wait_for(digital_sim_api.websocket_simulation_endpoint(socket), 2)
                    start.assert_not_called()
                result = (await socket.receive('error'))['result']
                self.assertEqual(result['type'], 'validation_error')
                self.assertEqual(result['request'], 'start')
                self.assertIn('Invalid advanced score settings', result['message'])

    async def test_websocket_start_pause_resume_stop_and_restart(self):
        socket = FakeSocket()
        service = SimulationService()
        async def idle_loop(*args):
            await asyncio.Event().wait()
        async def stats():
            await socket.commands.put({'command': 'get_stats'})
            return (await socket.receive('get_stats'))['data']['trip_scores']
        with patch.object(digital_sim_api, 'SimulationService', return_value=service), \
             patch.object(digital_sim_api, '_run_simulation_loop', side_effect=idle_loop), \
             patch(SERVICE + '.CarModel', side_effect=lambda **kwargs: model()), \
             patch(SERVICE + '.get_simulation_statistics', return_value=None):
            endpoint = asyncio.create_task(digital_sim_api.websocket_simulation_endpoint(socket))
            try:
                payload = valid_start_payload()
                payload['scoreConfig'] = {'advanced': advanced(wrongWayPenalty=0, maxIdleTimePenalty=0)}
                await socket.commands.put({'command': 'start', 'parameters': payload})
                await socket.receive('simulation_started')
                custom = await stats()
                self.assertEqual(custom['safety'], 100)
                for command, response in [('pause', 'simulation_paused'), ('resume', 'simulation_resumed')]:
                    await socket.commands.put({'command': command})
                    await socket.receive(response)
                    self.assertEqual(await stats(), custom)
                await socket.commands.put({'command': 'stop'})
                self.assertEqual((await socket.receive('simulation_stopped'))['result']['trip_scores'], custom)
                await socket.commands.put({'command': 'start', 'parameters': valid_start_payload()})
                await socket.receive('simulation_started')
                baseline = await stats()
                self.assertLess(baseline['safety'], custom['safety'])
                for category in ('environment', 'economic', 'social', 'energy', 'maintenance'):
                    self.assertEqual(baseline[category], custom[category])
            finally:
                await socket.commands.put(None)
                await asyncio.wait_for(endpoint, 2)

    def test_independent_services_and_input_mutation(self):
        first, second = SimulationService(), SimulationService()
        payload = {'scoreConfig': {'advanced': advanced(co2EmissionDivisor=1)}}
        with patch(SERVICE + '.CarModel', side_effect=lambda **kwargs: model()), \
             patch(SERVICE + '.get_simulation_statistics', return_value=None):
            first.start_simulation(payload)
            second.start_simulation({})
            before = first.get_current_statistics()['trip_scores']
            self.assertLess(before['environment'], second.get_current_statistics()['trip_scores']['environment'])
            payload['scoreConfig']['advanced']['co2EmissionDivisor'] = 100
            self.assertEqual(first.get_current_statistics()['trip_scores'], before)
            self.assertIsNot(first._score_advanced, second._score_advanced)
            first.dispose()
            second.dispose()

    def test_frontend_defaults_match_backend(self):
        source = (Path(__file__).resolve().parents[2] / 'frontend/src/constants/scoreConfig.js').read_text(encoding='utf-8')
        for name, expected in [('DEFAULT_SCORE_WEIGHTS', ScoreConfigPayload().weights.model_dump()),
                               ('DEFAULT_SCORE_ADVANCED', advanced())]:
            with self.subTest(name=name):
                block = re.search(rf'export const {name}\s*=\s*Object\.freeze\(\{{([^}}]+)\}}\)', source)
                self.assertIsNotNone(block)
                actual = {key: float(value) for key, value in re.findall(r'(\w+)\s*:\s*([\d.]+)', block.group(1))}
                self.assertEqual(actual, expected)
