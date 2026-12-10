"""Regression tests for the simulation score configuration payload."""

import unittest
from copy import deepcopy

from pydantic import ValidationError

from backend.score.config import WEIGHTS
from backend.digital_sim.controller.v1.score_config_validator import (
    ScoreConfigPayload,
    ScoreWeightsPayload,
)
from backend.digital_sim.controller.v1.simulation_validator import SimulationStartPayload


DEFAULT_WEIGHTS = {
    "environment": 2.0,
    "economic": 10.0,
    "social": 1.0,
    "energy": 15.0,
    "safety": 3.0,
    "maintenance": 2.0,
}


def valid_start_payload():
    """Return a minimal complete simulation start request."""
    return {
        "carTargetSpeed": 50,
        "simulationSpeed": 1,
        "cars": [{
            "id": 1,
            "maxPackages": 5,
            "routeName": "test-route",
            "routeWaypoints": [{"x": 1, "y": 1}],
        }],
        "scenario": {"name": "test", "houses": [{}]},
        "housesOnRoutes": {"test-route": ["test-house"]},
        "mapRows": 7,
    }


class ScoreConfigValidationTests(unittest.TestCase):
    def test_missing_config_uses_backend_defaults(self):
        payload = SimulationStartPayload.model_validate(valid_start_payload())
        self.assertEqual(payload.scoreConfig.weights.model_dump(), DEFAULT_WEIGHTS)
        self.assertEqual(payload.scoreConfig.weights.environment, WEIGHTS.environment)

    def test_valid_custom_weights(self):
        parameters = valid_start_payload()
        parameters["scoreConfig"] = {"weights": {**DEFAULT_WEIGHTS, "energy": 0, "environment": 20}}
        result = SimulationStartPayload.model_validate(parameters)
        self.assertEqual(result.scoreConfig.weights.energy, 0)
        self.assertEqual(result.scoreConfig.weights.environment, 20)

    def test_empty_score_config_uses_defaults(self):
        parameters = valid_start_payload()
        parameters["scoreConfig"] = {}
        result = SimulationStartPayload.model_validate(parameters)
        self.assertEqual(result.scoreConfig.weights.model_dump(), DEFAULT_WEIGHTS)

    def test_defaults_are_independent_objects(self):
        first = SimulationStartPayload.model_validate(valid_start_payload())
        second = SimulationStartPayload.model_validate(valid_start_payload())
        self.assertIsNot(first.scoreConfig, second.scoreConfig)
        self.assertIsNot(first.scoreConfig.weights, second.scoreConfig.weights)

    def test_all_zero_weights_rejected(self):
        with self.assertRaises(ValidationError):
            ScoreWeightsPayload.model_validate({key: 0 for key in DEFAULT_WEIGHTS})

    def test_invalid_category_values_rejected(self):
        invalid = [-1, 21, float("nan"), float("inf"), -float("inf"), "5", True, None]
        for value in invalid:
            with self.subTest(value=repr(value)):
                data = {**DEFAULT_WEIGHTS, "energy": value}
                with self.assertRaises(ValidationError):
                    ScoreWeightsPayload.model_validate(data)

    def test_missing_category_rejected(self):
        data = deepcopy(DEFAULT_WEIGHTS)
        del data["safety"]
        with self.assertRaises(ValidationError):
            ScoreWeightsPayload.model_validate(data)

    def test_unknown_nested_field_rejected(self):
        with self.assertRaises(ValidationError):
            ScoreConfigPayload.model_validate({"weights": DEFAULT_WEIGHTS, "rush_penalty": 50})
        with self.assertRaises(ValidationError):
            ScoreWeightsPayload.model_validate({**DEFAULT_WEIGHTS, "wrong": 1})

    def test_explicit_null_rejected(self):
        parameters = valid_start_payload()
        parameters["scoreConfig"] = None
        with self.assertRaises(ValidationError):
            SimulationStartPayload.model_validate(parameters)

    def test_serialized_parameters_include_config(self):
        result = SimulationStartPayload.model_validate(valid_start_payload()).model_dump()
        self.assertIn("scoreConfig", result)
        self.assertEqual(result["scoreConfig"]["weights"], DEFAULT_WEIGHTS)


if __name__ == "__main__":
    unittest.main()
