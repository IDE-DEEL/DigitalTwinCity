from dataclasses import replace
import unittest

from backend.score.config import ADVANCED_CONFIG, TRIP, WEIGHTS
from backend.score.scoreCalculator import calculate_score


class TestAdvancedCalculation(unittest.TestCase):
    def test_explicit_defaults_match_implicit_defaults(self):
        for car_id, distance in [(None, None), ('car', 25), ('car', 100)]:
            with self.subTest(car_id=car_id, distance=distance):
                self.assertEqual(calculate_score(TRIP, WEIGHTS, car_id, distance),
                                 calculate_score(TRIP, WEIGHTS, car_id, distance,
                                                 advanced_config=ADVANCED_CONFIG))

    def test_custom_parameters(self):
        trip = replace(TRIP, co2_emission_g_per_km=60, is_wrong_way=True,
                       idle_time_sec=60, pid_crash_value=2, speed_value=50,
                       pid_wear_value=0.2)
        cases = [
            ('environment', {'co2_emission_divisor': 6}, 90),
            ('economic', {'profit_weight': 0, 'budget_weight': 1}, 93),
            ('safety', {'wrong_way_penalty': 0}, 74),
            ('safety', {'idle_time_reference_sec': 60}, 34),
            ('safety', {'max_idle_time_penalty': 0}, 54),
            ('safety', {'pid_crash_factor': 0}, 60),
            ('safety', {'max_pid_crash_penalty': 5}, 55),
            ('maintenance', {'speed_wear_factor': 0}, 90),
            ('maintenance', {'speed_weight': 1, 'pid_wear_weight': 0}, 70),
        ]
        for category, changes, expected in cases:
            with self.subTest(changes=changes):
                config = replace(ADVANCED_CONFIG, **changes)
                self.assertEqual(calculate_score(trip, WEIGHTS, advanced_config=config)[category], expected)

    def test_route_parameters(self):
        baseline = calculate_score(TRIP, WEIGHTS)
        for category in ('environment', 'economic', 'energy', 'maintenance'):
            with self.subTest(category=category):
                config = replace(ADVANCED_CONFIG, route_reference_km=100,
                                 **{f'{category}_max_route_penalty': 20})
                result = calculate_score(TRIP, WEIGHTS, 'car', 50, advanced_config=config)
                self.assertAlmostEqual(result[category], max(0, baseline[category]-10), places=2)
                self.assertEqual(calculate_score(TRIP, WEIGHTS, route_length_km=50,
                                                 advanced_config=config), baseline)

    def test_custom_configuration_does_not_change_defaults(self):
        before = calculate_score(TRIP, WEIGHTS)
        calculate_score(TRIP, WEIGHTS, advanced_config=replace(ADVANCED_CONFIG, co2_emission_divisor=1))
        self.assertEqual(calculate_score(TRIP, WEIGHTS), before)

    def test_extreme_valid_settings_keep_scores_bounded(self):
        config = replace(ADVANCED_CONFIG, co2_emission_divisor=0.01,
                         wrong_way_penalty=100, max_idle_time_penalty=100,
                         speed_wear_factor=100, speed_weight=1, pid_wear_weight=0)
        trip = replace(TRIP, is_wrong_way=True, idle_time_sec=10000, speed_value=100)
        result = calculate_score(trip, WEIGHTS, advanced_config=config)
        for score in result.values():
            self.assertTrue(0 <= score <= 100)
