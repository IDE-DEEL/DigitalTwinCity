"""Verify the complete IndicatorSet from real run-local spatial trackers."""

import json
import unittest
from math import fsum
from types import SimpleNamespace

from backend.digital_sim.domain.board_zones import BoardZones
from backend.digital_sim.domain.lane_departure_tracker import LaneDepartureEvent
from backend.digital_sim.domain.package import Package, PackageStatus
from backend.digital_sim.domain.zone_tracker import CarZoneTracker, TileOccupancyTracker
from backend.digital_sim.service.simulation_indicator_source import (
    SPATIAL_CAR_INDICATORS,
    SimulationIndicatorSource,
    SimulationTariffs,
)
from backend.score.stakeholder.catalogue import INDICATOR_CATALOGUE, Scope
from backend.score.stakeholder.models import IndicatorSet


def board():
    return BoardZones.from_payload([
        {"variant": "plain", "type": "straight", "x": 0, "y": 0,
         "rotation": 0, "connections": ["E", "W"], "houseIds": []},
        {"variant": "4.3-straight", "type": "straight", "x": 1, "y": 0,
         "rotation": 0, "connections": ["E", "W"], "houseIds": ["home-1", "home-2"]},
        {"variant": "4.4-curve", "type": "curve", "x": 2, "y": 0,
         "rotation": 0, "connections": ["W", "N"], "houseIds": ["home-3"]},
        {"variant": "junction", "type": "cross_split", "x": 3, "y": 0,
         "rotation": 0, "connections": ["N", "E", "S", "W"], "houseIds": []},
    ], map_rows=7)


def car(car_id, tracker, distance=0, packages=0, lane_departures=0, soc_used=0):
    return SimpleNamespace(
        id=car_id, zone_tracker=tracker, distance_travelled_km=distance,
        packages_delivered=packages, time_idle_seconds=0,
        initial_state_of_charge=100, state_of_charge=100-soc_used,
        lane_departures=lane_departures,
    )


def measured_model():
    layout = board()
    first = CarZoneTracker(layout)
    first.observe_movement((0.75, 6.5), (3.25, 6.5))
    first.observe_departure(LaneDepartureEvent(1, 0.5, 6.5))
    first.observe_departure(LaneDepartureEvent(2, 3.5, 6.5))
    second = CarZoneTracker(layout)
    second.observe_movement((1.5, 6.5), (0.5, 6.5))
    second.observe_departure(LaneDepartureEvent(1, 1.5, 6.5))

    occupancy = TileOccupancyTracker(layout)
    occupancy.observe([{"x": 0.5, "y": 6.5}, {"x": 1.5, "y": 6.5}])
    occupancy.observe([{"x": 1.2, "y": 6.5}, {"x": 1.7, "y": 6.5}])
    occupancy.observe([{"x": 3.2, "y": 6.5}, {"x": 3.7, "y": 6.5}])

    return SimpleNamespace(
        board_zones=layout, tile_occupancy=occupancy,
        agents=[car(1, first, 0.25, 1, 2, 10), car(2, second, 0.1, 0, 1, 20)],
        houses={
            "home-1": SimpleNamespace(packages=[Package("p1", "home-1", PackageStatus.DELIVERED)]),
            "home-3": SimpleNamespace(packages=[]),
            "off-layout": SimpleNamespace(packages=[]),
        },
    )


def snapshot(model):
    return SimulationIndicatorSource(
        model, tariffs=SimulationTariffs(2, 5),
    ).collect_indicators("run-1")


class SpatialIndicatorSourceTests(unittest.TestCase):
    def test_all_thirteen_fleet_indicators_and_correct_scopes(self):
        result = snapshot(measured_model())
        self.assertEqual(set(result.fleet), set(INDICATOR_CATALOGUE))
        self.assertTrue(all(value is not None for value in result.fleet.values()))
        expected_car = {
            key for key, definition in INDICATOR_CATALOGUE.items()
            if Scope.CAR in definition.scopes
        }
        self.assertEqual(set(result.cars["1"]), expected_car)
        self.assertEqual(len(result.cars["1"]), 12)
        self.assertNotIn("max_cars_same_tile", result.cars["1"])
        self.assertAlmostEqual(result.fleet["km_total"], 0.35)
        self.assertAlmostEqual(result.fleet["km_residential"], 0.25)
        self.assertEqual(result.fleet["passes_school_tiles"], 2)
        self.assertEqual(result.fleet["junction_passes"], 1)
        self.assertEqual(result.fleet["lane_departures"], 3)
        self.assertEqual(result.fleet["lane_departures_school_zone"], 2)
        self.assertEqual(result.fleet["passes_per_house"], 3)
        self.assertEqual(result.fleet["max_cars_same_tile"], 2)
        self.assertEqual(result.fleet["soc_used_pct"], 15)
        self.assertEqual(result.fleet["packages_delivered"], 1)
        self.assertEqual(result.fleet["revenue_eur"], 5)
        self.assertAlmostEqual(result.fleet["cost_eur"], 0.7)

    def test_car_and_tile_contributions_match_fleet_and_peak_is_not_summed(self):
        result = snapshot(measured_model())
        self.assertAlmostEqual(result.cars["1"]["km_residential"], 0.2)
        self.assertAlmostEqual(result.cars["2"]["km_residential"], 0.05)
        for indicator in ("km_residential", "passes_school_tiles",
                          "junction_passes", "lane_departures_school_zone"):
            with self.subTest(indicator=indicator):
                self.assertAlmostEqual(
                    fsum(values[indicator] for values in result.zones.values()),
                    result.fleet[indicator],
                )
        self.assertEqual(result.zones["plain"]["passes_school_tiles"], 0)
        self.assertEqual(result.zones["plain"]["lane_departures_school_zone"], 1)
        self.assertEqual(result.zones["junction"]["lane_departures_school_zone"], 0)
        self.assertEqual(result.zones["4.3-straight"]["max_cars_same_tile"], 2)
        self.assertEqual(result.zones["junction"]["max_cars_same_tile"], 2)
        self.assertGreater(sum(v["max_cars_same_tile"] for v in result.zones.values()),
                           result.fleet["max_cars_same_tile"])

    def test_physical_houses_outside_scenario_are_included_without_false_delivery_count(self):
        result = snapshot(measured_model())
        self.assertEqual(result.houses["home-1"]["packages_delivered"], 1)
        self.assertEqual(result.houses["home-1"]["passes_per_house"], 1)
        self.assertEqual(result.houses["home-2"]["passes_per_house"], 1)
        self.assertIsNone(result.houses["home-2"]["packages_delivered"])
        self.assertEqual(result.houses["home-3"]["packages_delivered"], 0)
        self.assertEqual(result.houses["home-3"]["passes_per_house"], 1)
        self.assertIsNone(result.houses["off-layout"]["passes_per_house"])
        self.assertEqual(result.houses["off-layout"]["packages_delivered"], 0)
        self.assertEqual(sum(result.houses[home]["passes_per_house"]
                             for home in ("home-1", "home-2", "home-3")),
                         result.fleet["passes_per_house"])

    def test_missing_one_tracker_does_not_produce_partial_spatial_totals(self):
        model = measured_model()
        model.agents[1].zone_tracker = None
        result = snapshot(model)
        for indicator in SPATIAL_CAR_INDICATORS:
            with self.subTest(indicator=indicator):
                self.assertIsNotNone(result.cars["1"][indicator])
                self.assertIsNone(result.cars["2"][indicator])
                self.assertIsNone(result.fleet[indicator])
        self.assertIsNone(result.zones["4.3-straight"]["km_residential"])
        self.assertIsNone(result.zones["plain"]["lane_departures_school_zone"])
        self.assertIsNone(result.houses["home-1"]["passes_per_house"])
        # A non-applicable known tile has a structural zero contribution.
        self.assertEqual(result.zones["junction"]["km_residential"], 0)
        self.assertEqual(result.fleet["max_cars_same_tile"], 2)
        self.assertEqual(result.fleet["packages_delivered"], 1)

    def test_unavailable_movement_and_departure_history_are_independent(self):
        model = measured_model()
        model.agents[0].zone_tracker.observe_movement((0, 6.5), (float("nan"), 6.5))
        result = snapshot(model)
        self.assertIsNone(result.fleet["km_residential"])
        self.assertIsNone(result.fleet["passes_school_tiles"])
        self.assertEqual(result.fleet["lane_departures_school_zone"], 2)
        model.agents[1].zone_tracker.observe_departure(LaneDepartureEvent(3, 1.5, 6.5))
        result = snapshot(model)
        self.assertIsNone(result.fleet["lane_departures_school_zone"])
        self.assertIsNone(result.zones["4.3-straight"]["lane_departures_school_zone"])
        self.assertEqual(result.fleet["max_cars_same_tile"], 2)

    def test_unknown_occupancy_is_not_inferred_from_number_of_cars(self):
        model = measured_model()
        model.tile_occupancy = TileOccupancyTracker(model.board_zones)
        result = snapshot(model)
        self.assertIsNone(result.fleet["max_cars_same_tile"])
        self.assertTrue(all(v["max_cars_same_tile"] is None for v in result.zones.values()))
        self.assertEqual(result.fleet["passes_school_tiles"], 2)

    def test_trackers_from_a_different_board_snapshot_are_not_used(self):
        model = measured_model()
        model.agents[1].zone_tracker = CarZoneTracker(board())
        model.tile_occupancy = TileOccupancyTracker(board())
        result = snapshot(model)
        self.assertIsNone(result.cars["2"]["km_residential"])
        self.assertIsNone(result.fleet["passes_per_house"])
        self.assertIsNone(result.fleet["max_cars_same_tile"])

    def test_empty_model_with_physical_board_has_no_measured_values(self):
        model = measured_model()
        model.agents = []
        model.houses = {}
        result = snapshot(model)
        self.assertTrue(all(value is None for value in result.fleet.values()))
        self.assertTrue(all(value is None for values in result.zones.values()
                            for value in values.values()))
        self.assertTrue(all(v["passes_per_house"] is None for v in result.houses.values()))

    def test_new_snapshot_has_measured_zeros_after_reset(self):
        layout = board()
        occupancy = TileOccupancyTracker(layout)
        occupancy.observe([{"x": 0.5, "y": 6.5}])
        model = SimpleNamespace(
            board_zones=layout, agents=[car(1, CarZoneTracker(layout))],
            houses={}, tile_occupancy=occupancy,
        )
        result = snapshot(model)
        for indicator in SPATIAL_CAR_INDICATORS:
            self.assertEqual(result.fleet[indicator], 0)
        self.assertEqual(result.houses["home-1"]["passes_per_house"], 0)
        self.assertEqual(result.fleet["max_cars_same_tile"], 1)

    def test_serialization_and_snapshots_do_not_mutate_or_recollect(self):
        model = measured_model()
        source = SimulationIndicatorSource(model)
        first = source.collect_indicators("run")
        self.assertEqual(first, source.collect_indicators("run"))
        payload = json.loads(json.dumps(first.to_dict()))
        self.assertEqual(IndicatorSet.from_dict(payload), first)
        model.agents[0].zone_tracker.observe_movement((0.5, 6.5), (1.5, 6.5))
        second = source.collect_indicators("run")
        self.assertEqual(first.fleet["passes_school_tiles"], 2)
        self.assertEqual(second.fleet["passes_school_tiles"], 3)
        payload["zones"]["4.3-straight"]["passes_school_tiles"] = 100
        self.assertEqual(first.zones["4.3-straight"]["passes_school_tiles"], 1)


if __name__ == "__main__":
    unittest.main()
