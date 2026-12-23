import unittest
from types import SimpleNamespace
from unittest.mock import patch

from backend.digital_sim.domain.package import Package, PackageStatus
from backend.digital_sim.service.simulation_indicator_source import (
    COLLECTED_CAR_INDICATORS,
    SimulationIndicatorSource,
    SimulationTariffs,
)
from backend.score.config import TRIP, WEIGHTS
from backend.score.scoreCalculator import calculate_score
from backend.score.stakeholder.catalogue import INDICATOR_CATALOGUE
from backend.score.stakeholder.models import IndicatorSet


def car(car_id=1, **overrides):
    return SimpleNamespace(**{
        "id": car_id,
        "distance_travelled_km": 0.004,
        "packages_delivered": 2,
        "time_idle_seconds": 0.005,
        "time_delivering_seconds": 120,
        "initial_state_of_charge": 100.0,
        "state_of_charge": 90.0,
        "went_out_of_lane": True,
        "lane_departures": 0,
        **overrides,
    })


class SimulationIndicatorSourceTests(unittest.TestCase):
    def make_source(self, agents, houses=None, tariffs=None):
        model = SimpleNamespace(agents=agents, houses=houses if houses is not None else {})
        return SimulationIndicatorSource(
            model,
            tariffs=tariffs if tariffs is not None else SimulationTariffs(2, 5),
        )

    def test_existing_values_use_raw_measurements_and_catalogue_aggregation(self):
        source = self.make_source([
            car(1),
            car(2, distance_travelled_km=0.0045, packages_delivered=4,
                time_idle_seconds=0.007, state_of_charge=70.0),
        ])
        result = source.collect_indicators("run-1")
        self.assertIsInstance(result, IndicatorSet)
        self.assertEqual(result.run_id, "run-1")
        self.assertEqual(result.source, "simulation")
        self.assertEqual(set(result.fleet), set(INDICATOR_CATALOGUE))

        self.assertEqual(result.cars["1"]["km_total"], 0.004)
        self.assertEqual(result.cars["2"]["km_total"], 0.0045)
        self.assertEqual(result.cars["1"]["packages_delivered"], 2)
        self.assertAlmostEqual(result.fleet["km_total"], 0.0085)
        self.assertEqual(result.fleet["packages_delivered"], 6)
        self.assertAlmostEqual(result.fleet["idle_sec"], 0.012)
        self.assertEqual(result.fleet["soc_used_pct"], 20)
        self.assertAlmostEqual(result.fleet["cost_eur"], 0.017)
        self.assertEqual(result.fleet["revenue_eur"], 30)

    def test_house_counts_include_only_delivered_packages(self):
        packages = [
            Package("1", "house-1", PackageStatus.DELIVERED),
            Package("2", "house-1", PackageStatus.IN_TRANSIT),
            Package("3", "house-1", PackageStatus.IN_DEPOT),
        ]
        houses = {
            "house-1": SimpleNamespace(packages=packages),
            "house-2": SimpleNamespace(packages=[]),
        }
        result = self.make_source([car(packages_delivered=1)], houses).collect_indicators("run")
        self.assertEqual(result.houses["house-1"]["packages_delivered"], 1)
        self.assertEqual(result.houses["house-2"]["packages_delivered"], 0)
        self.assertEqual(result.fleet["packages_delivered"], 1)

    def test_lane_departure_counts_are_summed_per_car_and_fleet(self):
        result = self.make_source([
            car(1, lane_departures=3, went_out_of_lane=True),
            car(2, lane_departures=2, went_out_of_lane=False),
        ]).collect_indicators("run")
        self.assertEqual(result.cars["1"]["lane_departures"], 3)
        self.assertEqual(result.cars["2"]["lane_departures"], 2)
        self.assertEqual(result.fleet["lane_departures"], 5)
        self.assertIsNone(result.fleet["lane_departures_school_zone"])

    def test_missing_lane_departure_counter_is_not_inferred_from_legacy_flag(self):
        second = car(2, went_out_of_lane=True)
        del second.lane_departures
        result = self.make_source([car(1, lane_departures=1), second]).collect_indicators("run")
        self.assertEqual(result.cars["1"]["lane_departures"], 1)
        self.assertIsNone(result.cars["2"]["lane_departures"])
        self.assertIsNone(result.fleet["lane_departures"])

    def test_invalid_lane_departure_counter_remains_unknown(self):
        for count in (True, -1, 1.2, None, float("nan")):
            with self.subTest(count=count):
                result = self.make_source([car(lane_departures=count)]).collect_indicators("run")
                self.assertIsNone(result.fleet["lane_departures"])

    def test_unknown_house_state_is_not_a_zero_delivery_count(self):
        houses = {
            "missing": SimpleNamespace(),
            "invalid": SimpleNamespace(packages=[SimpleNamespace(status=None)]),
            "partial": SimpleNamespace(packages=[
                Package("1", "partial", PackageStatus.DELIVERED),
                SimpleNamespace(status=None),
            ]),
        }
        result = self.make_source([car()], houses).collect_indicators("run")
        for house in houses:
            with self.subTest(house=house):
                self.assertIsNone(result.houses[house]["packages_delivered"])

    def test_missing_one_car_measurement_propagates_to_fleet_and_derived_values(self):
        second = car(2)
        del second.distance_travelled_km
        second.time_idle_seconds = None

        result = self.make_source([car(1), second]).collect_indicators("run")
        self.assertEqual(result.cars["1"]["km_total"], 0.004)
        self.assertIsNone(result.cars["2"]["km_total"])
        self.assertIsNone(result.fleet["km_total"])
        self.assertIsNone(result.fleet["cost_eur"])
        self.assertIsNone(result.fleet["idle_sec"])
        self.assertEqual(result.fleet["packages_delivered"], 4)
        self.assertEqual(result.fleet["revenue_eur"], 20)

    def test_invalid_source_numbers_are_not_presented_as_measurements(self):
        for value in (True, "5", -1, float("nan"), float("inf"), 10 ** 400):
            with self.subTest(value=value):
                result = self.make_source([car(
                    distance_travelled_km=value,
                    time_idle_seconds=value,
                    packages_delivered=value,
                )]).collect_indicators("run")
                for name in ("km_total", "idle_sec", "packages_delivered", "cost_eur", "revenue_eur"):
                    self.assertIsNone(result.fleet[name])
        result = self.make_source([car(packages_delivered=1.5)]).collect_indicators("run")
        self.assertIsNone(result.fleet["packages_delivered"])

    def test_battery_use_is_start_minus_end_and_never_a_false_zero(self):
        for start, end in (
            (100, 101), (101, 90), (50, 60), (None, 90),
            (100, None), (100, -1), (100, float("nan")),
        ):
            with self.subTest(start=start, end=end):
                result = self.make_source([car(
                    initial_state_of_charge=start, state_of_charge=end,
                )]).collect_indicators("run")
                self.assertIsNone(result.fleet["soc_used_pct"])

    def test_actual_zero_is_distinct_from_unknown_tracking(self):
        result = self.make_source([car(
            distance_travelled_km=0, packages_delivered=0,
            time_idle_seconds=0, state_of_charge=100,
        )]).collect_indicators("run")
        for name in COLLECTED_CAR_INDICATORS:
            with self.subTest(name=name):
                self.assertEqual(result.fleet[name], 0)
        for name in set(INDICATOR_CATALOGUE) - set(COLLECTED_CAR_INDICATORS):
            with self.subTest(name=name):
                self.assertIsNone(result.fleet[name])
        self.assertEqual(dict(result.zones), {})

    def test_empty_model_has_no_fleet_measurements(self):
        result = self.make_source([]).collect_indicators("run")
        self.assertEqual(dict(result.cars), {})
        self.assertTrue(all(value is None for value in result.fleet.values()))

    def test_economic_tariffs_are_captured_once_per_source(self):
        model = SimpleNamespace(agents=[car(distance_travelled_km=1)], houses={})
        with patch.object(TRIP, "cost_per_km", 2), patch.object(TRIP, "revenue_per_package", 5):
            first = SimulationIndicatorSource(model)
        with patch.object(TRIP, "cost_per_km", 3), patch.object(TRIP, "revenue_per_package", 8):
            second = SimulationIndicatorSource(model)
            self.assertEqual(first.collect_indicators("run-1").fleet["cost_eur"], 2)
            self.assertEqual(first.collect_indicators("run-1").fleet["revenue_eur"], 10)
            self.assertEqual(second.collect_indicators("run-2").fleet["cost_eur"], 3)
            self.assertEqual(second.collect_indicators("run-2").fleet["revenue_eur"], 16)

    def test_invalid_tariffs_and_unsupported_large_estimates_are_unknown(self):
        source = self.make_source([car()], tariffs=SimulationTariffs(None, -5))
        result = source.collect_indicators("run")
        self.assertIsNone(result.fleet["cost_eur"])
        self.assertIsNone(result.fleet["revenue_eur"])
        self.assertEqual(result.fleet["packages_delivered"], 2)
        huge = self.make_source(
            [car(distance_travelled_km=1e308)], tariffs=SimulationTariffs(1e308, 1)
        ).collect_indicators("run")
        self.assertIsNone(huge.fleet["cost_eur"])

    def test_reading_does_not_change_car_state_and_snapshots_are_independent(self):
        agent = car()
        source = self.make_source([agent])
        before = vars(agent).copy()
        first = source.collect_indicators("run")
        repeated = source.collect_indicators("run")
        self.assertEqual(first, repeated)
        self.assertEqual(vars(agent), before)
        agent.distance_travelled_km = 0.125
        second = source.collect_indicators("run")
        self.assertEqual(first.fleet["km_total"], 0.004)
        self.assertEqual(second.fleet["km_total"], 0.125)

    def test_new_source_reads_only_its_own_model(self):
        first = self.make_source([car(distance_travelled_km=12)])
        second = self.make_source([car(distance_travelled_km=0)])
        self.assertEqual(first.collect_indicators("run-1").fleet["km_total"], 12)
        self.assertEqual(second.collect_indicators("run-2").fleet["km_total"], 0)

    def test_duplicate_or_invalid_entity_ids_are_rejected(self):
        for agents in ([car(1), car("1")], [car(None)], [car(True)], [car("")]):
            with self.subTest(agents=agents), self.assertRaises(ValueError):
                self.make_source(agents).collect_indicators("run")
        with self.assertRaises(ValueError):
            self.make_source(
                [], {1: SimpleNamespace(packages=[]), "1": SimpleNamespace(packages=[])}
            ).collect_indicators("run")

    def test_collection_does_not_call_or_change_legacy_scoring(self):
        before = calculate_score(TRIP, WEIGHTS)
        with patch("backend.score.scoreCalculator.calculate_score") as score:
            self.make_source([car()]).collect_indicators("run")
            score.assert_not_called()
        self.assertEqual(calculate_score(TRIP, WEIGHTS), before)

    def test_adapter_does_not_depend_on_rounded_ui_statistics(self):
        model = SimpleNamespace(agents=[car()], houses={})
        def fail():
            raise AssertionError("Rounded simulation state must not be used.")
        model.get_simulation_state = fail
        result = SimulationIndicatorSource(model).collect_indicators("run")
        self.assertEqual(result.fleet["km_total"], 0.004)


if __name__ == "__main__":
    unittest.main()
