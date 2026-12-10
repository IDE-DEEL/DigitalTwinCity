"""Tests for per-run simulation score weights."""
import unittest
from dataclasses import asdict, replace
from types import SimpleNamespace
from unittest.mock import patch

from backend.score.config import WEIGHTS
from backend.digital_sim.service.simulation_scoring import calculate_simulation_scores
from backend.digital_sim.service.simulation_service import SimulationService

CATEGORIES = ('environment', 'economic', 'social', 'energy', 'safety', 'maintenance')
SERVICE = 'backend.digital_sim.service.simulation_service'


def model():
    return SimpleNamespace(agents=[SimpleNamespace(
        distance_travelled_km=3.0, packages_delivered=2,
        time_idle_seconds=15.0, initial_state_of_charge=100.0,
        state_of_charge=70.0, went_out_of_lane=True,
    )], car_target_speed=0.5, get_simulation_state=lambda: {})


def parameters(category):
    return {'scoreConfig': {'weights': {
        key: 20 if key == category else 0 for key in CATEGORIES
    }}}


class SimulationScoreConfigTests(unittest.TestCase):
    def test_default_scores_match_explicit_defaults(self):
        self.assertEqual(calculate_simulation_scores(model()),
                         calculate_simulation_scores(model(), replace(WEIGHTS)))

    def test_custom_weights_change_only_total(self):
        baseline = calculate_simulation_scores(model())
        totals = []
        for category in CATEGORIES:
            with self.subTest(category=category):
                weights = replace(WEIGHTS, **parameters(category)['scoreConfig']['weights'])
                result = calculate_simulation_scores(model(), weights)
                self.assertEqual(result['total'], result[category])
                for key in CATEGORIES:
                    self.assertEqual(result[key], baseline[key])
                totals.append(result['total'])
        self.assertGreater(len(set(totals)), 1)

    def test_services_are_independent_and_defaults_unchanged(self):
        before = asdict(WEIGHTS)
        first, second = SimulationService(), SimulationService()
        with patch(SERVICE + '.CarModel', side_effect=lambda **kwargs: model()), \
             patch(SERVICE + '.get_simulation_statistics', return_value=None):
            first.start_simulation(parameters('safety'))
            second.start_simulation(parameters('energy'))
            a = first.get_current_statistics()['trip_scores']
            b = second.get_current_statistics()['trip_scores']
            self.assertEqual(a['total'], a['safety'])
            self.assertEqual(b['total'], b['energy'])
            self.assertEqual(first.get_current_statistics()['trip_scores'], a)
            self.assertIsNot(first._score_weights, second._score_weights)
            self.assertEqual(asdict(WEIGHTS), before)

    def test_restart_applies_new_weights_and_restores_defaults(self):
        service = SimulationService()
        with patch(SERVICE + '.CarModel', side_effect=lambda **kwargs: model()), \
             patch(SERVICE + '.get_simulation_statistics', return_value=None):
            for category in ('safety', 'energy'):
                service.start_simulation(parameters(category))
                result = service.stop_simulation()['trip_scores']
                self.assertEqual(result['total'], result[category])
            service.start_simulation({})
            self.assertEqual(service.get_current_statistics()['trip_scores'],
                             calculate_simulation_scores(model()))
            self.assertIsNot(service._score_weights, WEIGHTS)

    def test_input_mutation_does_not_change_active_weights(self):
        service = SimulationService()
        payload = parameters('safety')
        with patch(SERVICE + '.CarModel', return_value=model()), \
             patch(SERVICE + '.get_simulation_statistics', return_value=None):
            service.start_simulation(payload)
            before = service.get_current_statistics()['trip_scores']
            payload['scoreConfig']['weights']['energy'] = 20
            self.assertEqual(service.get_current_statistics()['trip_scores'], before)
