import json
import unittest
from dataclasses import FrozenInstanceError, replace

from backend.score.stakeholder.definitions import CriterionFormula, StakeholderRole


def school_board_payload():
    """Example stakeholder definition from the design document."""
    return {
        "schemaVersion": 1,
        "stakeholder": "School board",
        "author": "Team 3",
        "cohort": "EDO 2C 2027",
        "criteria": [
            {
                "criterion": "road_safety",
                "value": "safety",
                "weight": 60,
                "formula": "scale(lane_departures_school_zone, 3, 0)",
                "why": "Children walk to school.",
            },
            {
                "criterion": "liveability",
                "value": "health",
                "weight": 40,
                "formula": "scale(passes_school_tiles, 20, 0)",
                "why": "Traffic near the school matters.",
            },
        ],
        "aggregation": "weighted_sum",
    }


class StakeholderDefinitionTests(unittest.TestCase):
    def setUp(self):
        self.payload = school_board_payload()
        self.role = StakeholderRole.from_dict(self.payload)

    def test_design_example_is_supported(self):
        self.assertEqual(self.role.name, "School board")
        self.assertEqual(self.role.author, "Team 3")
        self.assertEqual(self.role.cohort, "EDO 2C 2027")
        self.assertEqual(self.role.total_weight, 100)
        self.assertEqual(self.role.criteria[0].value, "safety")
        self.assertEqual(self.role.criteria[1].value, "health")
        self.assertEqual(self.role.schema_version, 1)
        self.assertEqual(self.role.catalogue_version, 1)

    def test_roles_can_use_different_formulas_for_the_same_criterion(self):
        mobility = StakeholderRole(
            "Mobility",
            [CriterionFormula("road_safety", "scale(lane_departures / km_total * 100, 5, 0)", 3, "Traffic safety")],
        )
        self.assertEqual(mobility.criteria[0].criterion, self.role.criteria[0].criterion)
        self.assertNotEqual(mobility.criteria[0].formula, self.role.criteria[0].formula)
        self.assertNotEqual(mobility.criteria[0].weight, self.role.criteria[0].weight)

    def test_role_snapshot_json_round_trip(self):
        restored = StakeholderRole.from_dict(json.loads(json.dumps(self.role.to_dict(), allow_nan=False)))
        self.assertEqual(restored, self.role)

    def test_role_and_criterion_are_immutable(self):
        with self.assertRaises(FrozenInstanceError):
            self.role.name = "Mobility"
        with self.assertRaises(FrozenInstanceError):
            self.role.criteria[0].weight = 10

        choices = list(self.role.criteria)
        role = StakeholderRole("Independent role", choices)
        choices.clear()
        self.assertEqual(len(role.criteria), 2)
        self.payload["criteria"][0]["weight"] = 0
        serialized = self.role.to_dict()
        serialized["criteria"][0]["formula"] = "0"
        self.assertEqual(self.role.criteria[0].weight, 60)
        self.assertEqual(self.role.criteria[0].formula, "scale(lane_departures_school_zone, 3, 0)")

    def test_invalid_criterion_or_text_is_rejected(self):
        for changes in (
            {"criterion": "unknown"}, {"criterion": []},
            {"formula": ""}, {"formula": " "}, {"formula": 42},
            {"why": ""}, {"why": None},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                replace(self.role.criteria[0], **changes)

    def test_invalid_weights_are_rejected(self):
        for value in (True, "60", -1, float("nan"), float("inf"), -float("inf"), 10 ** 400):
            with self.subTest(value=value), self.assertRaises(ValueError):
                replace(self.role.criteria[0], weight=value)

    def test_relative_weights_need_not_sum_to_100_and_zero_is_allowed(self):
        role = replace(self.role, criteria=(
            replace(self.role.criteria[0], weight=3.5),
            replace(self.role.criteria[1], weight=0),
        ))
        self.assertEqual(role.total_weight, 3.5)

    def test_empty_duplicate_and_all_zero_criteria_are_rejected(self):
        for criteria in (
            [],
            [self.role.criteria[0], self.role.criteria[0]],
            [replace(item, weight=0) for item in self.role.criteria],
            [replace(item, weight=1e308) for item in self.role.criteria],
            ["road_safety"],
        ):
            with self.subTest(criteria=criteria), self.assertRaises(ValueError):
                replace(self.role, criteria=criteria)

    def test_unknown_fields_versions_value_tags_and_aggregation_are_rejected(self):
        for changes in (
            {"schemaVersion": 2}, {"schemaVersion": True},
            {"catalogueVersion": 2}, {"catalogueVersion": 1.0},
            {"aggregation": "minimum"}, {"unknownField": 1},
            {"stakeholder": ""}, {"author": None}, {"criteria": {}},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                StakeholderRole.from_dict({**self.payload, **changes})

        for changes in ({"value": "health"}, {"value": None}, {"extra": True}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                CriterionFormula.from_dict({**self.payload["criteria"][0], **changes})

        del self.payload["schemaVersion"]
        with self.assertRaises(ValueError):
            StakeholderRole.from_dict(self.payload)

    def test_formula_is_only_stored_as_text_until_formula_engine_exists(self):
        definition = replace(self.role.criteria[0], formula="unknown_function(1)")
        self.assertEqual(definition.formula, "unknown_function(1)")

    def test_metadata_can_be_empty_for_future_role_cards(self):
        role = StakeholderRole("Role card", self.role.criteria)
        self.assertEqual(role.author, "")
        self.assertEqual(role.cohort, "")
        self.assertEqual(role.description, "")


if __name__ == "__main__":
    unittest.main()
