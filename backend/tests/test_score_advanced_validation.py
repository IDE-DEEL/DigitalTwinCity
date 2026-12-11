import unittest
from pydantic import ValidationError
from backend.score.config import ADVANCED_CONFIG
from backend.digital_sim.controller.v1.score_config_validator import (
    ScoreConfigPayload, ScoreAdvancedPayload, default_score_advanced,
)


class AdvancedValidationTests(unittest.TestCase):
    def test_defaults(self):
        self.assertEqual(ScoreConfigPayload().advanced.to_domain(), ADVANCED_CONFIG)

    def test_custom_values(self):
        data = default_score_advanced().model_dump()
        data.update(profitWeight=0.2, budgetWeight=0.8, wrongWayPenalty=100)
        result = ScoreAdvancedPayload.model_validate(data).to_domain()
        self.assertEqual(result.profit_weight, 0.2)
        self.assertEqual(result.wrong_way_penalty, 100)
        self.assertEqual(ADVANCED_CONFIG.wrong_way_penalty, 30)

    def test_invalid_values(self):
        for key, value in [("co2EmissionDivisor", 0), ("idleTimeReferenceSec", 0),
                           ("wrongWayPenalty", 101), ("maxIdleTimePenalty", -1),
                           ("speedWearFactor", -1), ("speedWearFactor", float("inf")),
                           ("profitWeight", float("nan")), ("profitWeight", "0.6"),
                           ("wrongWayPenalty", True), ("budgetWeight", None),
                           ("profitWeight", 0.9), ("speedWeight", 0.8),
                           ("unknown", 1)]:
            with self.subTest(key=key, value=value):
                data = default_score_advanced().model_dump()
                data[key] = value
                with self.assertRaises(ValidationError):
                    ScoreAdvancedPayload.model_validate(data)

    def test_missing_and_null(self):
        for value in ({}, None, {"wrongWayPenalty": 20}):
            with self.subTest(value=value):
                with self.assertRaises(ValidationError):
                    ScoreConfigPayload.model_validate({"advanced": value})
