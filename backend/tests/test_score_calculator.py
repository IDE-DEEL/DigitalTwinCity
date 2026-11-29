
import unittest
from dataclasses import replace

from backend.score.models import TripData, Weights
from backend.score.scoreCalculator import (
    clamp,
    calculate_route_penalty,
    score_environment,
    score_economic,
    score_social,
    score_energy,
    score_safety,
    score_maintenance,
    calculate_score,
)


class ScoreCalculatorTests(unittest.TestCase):
    """Unit tests for the autonomous vehicle scoring system."""

    def setUp(self):
        """Create independent test data for each test."""
        self.trip = TripData(
            co2_emission_g_per_km=60.0,
            distance_km=10.0,
            cost_per_km=2.0,
            revenue_per_package=100.0,
            start_budget=100.0,
            budget_spent=20.0,
            is_rush_hour=False,
            soc_start_pct=100.0,
            soc_end_pct=80.0,
            pid_crash_value=0.0,
            is_wrong_way=False,
            idle_time_sec=0.0,
            speed_value=50.0,
            pid_wear_value=0.0,
        )

        self.weights = Weights(
            environment=1.0,
            economic=1.0,
            social=1.0,
            energy=1.0,
            safety=1.0,
            maintenance=1.0,
            rush_penalty=25.0,
        )

    # ── Helper functions ──────────────────────────────────

    def test_clamp_keeps_values_within_score_boundaries(self):
        """Ensure values remain within the default score range."""
        cases = [
            (-10.0, 0.0),
            (0.0, 0.0),
            (50.0, 50.0),
            (100.0, 100.0),
            (150.0, 100.0),
        ]

        for value, expected in cases:
            with self.subTest(value=value):
                self.assertEqual(clamp(value), expected)

    def test_clamp_supports_custom_boundaries(self):
        """Ensure custom minimum and maximum values are supported."""
        self.assertEqual(clamp(-5.0, 0.0, 20.0), 0.0)
        self.assertEqual(clamp(10.0, 0.0, 20.0), 10.0)
        self.assertEqual(clamp(30.0, 0.0, 20.0), 20.0)

    def test_route_penalty_scales_with_distance(self):
        """Ensure route penalties increase linearly and are capped."""
        cases = [
            (-10.0, 0.0),
            (0.0, 0.0),
            (25.0, 20.0),
            (50.0, 40.0),
            (100.0, 40.0),
        ]

        for distance, expected in cases:
            with self.subTest(distance=distance):
                self.assertAlmostEqual(
                    calculate_route_penalty(distance, 40.0),
                    expected,
                )

    # ── Environment ───────────────────────────────────────

    def test_environment_score_decreases_with_emissions(self):
        """Verify the conversion from emissions to a score."""
        cases = [
            (0.0, 100.0),
            (60.0, 80.0),
            (150.0, 50.0),
            (300.0, 0.0),
            (450.0, 0.0),
        ]

        for emissions, expected in cases:
            with self.subTest(emissions=emissions):
                trip = replace(
                    self.trip,
                    co2_emission_g_per_km=emissions,
                )

                self.assertAlmostEqual(
                    score_environment(trip),
                    expected,
                )

    def test_environment_score_applies_route_penalty(self):
        """Verify the environmental route penalty."""
        self.assertAlmostEqual(
            score_environment(self.trip, 25.0),
            60.0,
        )

        self.assertAlmostEqual(
            score_environment(self.trip, 100.0),
            40.0,
        )

    # ── Economic ──────────────────────────────────────────

    def test_economic_score_combines_profit_and_budget(self):
        """Verify the weighted profit and budget calculation."""
        trip = replace(
            self.trip,
            budget_spent=50.0,
        )

        # Profit score: 80, budget score: 50.
        # Combined score: 0.6 * 80 + 0.4 * 50 = 68.
        self.assertAlmostEqual(
            score_economic(trip),
            68.0,
        )

    def test_economic_score_handles_negative_profit(self):
        """Ensure a financial loss cannot produce a negative profit score."""
        trip = replace(
            self.trip,
            distance_km=100.0,
        )

        # Profit score: 0, budget score: 80.
        self.assertAlmostEqual(
            score_economic(trip),
            32.0,
        )

    def test_economic_score_handles_zero_revenue(self):
        """Ensure zero revenue does not cause division by zero."""
        trip = replace(
            self.trip,
            revenue_per_package=0.0,
        )

        self.assertAlmostEqual(
            score_economic(trip),
            32.0,
        )

    def test_economic_score_handles_zero_start_budget(self):
        """Ensure zero starting budget does not cause division by zero."""
        trip = replace(
            self.trip,
            start_budget=0.0,
        )

        self.assertAlmostEqual(
            score_economic(trip),
            48.0,
        )

    def test_economic_score_handles_exceeded_budget(self):
        """Ensure spending beyond the budget produces no budget points."""
        trip = replace(
            self.trip,
            budget_spent=150.0,
        )

        self.assertAlmostEqual(
            score_economic(trip),
            48.0,
        )

    def test_economic_score_applies_route_penalty(self):
        """Verify the economic route penalty."""
        self.assertAlmostEqual(
            score_economic(self.trip, 25.0),
            65.0,
        )

        self.assertAlmostEqual(
            score_economic(self.trip, 100.0),
            50.0,
        )

    # ── Social ────────────────────────────────────────────

    def test_social_score_without_rush_hour(self):
        """Ensure no penalty is applied outside rush hour."""
        self.assertEqual(
            score_social(self.trip, self.weights),
            100.0,
        )

    def test_social_score_applies_configured_rush_penalty(self):
        """Ensure the configured rush hour penalty is applied."""
        trip = replace(
            self.trip,
            is_rush_hour=True,
        )

        self.assertEqual(
            score_social(trip, self.weights),
            75.0,
        )

    def test_social_score_supports_zero_penalty(self):
        """Ensure rush hour can be disabled as a scoring penalty."""
        trip = replace(
            self.trip,
            is_rush_hour=True,
        )

        weights = replace(
            self.weights,
            rush_penalty=0.0,
        )

        self.assertEqual(
            score_social(trip, weights),
            100.0,
        )

    def test_social_score_cannot_be_negative(self):
        """Ensure excessive penalties are clamped to zero."""
        trip = replace(
            self.trip,
            is_rush_hour=True,
        )

        weights = replace(
            self.weights,
            rush_penalty=150.0,
        )

        self.assertEqual(
            score_social(trip, weights),
            0.0,
        )

    # ── Energy ────────────────────────────────────────────

    def test_energy_score_reflects_relative_battery_usage(self):
        """Verify battery usage relative to the starting charge."""
        cases = [
            (100.0, 100.0, 100.0),
            (100.0, 80.0, 80.0),
            (50.0, 40.0, 80.0),
            (50.0, 20.0, 40.0),
            (100.0, 0.0, 0.0),
        ]

        for start, end, expected in cases:
            with self.subTest(start=start, end=end):
                trip = replace(
                    self.trip,
                    soc_start_pct=start,
                    soc_end_pct=end,
                )

                self.assertAlmostEqual(
                    score_energy(trip),
                    expected,
                )

    def test_energy_score_handles_empty_starting_battery(self):
        """Ensure an empty starting battery does not cause division by zero."""
        trip = replace(
            self.trip,
            soc_start_pct=0.0,
            soc_end_pct=0.0,
        )

        self.assertEqual(
            score_energy(trip),
            0.0,
        )

    def test_energy_score_is_capped_at_maximum(self):
        """Ensure increased battery charge cannot exceed 100 points."""
        trip = replace(
            self.trip,
            soc_start_pct=50.0,
            soc_end_pct=100.0,
        )

        self.assertEqual(
            score_energy(trip),
            100.0,
        )

    def test_energy_score_applies_route_penalty(self):
        """Verify the energy route penalty."""
        self.assertAlmostEqual(
            score_energy(self.trip, 25.0),
            67.5,
        )

        self.assertAlmostEqual(
            score_energy(self.trip, 100.0),
            55.0,
        )

    # ── Safety ────────────────────────────────────────────

    def test_safety_score_without_violations(self):
        """Ensure safe driving produces the maximum score."""
        self.assertEqual(
            score_safety(self.trip),
            100.0,
        )

    def test_safety_score_applies_pid_penalty(self):
        """Verify PID penalties and their maximum deduction."""
        cases = [
            (0.0, 100.0),
            (5.0, 60.0),
            (10.0, 20.0),
            (20.0, 20.0),
        ]

        for pid_value, expected in cases:
            with self.subTest(pid_value=pid_value):
                trip = replace(
                    self.trip,
                    pid_crash_value=pid_value,
                )

                self.assertAlmostEqual(
                    score_safety(trip),
                    expected,
                )

    def test_safety_score_applies_wrong_way_penalty(self):
        """Verify the fixed wrong-way driving penalty."""
        trip = replace(
            self.trip,
            is_wrong_way=True,
        )

        self.assertEqual(
            score_safety(trip),
            70.0,
        )

    def test_safety_score_applies_idle_time_penalty(self):
        """Verify idle time penalties and their maximum deduction."""
        cases = [
            (0.0, 100.0),
            (60.0, 90.0),
            (120.0, 80.0),
            (240.0, 80.0),
        ]

        for idle_time, expected in cases:
            with self.subTest(idle_time=idle_time):
                trip = replace(
                    self.trip,
                    idle_time_sec=idle_time,
                )

                self.assertAlmostEqual(
                    score_safety(trip),
                    expected,
                )

    def test_safety_score_combines_multiple_penalties(self):
        """Ensure independent safety penalties are combined."""
        trip = replace(
            self.trip,
            pid_crash_value=5.0,
            is_wrong_way=True,
            idle_time_sec=60.0,
        )

        # 100 - 40 PID - 30 wrong-way - 10 idle = 20.
        self.assertAlmostEqual(
            score_safety(trip),
            20.0,
        )

    def test_safety_score_cannot_be_negative(self):
        """Ensure combined safety penalties cannot exceed the score range."""
        trip = replace(
            self.trip,
            pid_crash_value=10.0,
            is_wrong_way=True,
            idle_time_sec=120.0,
        )

        self.assertEqual(
            score_safety(trip),
            0.0,
        )

    # ── Maintenance ───────────────────────────────────────

    def test_maintenance_score_reflects_speed(self):
        """Verify the speed-based maintenance component."""
        cases = [
            (0.0, 100.0),
            (50.0, 85.0),
            (100.0, 70.0),
        ]

        for speed, expected in cases:
            with self.subTest(speed=speed):
                trip = replace(
                    self.trip,
                    speed_value=speed,
                )

                self.assertAlmostEqual(
                    score_maintenance(trip),
                    expected,
                )

    def test_maintenance_score_reflects_pid_wear(self):
        """Verify the PID-based maintenance component."""
        cases = [
            (0.0, 85.0),
            (0.5, 60.0),
            (1.0, 35.0),
        ]

        for wear, expected in cases:
            with self.subTest(wear=wear):
                trip = replace(
                    self.trip,
                    pid_wear_value=wear,
                )

                self.assertAlmostEqual(
                    score_maintenance(trip),
                    expected,
                )

    def test_maintenance_score_applies_route_penalty(self):
        """Verify the maintenance route penalty."""
        self.assertAlmostEqual(
            score_maintenance(self.trip, 25.0),
            75.0,
        )

        self.assertAlmostEqual(
            score_maintenance(self.trip, 100.0),
            65.0,
        )

    # ── Total score ───────────────────────────────────────

    def test_total_score_with_equal_weights(self):
        """Verify all category scores and the weighted total."""
        result = calculate_score(
            self.trip,
            self.weights,
        )

        self.assertEqual(result, {
            "environment": 80.0,
            "economic": 80.0,
            "social": 100.0,
            "energy": 80.0,
            "safety": 100.0,
            "maintenance": 85.0,
            "total": 87.5,
        })

    def test_total_score_respects_relative_weights(self):
        """Ensure categories with higher weights have more influence."""
        weights = Weights(
            environment=1.0,
            economic=0.0,
            social=3.0,
            energy=0.0,
            safety=0.0,
            maintenance=0.0,
            rush_penalty=25.0,
        )

        result = calculate_score(self.trip, weights)

        # (1 * 80 + 3 * 100) / 4 = 95.
        self.assertEqual(
            result["total"],
            95.0,
        )

    def test_total_score_is_independent_of_weight_scale(self):
        """Ensure only the relative ratios between weights matter."""
        scaled_weights = Weights(
            environment=10.0,
            economic=10.0,
            social=10.0,
            energy=10.0,
            safety=10.0,
            maintenance=10.0,
            rush_penalty=25.0,
        )

        self.assertEqual(
            calculate_score(self.trip, self.weights),
            calculate_score(self.trip, scaled_weights),
        )

    def test_total_score_handles_zero_weights(self):
        """Ensure zero category weights do not cause division by zero."""
        weights = Weights(
            environment=0.0,
            economic=0.0,
            social=0.0,
            energy=0.0,
            safety=0.0,
            maintenance=0.0,
            rush_penalty=25.0,
        )

        result = calculate_score(self.trip, weights)

        self.assertEqual(result["total"], 0.0)
        self.assertEqual(result["environment"], 80.0)

    def test_total_score_includes_optional_car_id(self):
        """Ensure a provided car identifier is included in the result."""
        result = calculate_score(
            self.trip,
            self.weights,
            car_id="auto_A",
        )

        self.assertEqual(
            result["car_id"],
            "auto_A",
        )

    def test_total_score_excludes_missing_car_id(self):
        """Ensure no car identifier is returned when none is provided."""
        result = calculate_score(
            self.trip,
            self.weights,
        )

        self.assertNotIn("car_id", result)

    def test_total_score_applies_route_penalties_with_car_id(self):
        """Verify route penalties affect only route-aware categories."""
        result = calculate_score(
            self.trip,
            self.weights,
            car_id="auto_A",
            route_length_km=25.0,
        )

        self.assertEqual(result, {
            "car_id": "auto_A",
            "environment": 60.0,
            "economic": 65.0,
            "social": 100.0,
            "energy": 67.5,
            "safety": 100.0,
            "maintenance": 75.0,
            "total": 77.92,
        })

    def test_total_score_ignores_route_without_car_id(self):
        """Preserve the current route handling for generic scores."""
        result = calculate_score(
            self.trip,
            self.weights,
            route_length_km=25.0,
        )

        expected = calculate_score(
            self.trip,
            self.weights,
        )

        self.assertEqual(result, expected)

    def test_total_score_rounds_results_to_two_decimals(self):
        """Ensure returned scores are rounded to two decimal places."""
        trip = replace(
            self.trip,
            co2_emission_g_per_km=2.0,
        )

        result = calculate_score(
            trip,
            self.weights,
        )

        self.assertEqual(result["environment"], 99.33)
        self.assertEqual(result["total"], 90.72)

    def test_all_scores_remain_within_valid_boundaries(self):
        """Ensure extreme input values cannot exceed the score range."""
        trip = replace(
            self.trip,
            co2_emission_g_per_km=1000.0,
            distance_km=1000.0,
            revenue_per_package=0.0,
            budget_spent=1000.0,
            soc_end_pct=0.0,
            pid_crash_value=100.0,
            is_wrong_way=True,
            idle_time_sec=1000.0,
            speed_value=100.0,
            pid_wear_value=1.0,
        )

        result = calculate_score(
            trip,
            self.weights,
            car_id="auto_A",
            route_length_km=1000.0,
        )

        for category, value in result.items():
            if category == "car_id":
                continue

            with self.subTest(category=category):
                self.assertGreaterEqual(value, 0.0)
                self.assertLessEqual(value, 100.0)


if __name__ == "__main__":
    unittest.main()
