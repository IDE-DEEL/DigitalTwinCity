"""Regression tests for the score configuration attached to simulation results."""

import json
import unittest
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import Mock, patch

from pydantic import ValidationError

from backend.digital_sim.controller.v1.score_config_validator import (
    ScoreConfigPayload,
)
from backend.digital_sim.service.simulation_scoring import calculate_simulation_scores
from backend.digital_sim.service.simulation_service import SimulationService
from backend.score.config import ADVANCED_CONFIG, WEIGHTS


class SimulationResultScoreConfigTests(unittest.TestCase):
    def setUp(self):
        self.service = SimulationService()
        model_patch = patch(
            "backend.digital_sim.service.simulation_service.CarModel",
            side_effect=self.make_model,
        )
        model_patch.start()
        self.addCleanup(model_patch.stop)

    @staticmethod
    def make_model(**kwargs):
        agent = SimpleNamespace(
            id=1,
            distance_travelled_km=2.0,
            packages_delivered=4,
            time_driving_seconds=20.0,
            time_idle_seconds=60.0,
            initial_state_of_charge=100.0,
            state_of_charge=90.0,
            went_out_of_lane=True,
        )
        return SimpleNamespace(
            agents=[agent],
            steps=1,
            car_target_speed=0.5,
            demo_mode=False,
            get_simulation_state=lambda: {"step_count": 1},
            get_total_packages_undelivered=lambda: 0,
            step=Mock(),
            is_simulation_complete=Mock(return_value=False),
            is_deadlocked=Mock(return_value=False),
        )

    @staticmethod
    def defaults():
        return ScoreConfigPayload().model_dump()

    def custom_config(self):
        config = self.defaults()
        config["weights"].update(environment=0.0, safety=20.0)
        config["advanced"].update(
            co2EmissionDivisor=1.0,
            wrongWayPenalty=70.0,
            profitWeight=0.2,
            budgetWeight=0.8,
        )
        return config

    def start_custom(self):
        config = self.custom_config()
        return self.service.start_simulation({"scoreConfig": config})["score_config"]

    def test_no_model_preserves_response_shape(self):
        self.assertIsNone(self.service.get_used_score_config())
        self.assertEqual(self.service.get_current_statistics(), {
            "simulation_stats": None,
            "trip_scores": None,
        })
        self.assertNotIn("score_config", self.service.stop_simulation())

    def test_default_configuration_is_reported_at_start_and_in_statistics(self):
        default_config = self.defaults()
        started = self.service.start_simulation({})["score_config"]
        self.assertEqual(started["weights"], default_config["weights"])
        self.assertEqual(started["advanced"], default_config["advanced"])
        self.assertEqual(started["fixed"], {
            "rushPenalty": WEIGHTS.rush_penalty,
            "pidCrashFactor": ADVANCED_CONFIG.pid_crash_factor,
            "maxPidCrashPenalty": ADVANCED_CONFIG.max_pid_crash_penalty,
            "routeReferenceKm": ADVANCED_CONFIG.route_reference_km,
            "environmentMaxRoutePenalty": ADVANCED_CONFIG.environment_max_route_penalty,
            "economicMaxRoutePenalty": ADVANCED_CONFIG.economic_max_route_penalty,
            "energyMaxRoutePenalty": ADVANCED_CONFIG.energy_max_route_penalty,
            "maintenanceMaxRoutePenalty": ADVANCED_CONFIG.maintenance_max_route_penalty,
        })
        stats = self.service.get_current_statistics()
        self.assertEqual(stats["score_config"], started)
        self.assertEqual(stats["trip_scores"], calculate_simulation_scores(self.service.model))
        self.assertEqual(json.loads(json.dumps(started)), started)

    def test_custom_values_match_the_actual_calculation(self):
        config = self.custom_config()
        self.service.start_simulation({"scoreConfig": config})
        stats = self.service.get_current_statistics()
        used = stats["score_config"]
        self.assertEqual(used["weights"], config["weights"])
        self.assertEqual(used["advanced"], config["advanced"])

        expected_weights = replace(WEIGHTS, **config["weights"])
        expected_advanced = replace(
            ADVANCED_CONFIG,
            co2_emission_divisor=1.0,
            wrong_way_penalty=70.0,
            profit_weight=0.2,
            budget_weight=0.8,
        )
        self.assertEqual(stats["trip_scores"], calculate_simulation_scores(
            self.service.model, expected_weights, advanced_config=expected_advanced,
        ))
        self.assertNotEqual(stats["trip_scores"], calculate_simulation_scores(self.service.model))

    def test_input_and_returned_dictionaries_cannot_change_run_settings(self):
        config = self.custom_config()
        expected = self.custom_config()
        started = self.service.start_simulation({"scoreConfig": config})["score_config"]
        config["weights"]["safety"] = 1.0
        config["advanced"]["wrongWayPenalty"] = 1.0
        started["weights"]["safety"] = 2.0
        started["advanced"]["wrongWayPenalty"] = 2.0
        started["fixed"]["rushPenalty"] = 99.0

        actual = self.service.get_current_statistics()["score_config"]
        self.assertEqual(actual["weights"], expected["weights"])
        self.assertEqual(actual["advanced"], expected["advanced"])
        self.assertEqual(actual["fixed"]["rushPenalty"], WEIGHTS.rush_penalty)

    def test_configuration_is_preserved_in_updates_pause_resume_and_stop(self):
        expected = self.start_custom()
        self.assertEqual(self.service.execute_step()["score_config"], expected)
        self.service.is_paused = True
        self.assertEqual(self.service.get_current_statistics()["score_config"], expected)
        self.service.is_paused = False
        self.assertEqual(self.service.execute_step()["score_config"], expected)
        self.assertEqual(self.service.stop_simulation()["score_config"], expected)
        self.assertEqual(self.service.get_current_statistics()["score_config"], expected)

    def test_completion_and_deadlock_include_configuration(self):
        for completed, deadlocked, status in (
            (True, False, "simulation_completed"),
            (False, True, "simulation_deadlocked"),
        ):
            with self.subTest(status=status):
                expected = self.start_custom()
                self.service.model.is_simulation_complete.return_value = completed
                self.service.model.is_deadlocked.return_value = deadlocked
                result = self.service.execute_step()
                self.assertEqual(result["status"], status)
                self.assertEqual(result["score_config"], expected)
                self.assertEqual(self.service.get_current_statistics()["score_config"], expected)

    def test_new_run_uses_defaults_without_altering_previous_result(self):
        expected = self.start_custom()
        previous = self.service.stop_simulation()
        current = self.service.start_simulation({})["score_config"]
        self.assertEqual(current["weights"], self.defaults()["weights"])
        self.assertEqual(current["advanced"], self.defaults()["advanced"])
        self.assertEqual(previous["score_config"], expected)
        self.assertNotEqual(previous["score_config"], current)

    def test_other_service_and_invalid_start_do_not_change_configuration(self):
        expected = self.start_custom()
        other = SimulationService()
        other.start_simulation({})
        self.assertEqual(self.service.get_used_score_config(), expected)
        invalid = self.custom_config()
        invalid["weights"]["safety"] = -1
        with self.assertRaises(ValidationError):
            self.service.start_simulation({"scoreConfig": invalid})
        self.assertEqual(self.service.get_used_score_config(), expected)

    def test_dispose_removes_configuration_from_results(self):
        self.start_custom()
        self.service.dispose()
        self.assertIsNone(self.service.get_used_score_config())
        self.assertNotIn("score_config", self.service.get_current_statistics())


if __name__ == "__main__":
    unittest.main()
