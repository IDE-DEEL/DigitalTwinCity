import json
import unittest
from dataclasses import FrozenInstanceError

from backend.score.stakeholder.catalogue import INDICATOR_CATALOGUE
from backend.score.stakeholder.models import IndicatorSet


class IndicatorSetTests(unittest.TestCase):
    def make_snapshot(self, **overrides):
        return IndicatorSet(**{
            "run_id": "run-1",
            "source": "simulation",
            **overrides,
        })

    def test_school_board_example_can_be_stored_without_scoring(self):
        snapshot = self.make_snapshot(
            fleet={"lane_departures_school_zone": 1, "passes_school_tiles": 8},
            cars={
                "1": {"lane_departures_school_zone": 1, "passes_school_tiles": 5},
                "2": {"lane_departures_school_zone": 0, "passes_school_tiles": 3},
            },
            zones={"school": {"lane_departures_school_zone": 1, "passes_school_tiles": 8}},
        )
        self.assertEqual(snapshot.fleet["lane_departures_school_zone"], 1)
        self.assertEqual(snapshot.fleet["passes_school_tiles"], 8)
        self.assertEqual(snapshot.cars["2"]["lane_departures_school_zone"], 0)
        self.assertEqual(snapshot.zones["school"]["passes_school_tiles"], 8)

    def test_missing_measurements_are_not_treated_as_zero(self):
        snapshot = self.make_snapshot(fleet={"idle_sec": 0})
        self.assertEqual(set(snapshot.fleet), set(INDICATOR_CATALOGUE))
        self.assertEqual(snapshot.fleet["idle_sec"], 0)
        self.assertIsNone(snapshot.fleet["lane_departures"])
        self.assertIsNone(snapshot.fleet["passes_school_tiles"])

    def test_scoped_measurements_are_separate_from_fleet_measurements(self):
        snapshot = self.make_snapshot(houses={"house-1": {"packages_delivered": 2}})
        self.assertEqual(snapshot.houses["house-1"]["packages_delivered"], 2)
        self.assertIsNone(snapshot.fleet["packages_delivered"])
        self.assertNotIn("soc_used_pct", snapshot.houses["house-1"])

    def test_inputs_and_serialized_data_cannot_mutate_snapshot(self):
        fleet = {"km_total": 1.23456789}
        cars = {"1": {"km_total": 1.23456789}}
        snapshot = self.make_snapshot(fleet=fleet, cars=cars)

        fleet["km_total"] = 10
        cars["1"]["km_total"] = 10
        cars["2"] = {}
        payload = snapshot.to_dict()
        payload["fleet"]["km_total"] = 99
        payload["cars"]["1"]["km_total"] = 99
        self.assertEqual(snapshot.fleet["km_total"], 1.23456789)
        self.assertEqual(snapshot.cars["1"]["km_total"], 1.23456789)
        self.assertNotIn("2", snapshot.cars)

    def test_snapshot_is_immutable(self):
        snapshot = self.make_snapshot(cars={"1": {"km_total": 1.0}})
        with self.assertRaises(FrozenInstanceError):
            snapshot.run_id = "run-2"
        with self.assertRaises(TypeError):
            snapshot.fleet["km_total"] = 99
        with self.assertRaises(TypeError):
            snapshot.cars["2"] = {}
        with self.assertRaises(TypeError):
            snapshot.cars["1"]["km_total"] = 99

    def test_json_round_trip_preserves_null_zero_and_precision(self):
        original = self.make_snapshot(
            fleet={"km_total": 0.0001234567, "idle_sec": 0, "packages_delivered": 7},
            cars={"1": {"km_total": 0.0001234567}},
            houses={"house-1": {"packages_delivered": 7}},
        )
        payload = json.loads(json.dumps(original.to_dict(), allow_nan=False))
        self.assertEqual(IndicatorSet.from_dict(payload), original)
        self.assertEqual(payload["fleet"]["km_total"], 0.0001234567)
        self.assertIsNone(payload["fleet"]["lane_departures"])

    def test_rejects_unknown_indicators_and_invalid_scopes(self):
        for fields in (
            {"fleet": {"unknown": 1}},
            {"houses": {"house-1": {"km_total": 1}}},
            {"cars": {"1": {"max_cars_same_tile": 2}}},
            {"zones": {"school": {"revenue_eur": 5}}},
        ):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                self.make_snapshot(**fields)

    def test_invalid_numeric_measurements_are_rejected(self):
        for value in (True, "5", -1, float("nan"), float("inf"), -float("inf"), 10 ** 400):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.make_snapshot(fleet={"km_total": value})

    def test_counts_are_whole_numbers(self):
        with self.assertRaises(ValueError):
            self.make_snapshot(fleet={"lane_departures": 1.5})
        snapshot = self.make_snapshot(fleet={"lane_departures": 3.0})
        self.assertEqual(snapshot.fleet["lane_departures"], 3)
        self.assertIs(type(snapshot.fleet["lane_departures"]), int)

    def test_invalid_ids_and_mappings_are_rejected(self):
        for fields in (
            {"run_id": ""}, {"source": None}, {"fleet": None},
            {"cars": {"": {}}}, {"cars": {1: {}}},
            {"zones": {"school": []}}, {"houses": []},
        ):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                self.make_snapshot(**fields)

    def test_versions_and_serialized_fields_are_validated(self):
        payload = self.make_snapshot().to_dict()
        for key, value in (
            ("schemaVersion", 2), ("schemaVersion", True),
            ("catalogueVersion", 2), ("catalogueVersion", 1.0),
            ("runId", None), ("extra", True),
        ):
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                IndicatorSet.from_dict({**payload, key: value})
        del payload["fleet"]
        with self.assertRaises(ValueError):
            IndicatorSet.from_dict(payload)

    def test_runs_and_sources_have_independent_values(self):
        first = self.make_snapshot(fleet={"km_total": 4})
        second = self.make_snapshot(run_id="run-2", fleet={"km_total": 2})
        live = self.make_snapshot(run_id="run-3", source="live_twin", fleet={"km_total": 3})
        self.assertEqual(first.fleet["km_total"], 4)
        self.assertEqual(second.fleet["km_total"], 2)
        self.assertEqual(live.fleet["km_total"], 3)
        self.assertEqual(set(first.fleet), set(live.fleet))


if __name__ == "__main__":
    unittest.main()
