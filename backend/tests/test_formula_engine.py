"""Contract, arithmetic and security tests for the stakeholder formula engine."""

import math
import unittest
from unittest.mock import patch

from backend.score.stakeholder.catalogue import INDICATOR_CATALOGUE, Scope
from backend.score.stakeholder.formula_engine import (
    MAX_FORMULA_DEPTH,
    MAX_FORMULA_LENGTH,
    MAX_FORMULA_NODES,
    MAX_FORMULA_TOKENS,
    MAX_FUNCTION_ARGUMENTS,
    FormulaError,
    FormulaEvaluationError,
    FormulaValidationError,
    MissingIndicatorError,
    evaluate_formula,
    validate_formula,
)
from backend.score.stakeholder.models import IndicatorSet


class FormulaEngineTests(unittest.TestCase):
    def test_operator_precedence_and_associativity(self):
        for formula, expected in (
            ("2 + 3 * 4", 14),
            ("(2 + 3) * 4", 20),
            ("20 / 2 / 2", 5),
            ("10 - 3 - 2", 5),
            ("-(-5) + +2", 7),
            ("2 * -3 + 10", 4),
            (" 2.5e1 + .5 + 2. ", 27.5),
            ("2\n+\t3", 5),
        ):
            with self.subTest(formula=formula):
                self.assertEqual(evaluate_formula(formula, {}), expected)

    def test_scale_in_both_directions(self):
        for worst, best, samples in (
            (0, 10, [(-5, 0), (0, 0), (4, 40), (10, 100), (15, 100)]),
            (10, 0, [(15, 0), (10, 0), (6, 40), (0, 100), (-5, 100)]),
            (-10, 10, [(-10, 0), (0, 50), (10, 100)]),
        ):
            for value, expected in samples:
                with self.subTest(worst=worst, best=best, value=value):
                    self.assertAlmostEqual(
                        evaluate_formula(f"scale({value}, {worst}, {best})", {}),
                        expected,
                    )

    def test_scale_handles_finite_extreme_bounds(self):
        self.assertEqual(evaluate_formula("scale(0, -1e308, 1e308)", {}), 50)
        self.assertEqual(evaluate_formula("scale(0, 1e308, -1e308)", {}), 50)
        self.assertEqual(evaluate_formula("scale(1e308, -1e308, 0)", {}), 100)
        self.assertEqual(evaluate_formula("scale(-1e308, 0, 1e308)", {}), 0)

    def test_clamp_min_max_and_nested_functions(self):
        for formula, expected in (
            ("clamp(-5, 0, 20)", 0),
            ("clamp(25, 0, 20)", 20),
            ("clamp(8, 0, 20)", 8),
            ("clamp(8, 5, 5)", 5),
            ("min(5, 3, 10)", 3),
            ("max(5, 3, 10)", 10),
            ("min(7)", 7),
            ("max(-2) + 10", 8),
            ("max(min(4, 9), clamp(10, 0, 8))", 8),
            ("scale(max(2, 4), 0, min(10, 8))", 50),
        ):
            with self.subTest(formula=formula):
                self.assertEqual(evaluate_formula(formula, {}), expected)

    def test_only_final_score_is_normalized_and_not_rounded(self):
        for formula, expected in (
            ("-1", 0), ("101", 100), ("200 - 150", 50),
            ("(-20) + 30", 10), ("scale(50, 0, 100) * 2 - 25", 75),
            ("clamp(150, 100, 200) - 100", 50),
        ):
            with self.subTest(formula=formula):
                self.assertEqual(evaluate_formula(formula, {}), expected)
        self.assertAlmostEqual(evaluate_formula("100 / 3", {}), 100 / 3)

    def test_catalogue_references_are_validated_without_measurements(self):
        expected = frozenset(
            key for key, definition in INDICATOR_CATALOGUE.items()
            if Scope.FLEET in definition.scopes
        )
        self.assertTrue(expected)
        for key in expected:
            with self.subTest(key=key):
                self.assertEqual(validate_formula(key), frozenset({key}))
        self.assertEqual(
            validate_formula("scale(km_total, 0, 5) + km_total + idle_sec"),
            frozenset({"km_total", "idle_sec"}),
        )
        self.assertEqual(validate_formula("42"), frozenset())

    def test_unknown_indicator_and_unknown_function_are_rejected(self):
        for formula in ("not_an_indicator", "KM_TOTAL", "scale", "abs(km_total)",
                        "Scale(km_total, 0, 100)", "km_total(1)"):
            with self.subTest(formula=formula):
                with self.assertRaisesRegex(FormulaValidationError, "Unknown"):
                    validate_formula(formula)
                with self.assertRaises(FormulaValidationError):
                    evaluate_formula(formula, {"not_an_indicator": 1})

    def test_pilot_school_board_example_uses_real_indicator_snapshot(self):
        snapshot = IndicatorSet(
            run_id="run-1", source="simulation",
            fleet={"lane_departures_school_zone": 1, "passes_school_tiles": 8},
        )
        safety = evaluate_formula("scale(lane_departures_school_zone, 3, 0)", snapshot)
        liveability = evaluate_formula("scale(passes_school_tiles, 20, 0)", snapshot)
        self.assertAlmostEqual(safety, 200 / 3)
        self.assertAlmostEqual(liveability, 60)
        # The same stored measurement vector can be reloaded and rescored.
        reloaded = IndicatorSet.from_dict(snapshot.to_dict())
        self.assertEqual(
            evaluate_formula("scale(lane_departures_school_zone, 3, 0)", reloaded),
            safety,
        )

    def test_snapshot_uses_fleet_values_not_car_measurements(self):
        snapshot = IndicatorSet(
            run_id="run-2", source="simulation",
            fleet={"km_total": 10}, cars={"car-1": {"km_total": 4}},
        )
        self.assertEqual(evaluate_formula("km_total", snapshot), 10)
        with self.assertRaises(MissingIndicatorError):
            evaluate_formula("idle_sec", snapshot)

    def test_missing_is_not_zero_even_when_multiplied_by_zero(self):
        for values in ({}, {"km_total": None}):
            with self.subTest(values=values):
                with self.assertRaises(MissingIndicatorError) as context:
                    evaluate_formula("km_total * 0", values)
                self.assertEqual(context.exception.indicator, "km_total")
        self.assertEqual(evaluate_formula("km_total", {"km_total": 0}), 0)
        self.assertEqual(evaluate_formula("10", {"km_total": None}), 10)

    def test_non_numeric_and_non_finite_measurements_are_rejected(self):
        for value in (True, False, "3", [], {}, float("inf"), -math.inf, math.nan,
                      10 ** 400):
            with self.subTest(value=value):
                with self.assertRaisesRegex(FormulaEvaluationError, "finite number"):
                    evaluate_formula("km_total", {"km_total": value})
        for vector in (None, [], "not a mapping"):
            with self.subTest(vector=vector):
                with self.assertRaises(FormulaEvaluationError):
                    evaluate_formula("1", vector)

    def test_constant_errors_are_detected_before_evaluation(self):
        for formula, message in (
            ("1 / 0", "Division by zero"),
            ("km_total / (2 - 2)", "Division by zero"),
            ("scale(km_total, 2, 1+1)", "must be different"),
            ("clamp(km_total, 3, 2)", "lower bound"),
            ("1e309", "finite number"),
            ("max(km_total, 1e308*1e308)", "finite number"),
        ):
            with self.subTest(formula=formula):
                with self.assertRaisesRegex(FormulaValidationError, message):
                    validate_formula(formula)

    def test_value_dependent_errors_are_detected_at_evaluation(self):
        cases = (
            ("10 / km_total", {"km_total": 0}, "Division by zero"),
            ("10 / km_total", {"km_total": -0.0}, "Division by zero"),
            ("scale(1, km_total, 0)", {"km_total": 0}, "must be different"),
            ("clamp(1, km_total, 2)", {"km_total": 3}, "lower bound"),
            ("km_total * 1e308", {"km_total": 10}, "finite number"),
            ("1e308 / km_total", {"km_total": 1e-308}, "finite number"),
            ("min(km_total * 1e308, 100)", {"km_total": 10}, "finite number"),
        )
        for formula, values, message in cases:
            with self.subTest(formula=formula, values=values):
                self.assertTrue(validate_formula(formula))
                with self.assertRaisesRegex(FormulaEvaluationError, message):
                    evaluate_formula(formula, values)

    def test_malformed_formulas_have_clear_errors(self):
        for formula in (None, 42, "", " ", "1 +", "(1", "1)", "1 2", "2km_total",
                        "2(3)", "scale(1,2)", "scale(1,2,3,4)", "clamp()",
                        "min()", "max(1,)", "min(,1)", "min(1,,2)", "1, 2",
                        "1e", "0x10", "1_000", "1.2.3"):
            with self.subTest(formula=formula):
                with self.assertRaises(FormulaValidationError) as context:
                    validate_formula(formula)
                self.assertTrue(str(context.exception))

    def test_disallowed_python_expressions_and_operators(self):
        for formula in (
            "__import__('os')", "open('/tmp/formula-engine-test')", "import os",
            "os.system('id')", "eval('1')", "exec('1')",
            "km_total.__class__", "km_total[0]", "globals()", "getattr(km_total, 'x')",
            "lambda: 1", "[x for x in (1, 2)]", "{'x': 1}", "(1, 2)",
            "True", "False", "None", "1j", "1**2", "1//2", "1%2",
            "1 < 2", "1 == 2", "1 and 2", "1 if 2 else 3", "x=1",
            "1; 2", "1 #comment", "2|3", "１", "scale(1, best=2, worst=0)",
            "max(*km_total)", "1\\\n+2", "km_total\x00",
        ):
            with self.subTest(formula=formula):
                with self.assertRaises(FormulaValidationError):
                    validate_formula(formula)
                with self.assertRaises(FormulaValidationError):
                    evaluate_formula(formula, {"km_total": 1})

    def test_evaluation_does_not_call_python_code_execution_builtins(self):
        with patch("builtins.eval", side_effect=AssertionError("eval called")), patch(
            "builtins.exec", side_effect=AssertionError("exec called")
        ):
            self.assertEqual(evaluate_formula("scale(km_total, 0, 10)", {"km_total": 5}), 50)
            with self.assertRaises(FormulaValidationError):
                evaluate_formula("__import__('os')", {})

    def test_size_limits(self):
        self.assertEqual(
            evaluate_formula("1" + " " * (MAX_FORMULA_LENGTH - 1), {}), 1
        )
        cases = (
            ("1" + " " * MAX_FORMULA_LENGTH, "characters"),
            ("+".join(["1"] * (MAX_FORMULA_TOKENS // 2 + 1)), "tokens"),
            ("(" * MAX_FORMULA_DEPTH + "1" + ")" * MAX_FORMULA_DEPTH, "nesting depth"),
            ("-" * MAX_FORMULA_DEPTH + "1", "nesting depth"),
            ("+".join(["1"] * (MAX_FORMULA_DEPTH + 1)), "expression depth"),
            ("max(" + ",".join(["-" * 15 + "1"] * (MAX_FORMULA_NODES // 16 + 1)) + ")",
             "expression nodes"),
            ("max(" + ",".join(["1"] * (MAX_FUNCTION_ARGUMENTS + 1)) + ")", "arguments"),
        )
        for formula, message in cases:
            with self.subTest(message=message):
                with self.assertRaisesRegex(FormulaValidationError, message):
                    validate_formula(formula)
        self.assertEqual(
            evaluate_formula("max(" + ",".join(["1"] * MAX_FUNCTION_ARGUMENTS) + ")", {}),
            1,
        )
        self.assertEqual(
            evaluate_formula("(" * (MAX_FORMULA_DEPTH - 1) + "1" + ")" * (MAX_FORMULA_DEPTH - 1), {}),
            1,
        )

    def test_determinism_and_no_mutation(self):
        data = {"km_total": 3.2, "packages_delivered": 7, "unused": math.inf}
        before = dict(data)
        formula = "scale(packages_delivered / km_total, 0, 3) + 5"
        first = evaluate_formula(formula, data)
        for _ in range(10):
            self.assertEqual(evaluate_formula(formula, data), first)
        self.assertEqual(data, before)
        self.assertTrue(0 <= first <= 100)

    def test_validation_and_evaluation_errors_share_base_type(self):
        self.assertTrue(issubclass(FormulaValidationError, FormulaError))
        self.assertTrue(issubclass(FormulaEvaluationError, FormulaError))
        self.assertTrue(issubclass(MissingIndicatorError, FormulaEvaluationError))


if __name__ == "__main__":
    unittest.main()
