import copy
import json
import unittest

from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api.v1.stakeholder_api import router
from backend.score.stakeholder.definitions import StakeholderRole
from backend.score.stakeholder.exchange import MAX_DEFINITION_BYTES
from backend.score.stakeholder.models import IndicatorSet
from backend.score.stakeholder.role_cards import ROLE_CARDS
from backend.score.stakeholder.stakeholder_calculator import StakeholderCalculator


class StakeholderImportAPITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app = FastAPI()
        app.include_router(router, prefix="/api/v1")
        cls.client = TestClient(app)
        cls.url = "/api/v1/stakeholders/imports/validate"

    def setUp(self):
        self.role = ROLE_CARDS["mobility"].definition.to_dict()
        self.role.update(author="Zoë", cohort="2026–2027", description="Eigen perspectief.")
        for item in self.role["criteria"]:
            item["why"] = "Eigen onderbouwing."

    def post_bytes(self, content, **headers):
        return self.client.post(self.url, content=content, headers={
            "Content-Type": "application/json", **headers,
        })

    def post(self, payload):
        return self.post_bytes(json.dumps(payload, ensure_ascii=False).encode("utf-8"))

    def assert_rejected(self, response, status=422):
        self.assertEqual(response.status_code, status, response.text)
        self.assertNotIn("definition", response.json())
        self.assertTrue(response.json()["detail"]["message"])

    def test_roundtrip_all_seven_supported_roles(self):
        for card in ROLE_CARDS.values():
            with self.subTest(role=card.id):
                definition = card.definition.to_dict()
                definition.update(author=self.role["author"], cohort=self.role["cohort"])
                response = self.post(definition)
                self.assertEqual(response.status_code, 200, response.text)
                self.assertEqual(response.json(), {"valid": True, "definition": definition})
                self.assertEqual(self.post(response.json()["definition"]).json(), response.json())

    def test_custom_definition_is_usable_for_reassessment(self):
        self.role["criteria"] = [self.role["criteria"][0]]
        self.role["criteria"][0].update(formula="scale(km_total, 20, 0)", weight=42)
        response = self.post_bytes(b"\xef\xbb\xbf" + json.dumps(self.role).encode("utf-8"))
        self.assertEqual(response.status_code, 200, response.text)
        role = StakeholderRole.from_dict(response.json()["definition"])
        indicator_set = IndicatorSet(run_id="saved-run", source="simulation", fleet={"km_total": 5})
        result = StakeholderCalculator().calculate(role, indicator_set)
        self.assertEqual(result.total, 75)
        self.assertEqual(result.role.to_dict(), self.role)

    def test_invalid_raw_json_is_rejected(self):
        for content in (
            b"", b"[", b"[]", b"\xff", b'{"a":1,"a":2}',
            b'{"weight":NaN}', b'{"weight":Infinity}',
            b"[" * 2000 + b"]" * 2000,
        ):
            with self.subTest(content=content[:40]):
                self.assert_rejected(self.post_bytes(content))
        role = copy.deepcopy(self.role)
        role["author"] = "\ud800"
        self.assert_rejected(self.post_bytes(json.dumps(role).encode("utf-8")))
        content = json.dumps(self.role).replace('"weight":', '"weight":1,"weight":', 1)
        self.assert_rejected(self.post_bytes(content.encode("utf-8")))

    def test_required_fields_and_supported_versions(self):
        for field in self.role:
            with self.subTest(missing=field):
                role = copy.deepcopy(self.role)
                del role[field]
                self.assert_rejected(self.post(role))
        for field, value in (
            ("schemaVersion", 2), ("schemaVersion", True), ("catalogueVersion", 2),
            ("stakeholder", "Unknown role"), ("author", None), ("cohort", 2026),
            ("aggregation", "minimum"), ("criteria", []), ("criteria", {}),
            ("unexpected", True),
        ):
            with self.subTest(field=field, value=value):
                role = copy.deepcopy(self.role)
                role[field] = value
                self.assert_rejected(self.post(role))

    def test_invalid_criteria_formulas_and_weights(self):
        for field, value in (
            ("criterion", "unknown"), ("value", "unknown"), ("formula", "unknown_indicator"),
            ("formula", "unknown_function(1)"), ("formula", "km_total/0"),
            ("formula", "scale(km_total, 5, 5)"), ("formula", "__import__('os')"),
            ("formula", "1e999"), ("why", " "), ("weight", -1), ("weight", True),
            ("weight", "3"), ("weight", float("inf")), ("weight", float("nan")),
        ):
            with self.subTest(field=field, value=value):
                role = copy.deepcopy(self.role)
                role["criteria"][0][field] = value
                self.assert_rejected(self.post(role))
        for change in ("duplicate", "all_zero", "missing_why", "overflow"):
            with self.subTest(change=change):
                role = copy.deepcopy(self.role)
                if change == "duplicate":
                    role["criteria"].append(copy.deepcopy(role["criteria"][0]))
                elif change == "missing_why":
                    del role["criteria"][0]["why"]
                else:
                    for item in role["criteria"]:
                        item["weight"] = 0 if change == "all_zero" else 1e308
                self.assert_rejected(self.post(role))

    def test_limit_applies_to_bytes_and_streamed_body(self):
        raw = json.dumps(self.role).encode("utf-8")
        boundary = raw + b" " * (MAX_DEFINITION_BYTES - len(raw))
        self.assertEqual(self.post_bytes(boundary).status_code, 200)
        self.assert_rejected(self.post_bytes(boundary + b" "), 413)
        self.assert_rejected(self.post_bytes(raw, **{"Content-Length": str(MAX_DEFINITION_BYTES + 1)}), 413)
        self.assert_rejected(self.post_bytes(iter([boundary, b" "])), 413)
        self.assert_rejected(self.post_bytes(raw, **{"Content-Type": "text/plain"}), 415)

    def test_valid_and_invalid_imports_do_not_change_catalogue(self):
        url = "/api/v1/stakeholders/catalogue"
        before = self.client.get(url).json()
        self.assertEqual(self.post(self.role).status_code, 200)
        self.role["criteria"][0]["formula"] = "unknown"
        self.assert_rejected(self.post(self.role))
        self.assertEqual(self.client.get(url).json(), before)


if __name__ == "__main__":
    unittest.main()
