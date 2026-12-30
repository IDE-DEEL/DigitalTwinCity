"""Contract and integration tests for independent stakeholder calculations."""

import json
import math
import unittest
from dataclasses import FrozenInstanceError, replace
from types import SimpleNamespace
from unittest.mock import patch

from backend.digital_sim.service.simulation_indicator_source import (
    SimulationIndicatorSource,
    SimulationTariffs,
)
from backend.score.stakeholder.catalogue import CRITERION_CATALOGUE
from backend.score.stakeholder.definitions import CriterionFormula, StakeholderRole
from backend.score.stakeholder.formula_engine import evaluate_formula
from backend.score.stakeholder.models import IndicatorSet
from backend.score.stakeholder.results import CriterionScore, StakeholderFailure, StakeholderScore
from backend.score.stakeholder.stakeholder_calculator import (
    StakeholderCalculationError,
    StakeholderCalculator,
)


def criterion(criterion_id, formula, weight=1, why="Reason"):
    return CriterionFormula(criterion_id, formula, weight, why)


class StakeholderCalculatorTests(unittest.TestCase):
    def setUp(self):
        self.calculator = StakeholderCalculator()
        self.snapshot = IndicatorSet(
            "run-1", "simulation",
            fleet={
                "lane_departures_school_zone": 1,
                "passes_school_tiles": 8,
                "lane_departures": 2,
                "km_total": 5,
                "packages_delivered": 12,
                "idle_sec": 0,
            },
            cars={"car-1": {"km_total": 2}},
        )
        self.school = StakeholderRole(
            "School board",
            [
                criterion("road_safety", "scale(lane_departures_school_zone, 3, 0)", 60, "Safety"),
                criterion("liveability", "scale(passes_school_tiles, 20, 0)", 40, "Traffic near school"),
            ],
            author="Team 3",
        )

    def test_design_example_uses_real_formula_engine(self):
        with patch(
            "backend.score.stakeholder.stakeholder_calculator.evaluate_formula",
            wraps=evaluate_formula,
        ) as engine:
            result = self.calculator.calculate(self.school, self.snapshot)

        self.assertIsInstance(result, StakeholderScore)
        self.assertEqual(result.run_id, "run-1")
        self.assertEqual(result.role, self.school)
        self.assertAlmostEqual(result.total, 64)
        self.assertAlmostEqual(result.criteria[0].score, 200 / 3)
        self.assertAlmostEqual(result.criteria[0].contribution, 40)
        self.assertEqual(result.criteria[1].score, 60)
        self.assertAlmostEqual(result.criteria[1].contribution, 24)
        self.assertEqual(engine.call_count, 2)
        for call, definition in zip(engine.call_args_list, self.school.criteria, strict=True):
            self.assertEqual(call.args[0], definition.formula)
            self.assertIs(call.args[1], self.snapshot)

    def test_normalization_is_relative_not_percentage_based(self):
        for weights in ((2, 3), (20, 30), (0.2, 0.3), (2e-300, 3e-300), (2e300, 3e300)):
            with self.subTest(weights=weights):
                role = StakeholderRole("Weighted", [
                    criterion("road_safety", "60", weights[0]),
                    criterion("liveability", "20", weights[1]),
                ])
                result = self.calculator.calculate(role, self.snapshot)
                self.assertAlmostEqual(role.normalized_weights[0], 0.4)
                self.assertAlmostEqual(role.normalized_weights[1], 0.6)
                self.assertAlmostEqual(math.fsum(role.normalized_weights), 1)
                self.assertAlmostEqual(result.total, 36)
                self.assertAlmostEqual(result.criteria[0].contribution, 24)
                self.assertAlmostEqual(result.criteria[1].contribution, 12)
                self.assertEqual(tuple(c.weight for c in role.criteria), weights)

    def test_one_positive_weight_and_zero_weight_criteria(self):
        role = StakeholderRole("Weighted", [
            criterion("road_safety", "70", 3),
            criterion("liveability", "100", 0),
        ])
        result = self.calculator.calculate(role, self.snapshot)
        self.assertEqual(result.total, 70)
        self.assertEqual(result.criteria[0].normalized_weight, 1)
        self.assertEqual(result.criteria[1].normalized_weight, 0)
        self.assertEqual(result.criteria[1].score, 100)
        self.assertEqual(result.criteria[1].contribution, 0)

    def test_every_catalogue_criterion_can_be_selected(self):
        role = StakeholderRole("All criteria", [
            criterion(criterion_id, "55", index + 1)
            for index, criterion_id in enumerate(CRITERION_CATALOGUE)
        ])
        result = self.calculator.calculate(role, self.snapshot)
        self.assertEqual(len(result.criteria), len(CRITERION_CATALOGUE))
        self.assertAlmostEqual(result.total, 55)
        self.assertEqual(tuple(c.definition for c in result.criteria), role.criteria)

    def test_scores_and_contributions_are_bounded(self):
        for formula, expected in (("-200", 0), ("200", 100), ("50", 50)):
            with self.subTest(formula=formula):
                role = StakeholderRole("Bounds", [
                    criterion(key, formula, i + 1)
                    for i, key in enumerate(CRITERION_CATALOGUE)
                ])
                result = self.calculator.calculate(role, self.snapshot)
                self.assertAlmostEqual(result.total, expected)
                self.assertTrue(0 <= result.total <= 100)
                self.assertTrue(all(0 <= c.score <= 100 for c in result.criteria))
                self.assertTrue(all(0 <= c.contribution <= 100 for c in result.criteria))
                self.assertAlmostEqual(result.total, math.fsum(c.contribution for c in result.criteria))

    def test_rounding_is_not_applied_to_individual_scores(self):
        role = StakeholderRole("Precision", [
            criterion("road_safety", "100/3", 1),
            criterion("liveability", "100/7", 2),
        ])
        result = self.calculator.calculate(role, self.snapshot)
        self.assertEqual(result.criteria[0].score, 100/3)
        self.assertEqual(result.criteria[1].score, 100/7)
        self.assertAlmostEqual(result.total, (100/3 + 2 * 100/7)/3)

    def test_breakdown_preserves_exact_definition_and_only_referenced_values(self):
        role = StakeholderRole("Detail", [
            criterion("road_safety", "km_total + km_total + lane_departures", 4, "Explain"),
            criterion("liveability", "42", 1),
        ])
        result = self.calculator.calculate(role, self.snapshot)
        data = result.to_dict()
        first, second = data["criteria"]
        self.assertEqual(first["criterion"], "road_safety")
        self.assertEqual(first["value"], role.criteria[0].value)
        self.assertEqual(first["formula"], role.criteria[0].formula)
        self.assertEqual(first["why"], "Explain")
        self.assertEqual(first["weight"], 4)
        self.assertEqual(first["normalizedWeight"], 0.8)
        self.assertEqual(first["indicatorValues"], {"km_total": 5, "lane_departures": 2})
        self.assertEqual(first["score"], 12)
        self.assertAlmostEqual(first["contribution"], 9.6)
        self.assertEqual(second["indicatorValues"], {})
        self.assertEqual(second["normalizedWeight"], 0.2)
        self.assertEqual(data["runId"], self.snapshot.run_id)
        self.assertEqual(data["role"], role.to_dict())

    def test_result_round_trip_and_old_result_compatibility(self):
        result = self.calculator.calculate(self.school, self.snapshot)
        data = json.loads(json.dumps(result.to_dict(), allow_nan=False))
        self.assertEqual(StakeholderScore.from_dict(data), result)
        for item in data["criteria"]:
            del item["normalizedWeight"]
        restored = StakeholderScore.from_dict(data)
        self.assertEqual(restored, result)
        self.assertEqual(restored.criteria[0].normalized_weight, 0.6)

    def test_invalid_normalized_weights_in_result_are_rejected(self):
        result = self.calculator.calculate(self.school, self.snapshot)
        for value in (None, True, "0.6", -0.5, 1.1, math.nan, math.inf, 0.8):
            with self.subTest(value=value):
                payload = result.to_dict()
                payload["criteria"][0]["normalizedWeight"] = value
                with self.assertRaises(ValueError):
                    StakeholderScore.from_dict(payload)

    def test_definition_model_rejects_invalid_selection_and_weights(self):
        for value in (-1, True, "3", math.inf, math.nan, 10**400):
            with self.subTest(value=value), self.assertRaises(ValueError):
                criterion("road_safety", "50", value)
        for args in (("not_known", "50", 1, "Reason"),
                     ("road_safety", "", 1, "Reason"),
                     ("road_safety", "50", 1, " ")):
            with self.subTest(args=args), self.assertRaises(ValueError):
                criterion(*args)
        for choices in ([], [self.school.criteria[0]] * 2,
                        [replace(c, weight=0) for c in self.school.criteria],
                        [replace(c, weight=1e308) for c in self.school.criteria]):
            with self.subTest(choices=choices), self.assertRaises(ValueError):
                StakeholderRole("Invalid", choices)

    def test_invalid_calculator_inputs_are_clear(self):
        for role in (None, {}, "school"):
            with self.subTest(role=role), self.assertRaises(StakeholderCalculationError) as error:
                self.calculator.calculate(role, self.snapshot)
            self.assertEqual(error.exception.stage, "definition")
        with self.assertRaises(StakeholderCalculationError) as error:
            self.calculator.calculate(self.school, {})
        self.assertEqual(error.exception.stage, "indicators")

    def test_validate_role_returns_references_before_any_evaluation(self):
        self.assertEqual(self.calculator.validate_role(self.school), (
            frozenset({"lane_departures_school_zone"}), frozenset({"passes_school_tiles"}),
        ))
        for invalid in ("unknown(1)", "not_an_indicator", "1/0", "scale(1,2,2)"):
            role = replace(self.school, criteria=(
                self.school.criteria[0], replace(self.school.criteria[1], formula=invalid)
            ))
            with self.subTest(invalid=invalid), patch(
                "backend.score.stakeholder.stakeholder_calculator.evaluate_formula",
                side_effect=AssertionError("Must validate all formulas before evaluation."),
            ):
                with self.assertRaises(StakeholderCalculationError) as error:
                    self.calculator.calculate(role, self.snapshot)
                self.assertEqual(error.exception.stage, "formula")
                self.assertEqual(error.exception.stakeholder, self.school.name)
                self.assertEqual(error.exception.criterion, "liveability")

    def test_missing_indicator_prevents_entire_result_including_zero_weight(self):
        for weight in (0, 3):
            with self.subTest(weight=weight):
                role = StakeholderRole("Incomplete", [
                    criterion("road_safety", "75", 1),
                    criterion("liveability", "km_residential * 0", weight),
                ])
                with self.assertRaises(StakeholderCalculationError) as error:
                    self.calculator.calculate(role, self.snapshot)
                self.assertEqual(error.exception.stage, "evaluation")
                self.assertEqual(error.exception.criterion, "liveability")
                self.assertEqual(error.exception.indicator, "km_residential")
                self.assertIn("Missing value", str(error.exception))

    def test_measured_zero_is_valid_but_missing_is_not(self):
        role = StakeholderRole("Idle", [criterion("traffic_congestion", "scale(idle_sec, 10, 0)")])
        self.assertEqual(self.calculator.calculate(role, self.snapshot).total, 100)
        missing = IndicatorSet("missing", "simulation")
        with self.assertRaises(StakeholderCalculationError):
            self.calculator.calculate(role, missing)

    def test_value_dependent_arithmetic_errors_do_not_become_scores(self):
        for formula in ("1/idle_sec", "scale(1, idle_sec, 0)",
                        "clamp(1, km_total, 2)", "km_total * 1e308"):
            with self.subTest(formula=formula):
                role = StakeholderRole("Invalid", [criterion("road_safety", formula)])
                with self.assertRaises(StakeholderCalculationError) as error:
                    self.calculator.calculate(role, self.snapshot)
                self.assertEqual(error.exception.stage, "evaluation")
                self.assertEqual(error.exception.criterion, "road_safety")
                self.assertIsNone(error.exception.indicator)

    def test_batch_is_independent_and_preserves_input_order_and_equal_names(self):
        mobility = StakeholderRole("School board", [
            criterion("road_safety", "scale(lane_departures, 10, 0)")
        ])
        missing = StakeholderRole("Unknown measurements", [
            criterion("liveability", "km_residential")
        ])
        invalid = StakeholderRole("Invalid formula", [
            criterion("road_safety", "unknown(1)")
        ])
        outcomes = self.calculator.calculate_many(
            iter([self.school, missing, mobility, invalid, None, self.school]), self.snapshot
        )
        self.assertEqual(len(outcomes), 6)
        first, bad_measurement, second, bad_formula, bad_role, repeated = outcomes
        self.assertIsInstance(first, StakeholderScore)
        self.assertAlmostEqual(first.total, 64)
        self.assertIsInstance(second, StakeholderScore)
        self.assertAlmostEqual(second.total, 80)
        self.assertEqual(first.role.name, second.role.name)
        self.assertEqual(first.run_id, second.run_id)
        self.assertEqual(first, repeated)
        for failure, stage in ((bad_measurement, "evaluation"), (bad_formula, "formula"),
                               (bad_role, "definition")):
            self.assertIsInstance(failure, StakeholderFailure)
            self.assertEqual(failure.stage, stage)
            self.assertEqual(failure.run_id, self.snapshot.run_id)
            self.assertFalse(hasattr(failure, "total"))
        self.assertEqual(bad_measurement.indicator, "km_residential")
        self.assertEqual(bad_formula.criterion, "road_safety")
        self.assertEqual(self.calculator.calculate_many([], self.snapshot), ())

    def test_batch_invalid_shared_snapshot_is_a_request_level_failure(self):
        with self.assertRaises(StakeholderCalculationError) as error:
            self.calculator.calculate_many([self.school], None)
        self.assertEqual(error.exception.stage, "indicators")

    def test_batch_does_not_hide_unexpected_programming_errors(self):
        with patch(
            "backend.score.stakeholder.stakeholder_calculator.evaluate_formula",
            side_effect=RuntimeError("Unexpected internal error"),
        ):
            with self.assertRaisesRegex(RuntimeError, "Unexpected internal error"):
                self.calculator.calculate_many([self.school], self.snapshot)

    def test_measurements_and_roles_are_immutable_and_calculation_is_deterministic(self):
        before = self.snapshot.to_dict()
        role_before = self.school.to_dict()
        expected = self.calculator.calculate(self.school, self.snapshot)
        for _ in range(5):
            self.assertEqual(self.calculator.calculate(self.school, self.snapshot), expected)
        exported = expected.to_dict()
        exported["criteria"][0]["indicatorValues"]["lane_departures_school_zone"] = 100
        exported["role"]["criteria"][0]["weight"] = 0
        self.assertEqual(expected.criteria[0].indicator_values["lane_departures_school_zone"], 1)
        with self.assertRaises(TypeError):
            expected.criteria[0].indicator_values["lane_departures_school_zone"] = 3
        with self.assertRaises(FrozenInstanceError):
            expected.total = 0
        self.assertEqual(self.snapshot.to_dict(), before)
        self.assertEqual(self.school.to_dict(), role_before)

    def test_me10_measurement_adapter_and_me11_engine_integrate(self):
        model = SimpleNamespace(agents=[
            SimpleNamespace(id=1, distance_travelled_km=2, packages_delivered=4,
                            time_idle_seconds=0, initial_state_of_charge=100,
                            state_of_charge=90, lane_departures=1),
            SimpleNamespace(id=2, distance_travelled_km=3, packages_delivered=6,
                            time_idle_seconds=0, initial_state_of_charge=80,
                            state_of_charge=70, lane_departures=2),
        ], houses={})
        snapshot = SimulationIndicatorSource(
            model, tariffs=SimulationTariffs(2, 5)
        ).collect_indicators("collected-run")
        role = StakeholderRole("Logistics", [
            criterion("service_level", "scale(packages_delivered, 0, 20)", 3),
            criterion("cost_effectiveness", "scale(revenue_eur - cost_eur, 0, 50)", 1),
        ])
        before = snapshot.to_dict()
        result = self.calculator.calculate(role, snapshot)
        self.assertEqual(result.run_id, "collected-run")
        self.assertEqual(result.criteria[0].score, 50)
        self.assertEqual(result.criteria[1].score, 80)
        self.assertEqual(result.criteria[1].indicator_values, {"revenue_eur": 50, "cost_eur": 10})
        self.assertAlmostEqual(result.total, 57.5)
        self.assertEqual(snapshot.to_dict(), before)
        self.assertEqual(model.agents[0].packages_delivered, 4)
        # A saved snapshot can be scored again without accessing the model.
        self.assertEqual(
            self.calculator.calculate(role, IndicatorSet.from_dict(before)), result
        )


if __name__ == "__main__":
    unittest.main()
