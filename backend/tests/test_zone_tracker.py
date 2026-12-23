"""Spatial indicators based on actual motion and common-tick observations."""

import unittest
from importlib.util import find_spec

from backend.digital_sim.domain.board_zones import BoardZones
from backend.digital_sim.domain.lane_departure_tracker import LaneDepartureEvent
from backend.digital_sim.domain.movement_controller import MovementController
from backend.digital_sim.domain.zone_tracker import CarZoneTracker, TileOccupancyTracker


def tile(variant, kind, x, y, connections, houses=()):
    return {
        "variant": variant, "type": kind, "x": x, "y": y,
        "rotation": 0, "connections": list(connections), "houseIds": list(houses),
    }


def board():
    return BoardZones.from_payload([
        tile("plain", "straight", 0, 0, "EW"),
        tile("4.3-straight", "straight", 1, 0, "EW", ["home-1", "home-2"]),
        tile("4.4-curve", "curve", 2, 0, "WN", ["home-3"]),
        tile("junction", "cross_split", 3, 0, "NESW"),
        tile("other", "straight", 5, 0, "EW"),
    ], map_rows=7)


class CarZoneTrackerTests(unittest.TestCase):
    def setUp(self):
        self.tracker = CarZoneTracker(board())

    def test_partial_residential_distance_across_tile_boundary(self):
        self.tracker.observe_movement((0.75, 6.5), (1.25, 6.5))
        self.assertAlmostEqual(self.tracker.km_residential, 0.025)
        self.assertAlmostEqual(self.tracker.distance_by_tile_km["plain"], 0.025)
        self.assertAlmostEqual(self.tracker.distance_by_tile_km["4.3-straight"], 0.025)
        self.assertEqual(self.tracker.passes_school_tiles, 1)
        self.assertEqual(self.tracker.passes_per_house, 2)

    def test_crosses_multiple_tiles_and_counts_each_visit(self):
        self.tracker.observe_movement((0.75, 6.5), (3.25, 6.5))
        self.assertAlmostEqual(self.tracker.km_residential, 0.2)
        self.assertEqual(self.tracker.passes_school_tiles, 2)
        self.assertEqual(self.tracker.junction_passes, 1)
        self.assertEqual(self.tracker.passes_per_house, 3)
        self.assertEqual(dict(self.tracker.house_passes), {
            "home-1": 1, "home-2": 1, "home-3": 1,
        })
        self.assertAlmostEqual(sum(self.tracker.distance_by_tile_km.values()), 0.25)

    def test_stationary_and_repeated_ticks_do_not_create_more_passes(self):
        self.tracker.observe_movement((0.5, 6.5), (1.1, 6.5))
        self.tracker.observe_movement((1.1, 6.5), (1.2, 6.5))
        for _ in range(10):
            self.tracker.observe_movement((1.2, 6.5), (1.2, 6.5))
        self.tracker.observe_movement((1.2, 6.5), (1.3, 6.5))
        self.assertEqual(self.tracker.passes_school_tiles, 1)
        self.assertAlmostEqual(self.tracker.km_residential, 0.03)

    def test_reentry_counts_after_leaving_a_tile(self):
        self.tracker.observe_movement((0.5, 6.5), (1.5, 6.5))
        self.tracker.observe_movement((1.5, 6.5), (0.5, 6.5))
        self.tracker.observe_movement((0.5, 6.5), (1.5, 6.5))
        self.assertEqual(self.tracker.passes_school_tiles, 2)
        self.assertEqual(self.tracker.passes_per_house, 4)

    def test_end_on_boundary_then_continue_does_not_double_count(self):
        self.tracker.observe_movement((0.8, 6.5), (1, 6.5))
        self.assertEqual(self.tracker.passes_school_tiles, 1)
        self.assertEqual(self.tracker.km_residential, 0)
        self.tracker.observe_movement((1, 6.5), (1.2, 6.5))
        self.assertEqual(self.tracker.passes_school_tiles, 1)
        self.assertAlmostEqual(self.tracker.km_residential, 0.02)

    def test_spawn_in_school_is_not_a_pass_and_does_not_lose_distance(self):
        self.tracker.observe_movement((1.1, 6.5), (1.2, 6.5))
        self.assertEqual(self.tracker.passes_school_tiles, 0)
        self.assertAlmostEqual(self.tracker.km_residential, 0.01)

    def test_corner_touch_does_not_create_phantom_pass(self):
        diagonal = BoardZones.from_payload([
            tile("start", "straight", 0, 0, "EW"),
            tile("4.3-straight", "straight", 1, 0, "EW", ["home"]),
            tile("end", "straight", 1, 1, "EW"),
        ], map_rows=7)
        tracker = CarZoneTracker(diagonal)
        tracker.observe_movement((0.5, 6.5), (1.5, 5.5))
        self.assertEqual(tracker.passes_school_tiles, 0)
        self.assertEqual(tracker.km_residential, 0)
        self.assertEqual(tracker.entries_by_tile["end"], 1)

    def test_empty_and_outside_board_segments_are_not_residential(self):
        self.tracker.observe_movement((-1, 6.5), (7.5, 6.5))
        self.assertAlmostEqual(self.tracker.km_residential, 0.2)
        self.assertAlmostEqual(sum(self.tracker.distance_by_tile_km.values()), 0.5)
        self.assertEqual(self.tracker.passes_school_tiles, 2)
        self.assertEqual(self.tracker.junction_passes, 1)

    def test_school_departure_uses_origin_and_sequence_not_current_position(self):
        # The plain tile is directly connected to the school.
        self.tracker.observe_departure(LaneDepartureEvent(1, 0.5, 6.5))
        self.tracker.observe_movement((0.5, 6.5), (3.5, 6.5))
        for _ in range(4):
            self.tracker.observe_departure(LaneDepartureEvent(1, 0.5, 6.5))
        self.tracker.observe_departure(LaneDepartureEvent(2, 3.5, 6.5))
        self.tracker.observe_departure(LaneDepartureEvent(3, 2.5, 6.5))
        self.tracker.observe_departure(LaneDepartureEvent(4, -1, 6.5))
        self.assertEqual(self.tracker.lane_departures_school_zone, 2)
        self.assertEqual(self.tracker.school_departures_by_tile["plain"], 1)
        self.assertEqual(self.tracker.school_departures_by_tile["4.4-curve"], 1)

    def test_missing_event_history_is_unknown(self):
        self.tracker.observe_departure(LaneDepartureEvent(2, 1.5, 6.5))
        self.assertIsNone(self.tracker.lane_departures_school_zone)
        self.assertIsNone(self.tracker.school_departures_by_tile)

    def test_invalid_movement_is_unknown_without_affecting_departures(self):
        self.tracker.observe_movement((0.5, 6.5), (float("nan"), 6.5))
        self.assertIsNone(self.tracker.km_residential)
        self.assertIsNone(self.tracker.passes_school_tiles)
        self.assertIsNone(self.tracker.house_passes)
        self.assertIsNone(self.tracker.entries_by_tile)
        self.assertEqual(self.tracker.lane_departures_school_zone, 0)

    def test_independent_trackers_and_immutable_measurement_snapshots(self):
        other = CarZoneTracker(self.tracker.board)
        snapshot = self.tracker.entries_by_tile
        self.tracker.observe_movement((0.5, 6.5), (1.5, 6.5))
        self.assertEqual(snapshot["4.3-straight"], 0)
        self.assertEqual(other.passes_school_tiles, 0)
        self.assertEqual(other.passes_per_house, 0)
        with self.assertRaises(TypeError):
            snapshot["4.3-straight"] = 20


class OccupancyTrackerTests(unittest.TestCase):
    def test_peak_uses_simultaneous_positions_not_cumulative_visits(self):
        tracker = TileOccupancyTracker(board())
        self.assertIsNone(tracker.max_cars_same_tile)
        tracker.observe([{"x": 0.5, "y": 6.5}, {"x": 1.5, "y": 6.5}])
        self.assertEqual(tracker.max_cars_same_tile, 1)
        tracker.observe([{"x": 1.2, "y": 6.5}, {"x": 1.7, "y": 6.5}])
        self.assertEqual(tracker.max_cars_same_tile, 2)
        tracker.observe([{"x": 2.5, "y": 6.5}, {"x": 3.5, "y": 6.5}])
        self.assertEqual(tracker.max_cars_same_tile, 2)
        self.assertEqual(tracker.peak_by_tile["4.3-straight"], 2)
        self.assertEqual(tracker.peak_by_tile["junction"], 1)

    def test_empty_off_board_and_invalid_positions(self):
        tracker = TileOccupancyTracker(board())
        tracker.observe([])
        self.assertIsNone(tracker.max_cars_same_tile)
        tracker.observe([{"x": -1, "y": 6.5}])
        self.assertEqual(tracker.max_cars_same_tile, 0)
        tracker.observe([{"x": 1.5, "y": 6.5}, None])
        self.assertIsNone(tracker.max_cars_same_tile)
        self.assertIsNone(tracker.peak_by_tile)

    def test_new_run_starts_with_new_peak(self):
        first = TileOccupancyTracker(board())
        first.observe([{"x": 1.2, "y": 6.5}] * 3)
        second = TileOccupancyTracker(first.board)
        second.observe([{"x": 1.2, "y": 6.5}])
        self.assertEqual(first.max_cars_same_tile, 3)
        self.assertEqual(second.max_cars_same_tile, 1)


class MovementSegmentTests(unittest.TestCase):
    def test_final_waypoint_snap_does_not_create_measured_distance_or_pass(self):
        controller = MovementController(
            [{"x": 0.9, "y": 6.5}, {"x": 1.04, "y": 6.5}], 0.5, dt=0.1,
        )
        tracker = CarZoneTracker(board())
        controller.update()
        self.assertTrue(controller.finished)
        self.assertEqual(controller.position["x"], 1.04)
        self.assertAlmostEqual(controller.last_movement[1][0], 0.95)
        tracker.observe_movement(*controller.last_movement)
        self.assertEqual(tracker.passes_school_tiles, 0)
        self.assertEqual(tracker.km_residential, 0)
        self.assertAlmostEqual(controller.distance_travelled, 0.05)
        controller.update()
        self.assertIsNone(controller.last_movement)
        controller.reset_for_new_trip()
        self.assertIsNone(controller.last_movement)
        self.assertEqual(controller.position["x"], 0.9)

    def test_stationary_update_clears_previous_segment(self):
        controller = MovementController(
            [{"x": 0.5, "y": 6.5}, {"x": 6.5, "y": 6.5}], 0.5,
        )
        controller.update()
        self.assertIsNotNone(controller.last_movement)
        controller.target_speed = 0
        controller.update()
        self.assertIsNone(controller.last_movement)


@unittest.skipUnless(find_spec("mesa"), "Mesa is required for simulation integration")
class SpatialModelIntegrationTests(unittest.TestCase):
    def make_model(self, *, demo=True, layout=True, car_count=2):
        from backend.digital_sim.domain.car_model import CarModel

        cars = [{
            "id": index, "maxPackages": 1, "routeName": "route",
            "routeWaypoints": [{"x": x, "y": 6.5}, {"x": 4.5, "y": 6.5}],
        } for index, x in enumerate((0.8, 1.2)[:car_count], start=1)]
        return CarModel(
            cars=cars, car_target_speed=100, scenario_name="zone-test",
            houses=[], map_rows=7, demo_mode=demo,
            demo_routes={car["id"]: [{
                "name": "route", "waypoints": car["routeWaypoints"],
            }] for car in cars} if demo else None,
            board_zones=board() if layout else None,
        )

    def test_model_collects_actual_movements_and_common_tick_peak(self):
        model = self.make_model()
        agents = sorted(model.agents, key=lambda car: car.id)
        self.assertEqual(model.tile_occupancy.max_cars_same_tile, 1)
        for _ in range(3):
            model.step()
        self.assertEqual(agents[0].zone_tracker.passes_school_tiles, 1)
        self.assertEqual(agents[1].zone_tracker.passes_school_tiles, 0)
        self.assertAlmostEqual(agents[0].zone_tracker.km_residential, 0.001)
        self.assertAlmostEqual(agents[1].zone_tracker.km_residential, 0.021)
        self.assertEqual(model.tile_occupancy.max_cars_same_tile, 2)
        # Repeated reads do not observe steps or change measurements.
        first = agents[0].zone_tracker.entries_by_tile
        self.assertEqual(first, agents[0].zone_tracker.entries_by_tile)

    def test_lane_departures_are_logged_once_with_actual_event_origin(self):
        model = self.make_model(car_count=1)
        agent = next(iter(model.agents))
        agent._movement_controller.position = {"x": 1.5, "y": 6.7}
        model.step()
        model.step()
        self.assertEqual(agent.lane_departures, 1)
        self.assertEqual(agent.zone_tracker.lane_departures_school_zone, 1)
        agent._movement_controller.position = {"x": 1.7, "y": 6.5}
        model.step()
        agent._movement_controller.position = {"x": 1.8, "y": 6.7}
        model.step()
        self.assertEqual(agent.lane_departures, 2)
        self.assertEqual(agent.zone_tracker.lane_departures_school_zone, 2)

    def test_route_restart_keeps_measurements_without_counting_teleport(self):
        model = self.make_model(car_count=1)
        agent = next(iter(model.agents))
        for _ in range(3):
            model.step()
        before = agent.zone_tracker
        count = before.passes_school_tiles
        agent._movement_controller.finished = True
        model.step()
        self.assertIs(agent.zone_tracker, before)
        self.assertEqual(before.passes_school_tiles, count)
        self.assertAlmostEqual(before.km_residential, 0.001)
        self.assertLess(agent.position["x"], 1)

    def test_parked_cars_do_not_generate_passes_or_distance(self):
        model = self.make_model(demo=False)
        for _ in range(3):
            model.step()
        for agent in model.agents:
            self.assertEqual(agent.zone_tracker.passes_school_tiles, 0)
            self.assertEqual(agent.zone_tracker.km_residential, 0)
        self.assertEqual(model.tile_occupancy.max_cars_same_tile, 1)

    def test_no_board_means_no_spatial_tracker_and_new_run_is_independent(self):
        old = self.make_model(layout=False)
        self.assertIsNone(old.tile_occupancy)
        self.assertTrue(all(agent.zone_tracker is None for agent in old.agents))
        first = self.make_model()
        for _ in range(3):
            first.step()
        second = self.make_model()
        self.assertEqual(second.tile_occupancy.max_cars_same_tile, 1)
        self.assertTrue(all(agent.zone_tracker.passes_school_tiles == 0
                            for agent in second.agents))


if __name__ == "__main__":
    unittest.main()
