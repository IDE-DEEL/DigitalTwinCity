import copy
import json
import unittest

from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api.v1.stakeholder_api import router
from backend.score.stakeholder.formula_engine import evaluate_formula
from backend.score.stakeholder.models import IndicatorSet
from backend.score.stakeholder.role_cards import ROLE_CARDS
from backend.score.stakeholder.definitions import StakeholderRole
from backend.score.stakeholder.stakeholder_calculator import StakeholderCalculator


class StakeholderFormulaAPITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app = FastAPI()
        app.include_router(router, prefix="/api/v1")
        cls.client = TestClient(app)
        cls.url = "/api/v1/stakeholders"

    def validate(self, formula):
        return self.client.post(self.url + "/formulas/validate", json={"formula": formula})

    def preview(self, formula, values):
        return self.client.post(self.url + "/formulas/preview",
                                json={"formula": formula, "indicatorValues": values})

    def test_validation_returns_sorted_unique_catalogue_identifiers(self):
        response = self.validate("max(km_total, km_residential, km_total)")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"valid": True, "indicators": ["km_residential", "km_total"]})
        self.assertEqual(self.validate("10 + 20").json()["indicators"], [])

    def test_scale_in_both_directions_and_outside_bounds(self):
        for worst, best, value, score in (
            (0, 20, 0, 0), (0, 20, 10, 50), (0, 20, 20, 100),
            (20, 0, 0, 100), (20, 0, 5, 75), (20, 0, 40, 0),
            (0, 20, 40, 100),
        ):
            with self.subTest(worst=worst, best=best, value=value):
                formula = f"scale(km_total, {worst}, {best})"
                response = self.preview(formula, {"km_total": value})
                self.assertEqual(response.status_code, 200, response.text)
                self.assertEqual(response.json(), {
                    "source": "test", "score": score, "indicatorValues": {"km_total": value},
                })

    def test_all_supported_functions_and_final_normalization(self):
        for formula, expected in (
            ("clamp(max(2, min(5, 8)) * (2 + 3) / 2 - 1, 0, 10)", 10),
            ("-99", 0), ("200", 100), ("0", 0),
        ):
            with self.subTest(formula=formula):
                response = self.preview(formula, {})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json()["score"], expected)

    def test_validation_and_preview_reject_same_invalid_formulas(self):
        for formula in ("", "unknown", "pow(2, 3)", "2 ** 3", "km_total / 0",
                        "scale(km_total, 1, 1)", "clamp(km_total, 10, 1)",
                        "__import__('os')", "km_total.__class__", "a" * 513,
                        "1e999", None, True, []):
            with self.subTest(formula=formula):
                for response in (self.validate(formula), self.preview(formula, {})):
                    self.assertEqual(response.status_code, 422, response.text)
                    self.assertEqual(response.json()["detail"]["code"], "invalid_formula")
                    self.assertNotIn("score", response.json())

    def test_missing_values_are_not_zero(self):
        for values in ({}, {"km_total": None}):
            response = self.preview("km_total", values)
            self.assertEqual(response.status_code, 422)
            self.assertEqual(response.json()["detail"]["code"], "missing_indicator")
            self.assertEqual(response.json()["detail"]["indicator"], "km_total")

    def test_invalid_value_types_negative_values_and_noninteger_counts(self):
        for formula, values in (
            ("km_total", {"km_total": -1}), ("km_total", {"km_total": "5"}),
            ("km_total", {"km_total": True}), ("lane_departures", {"lane_departures": 1.5}),
            ("km_total", {"km_total": []}), ("km_total", {"km_total": 1, "unknown": 2}),
            ("km_total", {"km_total": 1, "km_residential": 2}),
            ("1", {"km_total": 2}), ("1", []), ("1", None),
        ):
            with self.subTest(formula=formula, values=values):
                response = self.preview(formula, values)
                self.assertEqual(response.status_code, 422, response.text)
                self.assertEqual(response.json()["detail"]["code"], "invalid_test_values")

    def test_nonfinite_values_are_rejected_without_serializing_them(self):
        for value in (float("nan"), float("inf"), -float("inf"), 10 ** 400):
            with self.subTest(value=value):
                response = self.client.post(
                    self.url + "/formulas/preview",
                    content=json.dumps({"formula": "km_total", "indicatorValues": {"km_total": value}}),
                    headers={"Content-Type": "application/json"},
                )
                self.assertEqual(response.status_code, 422)
                self.assertEqual(response.json()["detail"]["code"], "invalid_test_values")

    def test_value_dependent_errors_do_not_return_scores(self):
        for formula, values in (
            ("1 / km_total", {"km_total": 0}),
            ("scale(1, km_total, 0)", {"km_total": 0}),
            ("km_total * 1e308", {"km_total": 10}),
        ):
            with self.subTest(formula=formula):
                self.assertEqual(self.validate(formula).status_code, 200)
                response = self.preview(formula, values)
                self.assertEqual(response.status_code, 422)
                self.assertEqual(response.json()["detail"]["code"], "evaluation_error")
                self.assertNotIn("score", response.json())

    def test_payload_shape_is_strict(self):
        for endpoint, payload in (
            ("validate", {}), ("validate", []), ("validate", {"formula": "1", "extra": 1}),
            ("preview", {"formula": "1"}), ("preview", {"formula": "1", "indicatorValues": {}, "runId": "real"}),
        ):
            with self.subTest(endpoint=endpoint, payload=payload):
                response = self.client.post(self.url + "/formulas/" + endpoint, json=payload)
                self.assertEqual(response.status_code, 422)
                self.assertEqual(response.json()["detail"]["code"], "invalid_payload")

    def test_preview_matches_engine_and_does_not_change_real_measurements_or_defaults(self):
        original_catalogue = self.client.get(self.url + "/catalogue").json()
        measurements = IndicatorSet(run_id="real-run", source="simulation",
                                    fleet={"km_total": 2, "lane_departures_school_zone": 1})
        original = measurements.to_dict()
        formula = "scale(km_total, 20, 0)"
        actual = evaluate_formula(formula, measurements)
        response = self.preview(formula, {"km_total": 5})
        self.assertEqual(response.json()["score"], evaluate_formula(formula, {"km_total": 5}))
        self.assertNotEqual(actual, response.json()["score"])
        self.assertEqual(measurements.to_dict(), original)
        self.assertEqual(self.client.get(self.url + "/catalogue").json(), original_catalogue)

    def test_edited_formula_is_used_in_confirmed_definition_and_calculation(self):
        definition = copy.deepcopy(ROLE_CARDS["school_board"].definition.to_dict())
        definition["criteria"][0]["formula"] = "scale(lane_departures_school_zone, 4, 0)"
        definition["criteria"][0]["why"] = "Four departures are unacceptable at our school."
        response = self.client.post(self.url + "/validate", json=definition)
        self.assertEqual(response.status_code, 200)
        role = StakeholderRole.from_dict(response.json()["definition"])
        measurements = IndicatorSet(run_id="real-run", source="simulation",
                                    fleet={"lane_departures_school_zone": 1, "passes_school_tiles": 8})
        result = StakeholderCalculator().calculate(role, measurements)
        preview = self.preview(definition["criteria"][0]["formula"], {"lane_departures_school_zone": 1})
        self.assertEqual(preview.json()["score"], result.criteria[0].score)
        self.assertEqual(role.criteria[0].formula, definition["criteria"][0]["formula"])
        definition["criteria"][0]["why"] = " "
        self.assertEqual(self.client.post(self.url + "/validate", json=definition).status_code, 422)


if __name__ == "__main__":
    unittest.main()
