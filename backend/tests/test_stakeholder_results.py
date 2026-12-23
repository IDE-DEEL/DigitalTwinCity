import json
import unittest
from dataclasses import FrozenInstanceError, replace

from backend.score.stakeholder.definitions import CriterionFormula, StakeholderRole
from backend.score.stakeholder.results import CriterionScore, StakeholderScore


class StakeholderResultTests(unittest.TestCase):
    def setUp(self):
        self.role = StakeholderRole(
            "School board",
            [
                CriterionFormula("road_safety", "scale(lane_departures_school_zone, 3, 0)", 60, "Safety"),
                CriterionFormula("liveability", "scale(passes_school_tiles, 20, 0)", 40, "Traffic near school"),
            ],
        )
        # These values are the already-evaluated example in the design, not
        # scores calculated by this domain model.
        self.safety = CriterionScore(self.role.criteria[0], {"lane_departures_school_zone": 1}, 200 / 3, 40)
        self.liveability = CriterionScore(self.role.criteria[1], {"passes_school_tiles": 8}, 60, 24)
        self.result = StakeholderScore("run-1", self.role, [self.safety, self.liveability], 64)

    def test_school_board_score_breakdown(self):
        self.assertEqual(self.result.total, 64)
        self.assertEqual(self.result.role.name, "School board")
        breakdown = self.result.to_dict()["criteria"]
        self.assertAlmostEqual(breakdown[0]["score"], 66.66666666666667)
        self.assertEqual(breakdown[0]["weight"], 60)
        self.assertEqual(breakdown[0]["value"], "safety")
        self.assertEqual(breakdown[0]["formula"], self.role.criteria[0].formula)
        self.assertEqual(breakdown[0]["indicatorValues"], {"lane_departures_school_zone": 1})
        self.assertEqual(breakdown[0]["why"], "Safety")
        self.assertEqual(breakdown[0]["contribution"], 40)
        self.assertEqual(breakdown[1]["contribution"], 24)

    def test_two_stakeholders_can_have_independent_results_for_one_run(self):
        mobility = StakeholderRole("Mobility", [
            CriterionFormula("road_safety", "scale(lane_departures, 10, 0)", 1, "Safe driving"),
        ])
        result = StakeholderScore("run-1", mobility, [
            CriterionScore(mobility.criteria[0], {"lane_departures": 2}, 80, 80),
        ], 80)
        self.assertEqual(result.run_id, self.result.run_id)
        self.assertNotEqual(result.role, self.result.role)
        self.assertEqual(self.result.total, 64)
        self.assertEqual(result.total, 80)

    def test_result_snapshot_retains_old_definition_and_values(self):
        updated_role = replace(self.role, criteria=(
            replace(self.role.criteria[0], weight=90),
            replace(self.role.criteria[1], weight=10),
        ))
        self.assertEqual(self.result.role.criteria[0].weight, 60)
        self.assertEqual(updated_role.criteria[0].weight, 90)

        values = {"lane_departures_school_zone": 1}
        criterion = replace(self.safety, indicator_values=values)
        values["lane_departures_school_zone"] = 2
        serialized = criterion.to_dict()
        serialized["indicatorValues"]["lane_departures_school_zone"] = 3
        self.assertEqual(criterion.indicator_values["lane_departures_school_zone"], 1)
        with self.assertRaises(TypeError):
            criterion.indicator_values["lane_departures_school_zone"] = 4
        with self.assertRaises(FrozenInstanceError):
            self.result.total = 0

    def test_result_json_round_trip_preserves_exact_values(self):
        payload = json.loads(json.dumps(self.result.to_dict(), allow_nan=False))
        self.assertEqual(StakeholderScore.from_dict(payload), self.result)

    def test_invalid_score_values_are_rejected(self):
        for value in (-1, 101, float("nan"), float("inf"), True, "50", None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                replace(self.safety, score=value)
            with self.subTest(contribution=value), self.assertRaises(ValueError):
                replace(self.safety, contribution=value)
            with self.subTest(total=value), self.assertRaises(ValueError):
                replace(self.result, total=value)

    def test_unknown_or_missing_indicator_values_are_not_scored(self):
        for values in (
            {"unknown": 1},
            {"lane_departures_school_zone": None},
            {"lane_departures_school_zone": -1},
            {"lane_departures_school_zone": True},
            {"lane_departures_school_zone": 1.5},
            {"lane_departures_school_zone": float("nan")},
        ):
            with self.subTest(values=values), self.assertRaises(ValueError):
                replace(self.safety, indicator_values=values)
        zero = replace(self.safety, indicator_values={"lane_departures_school_zone": 0})
        self.assertEqual(zero.indicator_values["lane_departures_school_zone"], 0)

    def test_criterion_scores_must_match_exact_role_definition(self):
        changed_formula = replace(self.safety.definition, formula="scale(lane_departures, 5, 0)")
        for criteria in (
            [],
            [self.safety],
            [self.liveability, self.safety],
            [self.safety, self.safety],
            [replace(self.safety, definition=changed_formula), self.liveability],
        ):
            with self.subTest(criteria=criteria), self.assertRaises(ValueError):
                replace(self.result, criteria=criteria)

    def test_contributions_and_total_must_be_consistent(self):
        with self.assertRaises(ValueError):
            replace(self.result, total=65)
        with self.assertRaises(ValueError):
            replace(self.result, criteria=(
                replace(self.safety, contribution=39),
                replace(self.liveability, contribution=25),
            ))

    def test_zero_weight_does_not_contribute_to_total(self):
        role = replace(self.role, criteria=(
            replace(self.role.criteria[0], weight=4),
            replace(self.role.criteria[1], weight=0),
        ))
        result = StakeholderScore("run-1", role, [
            replace(self.safety, definition=role.criteria[0], contribution=self.safety.score),
            replace(self.liveability, definition=role.criteria[1], contribution=0),
        ], self.safety.score)
        self.assertEqual(result.criteria[1].score, 60)
        self.assertEqual(result.criteria[1].contribution, 0)

    def test_invalid_version_and_serialized_fields_are_rejected(self):
        payload = self.result.to_dict()
        for changes in (
            {"schemaVersion": 2}, {"schemaVersion": True},
            {"runId": ""}, {"criteria": {}}, {"unknown": 1},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                StakeholderScore.from_dict({**payload, **changes})
        del payload["role"]
        with self.assertRaises(ValueError):
            StakeholderScore.from_dict(payload)


if __name__ == "__main__":
    unittest.main()
