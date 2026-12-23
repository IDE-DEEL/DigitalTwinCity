"""Cross-language board contract and full-chain ME-10 regression tests."""

import csv
import io
import json
import unittest
from importlib.util import find_spec
from math import fsum
from pathlib import Path
from types import SimpleNamespace

from backend.digital_sim.controller.v1.simulation_validator import SimulationStartPayload
from backend.digital_sim.domain.board_zones import BoardZones
from backend.digital_sim.domain.lane_departure_tracker import LaneDepartureEvent
from backend.digital_sim.domain.package import Package, PackageStatus
from backend.digital_sim.domain.zone_tracker import CarZoneTracker, TileOccupancyTracker
from backend.digital_sim.service.simulation_indicator_source import SimulationIndicatorSource
from backend.score.stakeholder.models import IndicatorSet


FIXTURE = Path(__file__).parent / "fixtures" / "me10_board_layout.json"
HOUSE = "terraced-3-3"


def start_parameters(layout):
    """Two deterministic routes on the real map; no route-planner dependency."""
    with FIXTURE.open(encoding="utf-8") as file:
        tiles = json.load(file)[layout]
    return {
        "carTargetSpeed": 100,
        "simulationSpeed": 1,
        "cars": [{
            "id": car_id, "maxPackages": 1, "routeName": name,
            "routeWaypoints": [{"x": start, "y": 3.5}, {"x": end, "y": 3.5}],
        } for car_id, name, start, end in (
            (1, "east", 3.25, 4.75), (2, "west", 4.75, 3.25),
        )],
        "scenario": {
            "name": "me10-board-contract",
            "houses": [{
                "houseInstanceId": HOUSE, "expectedPackages": 2,
                "roadCoords": [
                    {"x": 3.5, "y": 3.3}, {"x": 3.9, "y": 3.3},
                    {"x": 3.9, "y": 3.7}, {"x": 3.5, "y": 3.7},
                ],
            }],
        },
        "housesOnRoutes": {"east": [HOUSE], "west": [HOUSE]},
        "mapRows": 7,
        "boardTiles": tiles,
    }


def validated_board(layout):
    parameters = SimulationStartPayload.model_validate(start_parameters(layout))
    return BoardZones.from_payload(parameters.boardTiles, map_rows=parameters.mapRows)


def example_snapshot(layout):
    """Use actual zone trackers with known movement and delivery measurements."""
    board = validated_board(layout)
    cars = []
    for car_id, start, end in ((1, 3.25, 4.75), (2, 4.75, 3.25)):
        tracker = CarZoneTracker(board)
        tracker.observe_movement((start, 3.5), (end, 3.5))
        if car_id == 1:
            tracker.observe_departure(LaneDepartureEvent(1, 3.5, 3.5))
        cars.append(SimpleNamespace(
            id=car_id, zone_tracker=tracker, distance_travelled_km=0.15,
            time_idle_seconds=0, initial_state_of_charge=100,
            state_of_charge=95, packages_delivered=1,
            lane_departures=1 if car_id == 1 else 0,
        ))
    occupancy = TileOccupancyTracker(board)
    occupancy.observe([{"x": 3.5, "y": 3.5}, {"x": 3.7, "y": 3.5}])
    source = SimulationIndicatorSource(SimpleNamespace(
        board_zones=board, tile_occupancy=occupancy, agents=cars,
        houses={HOUSE: SimpleNamespace(packages=[
            Package("1", HOUSE, PackageStatus.DELIVERED),
            Package("2", HOUSE, PackageStatus.DELIVERED),
        ])},
    ))
    return source.collect_indicators(layout)


class BoardContractTests(unittest.TestCase):
    def test_both_shared_frontend_payloads_pass_the_real_backend_validator(self):
        for layout in ("original", "rearranged"):
            with self.subTest(layout=layout):
                board = validated_board(layout)
                self.assertEqual(len(board.tiles), 49)
                self.assertEqual(len(board.residential_tiles), 27)
                self.assertEqual(sum(len(tile.house_ids) for tile in board.tiles), 31)
                self.assertEqual(len(board.junction_tiles), 21)
                self.assertEqual(board.school_tiles, {"4.3-straight", "4.4-curve"})

    def test_school_and_residential_zones_follow_rearranged_physical_pieces(self):
        original = validated_board("original")
        moved = validated_board("rearranged")
        self.assertEqual(original.tile_at(4.5, 3.5).variant, "4.3-straight")
        self.assertEqual(moved.tile_at(4.5, 3.5).variant, "2.2-straight")
        self.assertEqual(moved.tile_at(4.5, 3.5).house_ids,
                         ("mixed-2-2", "terraced-2-2"))
        self.assertEqual(moved.tile_at(2.5, 4.5).variant, "4.3-straight")
        self.assertEqual(moved.tile_at(2.5, 4.5).connections, ("N", "S"))
        self.assertIn("3.3-t_split", original.school_zone_tiles)
        self.assertNotIn("3.3-t_split", moved.school_zone_tiles)

    def test_same_movements_on_both_boards_yield_correct_distinct_indicator_sets(self):
        original = example_snapshot("original")
        moved = example_snapshot("rearranged")
        self.assertEqual(original.fleet["km_total"], moved.fleet["km_total"])
        self.assertEqual(original.fleet["packages_delivered"], 2)
        self.assertEqual(moved.fleet["packages_delivered"], 2)
        self.assertAlmostEqual(original.fleet["km_residential"], 0.15)
        self.assertAlmostEqual(moved.fleet["km_residential"], 0.3)
        self.assertEqual(original.fleet["passes_school_tiles"], 1)
        self.assertEqual(moved.fleet["passes_school_tiles"], 0)
        self.assertEqual(original.fleet["lane_departures_school_zone"], 1)
        self.assertEqual(moved.fleet["lane_departures_school_zone"], 0)
        self.assertEqual(original.fleet["junction_passes"], 1)
        self.assertEqual(moved.fleet["junction_passes"], 1)
        self.assertEqual(original.fleet["passes_per_house"], 1)
        self.assertEqual(moved.fleet["passes_per_house"], 3)
        self.assertEqual(moved.houses["mixed-2-2"]["passes_per_house"], 1)
        self.assertIsNone(moved.houses["mixed-2-2"]["packages_delivered"])
        for result in (original, moved):
            with self.subTest(run=result.run_id):
                self.assertEqual(result.fleet["max_cars_same_tile"], 2)
                self.assertEqual(len(result.zones), 49)
                self.assertEqual(len(result.houses), 31)
                self.assertEqual(len(result.cars), 2)
                self.assertEqual(result.houses[HOUSE]["packages_delivered"], 2)
                self.assertEqual(result, IndicatorSet.from_dict(
                    json.loads(json.dumps(result.to_dict()))
                ))

    def test_new_school_position_receives_passes_instead_of_old_residential_tile(self):
        original = CarZoneTracker(validated_board("original"))
        moved = CarZoneTracker(validated_board("rearranged"))
        for tracker in (original, moved):
            tracker.observe_movement((2.5, 5.25), (2.5, 4.75))
        self.assertEqual(original.passes_school_tiles, 0)
        self.assertEqual(moved.passes_school_tiles, 1)
        self.assertAlmostEqual(original.km_residential, 0.05)
        self.assertAlmostEqual(moved.km_residential, 0.025)


@unittest.skipUnless(find_spec("mesa"), "Mesa is required for complete model regression")
class FullSimulationBoardRegressionTests(unittest.TestCase):
    def setUp(self):
        from backend.digital_sim.service.simulation_service import SimulationService

        self.service = SimulationService()
        self.addCleanup(self.service.dispose)

    def run_delivery_scenario(self, layout):
        # Use the same validated start contract as the WebSocket endpoint.
        parameters = SimulationStartPayload.model_validate(start_parameters(layout))
        self.service.start_simulation(parameters.model_dump())
        initial = self.service.get_current_indicators()
        self.assertEqual(initial.fleet["packages_delivered"], 0)
        self.assertEqual(initial.fleet["passes_school_tiles"], 0)
        self.assertEqual(initial.fleet["km_total"], 0)

        final = None
        for _ in range(100):
            final = self.service.execute_step()
            if not self.service.is_running:
                break
        self.assertIsNotNone(final)
        self.assertEqual(final["status"], "simulation_completed")
        self.assertFalse(self.service.is_running)
        self.assertEqual(self.service.model.get_total_packages_undelivered(), 0)
        self.assertEqual(set(self.service.get_current_statistics()),
                         {"simulation_stats", "trip_scores", "score_config"})

        legacy_before = self.service.get_current_statistics()
        csv_before = self.service.export_data_as_csv()
        indicators = self.service.get_current_indicators()
        self.assertEqual(indicators, self.service.get_current_indicators())
        self.assertEqual(legacy_before, self.service.get_current_statistics())
        self.assertEqual(csv_before, self.service.export_data_as_csv())
        rows = list(csv.DictReader(io.StringIO(csv_before)))
        self.assertTrue(rows)
        self.assertIn("score_weight_environment", rows[0])
        self.assertIn("distance_travelled", rows[0])
        self.assertEqual(indicators.run_id, initial.run_id)
        self.assertEqual(indicators.fleet["packages_delivered"], 2)
        self.assertEqual(indicators.houses[HOUSE]["packages_delivered"], 2)
        self.assertEqual(indicators.fleet["lane_departures"], 0)
        self.assertEqual(indicators.fleet["idle_sec"], 0)
        self.assertEqual(indicators.fleet["max_cars_same_tile"], 2)
        self.assertEqual(len(indicators.zones), 49)
        self.assertEqual(len(indicators.houses), 31)
        self.assertEqual(len(indicators.cars), 2)
        self.assertTrue(all(value is not None for value in indicators.fleet.values()))
        self.assertEqual(indicators.fleet["packages_delivered"],
                         legacy_before["simulation_stats"]["totals"]["total_packages_delivered"])
        self.assertAlmostEqual(round(indicators.fleet["km_total"], 2),
                               legacy_before["simulation_stats"]["totals"]["total_distance"])
        for indicator in ("km_residential", "passes_school_tiles",
                          "junction_passes", "lane_departures_school_zone"):
            self.assertAlmostEqual(
                fsum(values[indicator] for values in indicators.zones.values()),
                indicators.fleet[indicator],
            )
        return indicators, legacy_before

    def test_real_normal_delivery_scenarios_before_and_after_rearrangement(self):
        original, original_legacy = self.run_delivery_scenario("original")
        original_copy = original.to_dict()
        moved, moved_legacy = self.run_delivery_scenario("rearranged")
        self.assertNotEqual(original.run_id, moved.run_id)
        self.assertEqual(original.to_dict(), original_copy)
        self.assertEqual(original_legacy, moved_legacy)
        self.assertAlmostEqual(original.fleet["km_total"], moved.fleet["km_total"])
        self.assertGreater(moved.fleet["km_residential"], original.fleet["km_residential"])
        self.assertAlmostEqual(moved.fleet["km_residential"], moved.fleet["km_total"])
        self.assertEqual(original.fleet["passes_school_tiles"], 1)
        self.assertEqual(moved.fleet["passes_school_tiles"], 0)
        self.assertEqual(original.fleet["junction_passes"], 1)
        self.assertEqual(moved.fleet["junction_passes"], 1)
        self.assertEqual(original.fleet["passes_per_house"], 1)
        self.assertEqual(moved.fleet["passes_per_house"], 3)
        self.assertEqual(original.houses["mixed-2-2"]["passes_per_house"], 0)
        self.assertEqual(moved.houses["mixed-2-2"]["passes_per_house"], 1)


if __name__ == "__main__":
    unittest.main()
