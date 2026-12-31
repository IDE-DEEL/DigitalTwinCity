import copy
import json
import unittest

from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api.v1.stakeholder_api import router
from backend.score.stakeholder.definitions import StakeholderRole
from backend.score.stakeholder.models import IndicatorSet
from backend.score.stakeholder.role_cards import ROLE_CARDS, get_role_configuration_catalogue
from backend.score.stakeholder.stakeholder_calculator import StakeholderCalculator


class StakeholderConfigurationAPITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app = FastAPI()
        app.include_router(router, prefix="/api/v1")
        cls.client = TestClient(app)
        cls.url = "/api/v1/stakeholders"

    def setUp(self):
        self.role = ROLE_CARDS["school_board"].definition.to_dict()
        for item in self.role["criteria"]:
            item["why"] = "The learner explains this choice."

    def post(self, payload):
        return self.client.post(self.url + "/validate", json=payload)

    def test_catalogue_includes_versioned_defaults_and_fixed_criteria(self):
        response = self.client.get(self.url + "/catalogue")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data, get_role_configuration_catalogue())
        self.assertEqual(len(data["roles"]), 7)
        self.assertEqual(len(data["criteria"]), 8)
        self.assertGreater(len(data["indicators"]), 0)

    def test_all_seven_default_definitions_validate(self):
        for role in ROLE_CARDS.values():
            with self.subTest(role=role.id):
                response = self.post(role.definition.to_dict())
                self.assertEqual(response.status_code, 200, response.text)
                self.assertTrue(response.json()["valid"])
                self.assertEqual(response.json()["definition"], role.definition.to_dict())

    def test_validated_definition_can_be_used_directly_by_me12(self):
        self.role["criteria"][0]["weight"] = 80
        self.role["criteria"][1]["weight"] = 20
        response = self.post(self.role)
        self.assertEqual(response.status_code, 200)
        role = StakeholderRole.from_dict(response.json()["definition"])
        result = StakeholderCalculator().calculate(
            role,
            IndicatorSet(run_id="1", source="test",
                         fleet={"lane_departures_school_zone": 1, "passes_school_tiles": 8}),
        )
        self.assertAlmostEqual(result.total, 200 / 3 * .8 + 60 * .2)
        self.assertEqual(role.normalized_weights, (.8, .2))
        self.assertNotEqual(role.criteria[0].why, ROLE_CARDS["school_board"].definition.criteria[0].why)

    def test_invalid_definitions_are_not_confirmed(self):
        variants = []
        for field, value in (("weight", -1), ("weight", "3"), ("weight", True),
                             ("why", ""), ("why", "   "), ("why", None),
                             ("value", "unknown"), ("criterion", "unknown"),
                             ("criterion", [])):
            role = copy.deepcopy(self.role)
            role["criteria"][0][field] = value
            variants.append((field, value, role))

        role = copy.deepcopy(self.role)
        role["criteria"].append(copy.deepcopy(role["criteria"][0]))
        variants.append(("duplicate", None, role))
        for field, value in (("criteria", []), ("criteria", None), ("schemaVersion", 2),
                             ("catalogueVersion", 2), ("aggregation", "minimum"),
                             ("unknown", 1)):
            role = copy.deepcopy(self.role)
            role[field] = value
            variants.append((field, value, role))
        role = copy.deepcopy(self.role)
        for item in role["criteria"]:
            item["weight"] = 0
        variants.append(("all zero", None, role))
        role = copy.deepcopy(self.role)
        del role["criteria"][0]["why"]
        variants.append(("missing reason", None, role))

        for field, value, payload in variants:
            with self.subTest(field=field, value=value):
                response = self.post(payload)
                self.assertEqual(response.status_code, 422, response.text)
                self.assertNotIn("definition", response.json())
                self.assertTrue(response.json()["detail"]["message"])

    def test_non_finite_weights_and_overflowing_totals_are_rejected(self):
        for number in (float("nan"), float("inf"), -float("inf"), 1e308):
            role = copy.deepcopy(self.role)
            for item in role["criteria"]:
                item["weight"] = number
            with self.subTest(weight=number):
                response = self.client.post(
                    self.url + "/validate", content=json.dumps(role),
                    headers={"Content-Type": "application/json"},
                )
                self.assertEqual(response.status_code, 422, response.text)

    def test_invalid_formula_has_criterion_specific_error(self):
        for formula in ("unknown_indicator", "scale(km_total, 1, 1)", "km_total / 0",
                        "__import__('os')", "a" * 513):
            with self.subTest(formula=formula):
                self.role["criteria"][0]["formula"] = formula
                response = self.post(self.role)
                self.assertEqual(response.status_code, 422)
                detail = response.json()["detail"]
                self.assertEqual(detail["code"], "invalid_formula")
                self.assertEqual(detail["criterion"], "road_safety")
                self.assertTrue(detail["message"])

    def test_can_add_any_catalogue_criterion_and_remove_the_original_ones(self):
        catalogue = self.client.get(self.url + "/catalogue").json()
        extra = copy.deepcopy(catalogue["criterionDefaults"]["energy_grid"]["definition"])
        extra["why"] = "Energy matters to our pupils."
        self.role["criteria"] = [extra]
        response = self.post(self.role)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["definition"]["criteria"], [extra])

    def test_no_validation_request_changes_defaults_or_other_roles(self):
        initial = self.client.get(self.url + "/catalogue").json()
        self.role["criteria"][0]["weight"] = 100
        self.assertEqual(self.post(self.role).status_code, 200)
        self.role["criteria"][0]["why"] = ""
        self.assertEqual(self.post(self.role).status_code, 422)
        self.assertEqual(self.client.get(self.url + "/catalogue").json(), initial)

    def test_non_object_and_oversized_selections_are_rejected(self):
        for payload in ([], "bad", 10, {"criteria": [self.role["criteria"][0]] * 9}):
            with self.subTest(payload=type(payload)):
                self.assertEqual(self.post(payload).status_code, 422)


if __name__ == "__main__":
    unittest.main()
