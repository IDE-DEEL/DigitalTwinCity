import importlib.util
import unittest
from dataclasses import FrozenInstanceError

from backend.digital_sim.domain.lane_departure_tracker import LaneDepartureTracker
from backend.digital_sim.domain.movement_controller import MovementController
from backend.digital_sim.service.simulation_indicator_source import SimulationIndicatorSource


ROUTE = [{"x": 0.0, "y": 0.0}, {"x": 10.0, "y": 0.0}]


def movement(**kwargs):
    return MovementController(waypoints=ROUTE, target_speed=0.5, dt=0.2, **kwargs)


def observe_position(controller, y, x=1.0):
    # Force a known starting position, then exercise the real movement update.
    controller.position = {"x": x, "y": y}
    controller.update()


class LaneDepartureTrackerTests(unittest.TestCase):
    def test_only_transitions_into_an_off_lane_state_count(self):
        tracker = LaneDepartureTracker()
        sequence = [False, True, True, True, False, False, True, True]
        counts = [0, 1, 1, 1, 1, 1, 2, 2]
        for index, (outside, expected) in enumerate(zip(sequence, counts)):
            with self.subTest(step=index):
                tracker.observe(outside, x=float(index), y=0.2)
                self.assertEqual(tracker.count, expected)

    def test_latest_event_preserves_the_first_off_lane_position(self):
        tracker = LaneDepartureTracker()
        self.assertIsNone(tracker.last_event)
        tracker.observe(True, x=1.25, y=2.35)
        first = tracker.last_event
        tracker.observe(True, x=4.5, y=6.7)
        self.assertIs(tracker.last_event, first)
        self.assertEqual((first.sequence, first.x, first.y), (1, 1.25, 2.35))
        with self.assertRaises(FrozenInstanceError):
            first.x = 0

        tracker.observe(False, x=5.0, y=6.0)
        tracker.observe(True, x=6.0, y=7.0)
        self.assertEqual(tracker.last_event.sequence, 2)

    def test_closing_episode_retains_run_history(self):
        tracker = LaneDepartureTracker()
        tracker.observe(True, x=1, y=2)
        event = tracker.last_event
        tracker.end_episode()
        self.assertEqual(tracker.count, 1)
        self.assertIs(tracker.last_event, event)
        tracker.observe(True, x=3, y=4)
        self.assertEqual(tracker.count, 2)


class MovementLaneDepartureTests(unittest.TestCase):
    def test_actual_movement_check_counts_departures_without_changing_legacy_flags(self):
        controller = movement()
        for y, count, outside in (
            (0.0, 0, False),
            (0.3, 1, True),
            (0.4, 1, True),
            (0.5, 1, True),
            (0.0, 1, False),
            (0.3, 2, True),
        ):
            with self.subTest(y=y, count=count):
                observe_position(controller, y)
                self.assertEqual(controller.lane_departure_tracker.count, count)
                self.assertEqual(controller.is_out_of_lane, outside)
                self.assertEqual(controller.went_out_of_lane, count > 0)

    def test_threshold_uses_the_existing_strict_comparison(self):
        controller = movement()
        observe_position(controller, controller.out_of_lane_threshold)
        self.assertEqual(controller.lane_departure_tracker.count, 0)
        observe_position(controller, controller.out_of_lane_threshold + 0.001)
        self.assertEqual(controller.lane_departure_tracker.count, 1)

    def test_event_uses_the_measured_position_before_movement(self):
        controller = movement()
        observe_position(controller, 0.3, x=2.5)
        event = controller.lane_departure_tracker.last_event
        self.assertEqual((event.x, event.y), (2.5, 0.3))
        self.assertNotEqual(controller.position, {"x": event.x, "y": event.y})

    def test_stationary_steps_do_not_end_an_active_departure(self):
        controller = movement()
        observe_position(controller, 0.3)
        controller.target_speed = 0
        for _ in range(5):
            controller.update()
        self.assertEqual(controller.lane_departure_tracker.count, 1)
        controller.target_speed = 0.5
        observe_position(controller, 0.3)
        self.assertEqual(controller.lane_departure_tracker.count, 1)

    def test_trip_reset_preserves_count_and_allows_next_departure(self):
        controller = movement()
        observe_position(controller, 0.3)
        controller.reset_for_new_trip()
        self.assertEqual(controller.lane_departure_tracker.count, 1)
        self.assertTrue(controller.went_out_of_lane)
        observe_position(controller, 0.3)
        self.assertEqual(controller.lane_departure_tracker.count, 2)

    def test_replacement_controller_retains_run_level_tracker(self):
        first = movement()
        observe_position(first, 0.3)
        old_event = first.lane_departure_tracker.last_event
        replacement = movement(lane_departure_tracker=first.lane_departure_tracker)
        self.assertEqual(replacement.lane_departure_tracker.count, 1)
        self.assertIs(replacement.lane_departure_tracker.last_event, old_event)
        self.assertFalse(replacement.went_out_of_lane)
        observe_position(replacement, 0.3)
        self.assertEqual(replacement.lane_departure_tracker.count, 2)

    def test_vehicle_and_run_counters_are_independent(self):
        first = movement()
        second = movement()
        observe_position(first, 0.3)
        self.assertEqual(first.lane_departure_tracker.count, 1)
        self.assertEqual(second.lane_departure_tracker.count, 0)


@unittest.skipUnless(importlib.util.find_spec("mesa"), "Mesa is required for CarAgent integration")
class CarAgentLaneDepartureTests(unittest.TestCase):
    def test_demo_route_switch_preserves_counts_exposed_by_source(self):
        import mesa

        from backend.digital_sim.domain.car_agent import CarAgent
        from backend.digital_sim.domain.route import Route

        model = mesa.Model()
        model.delta_time = 0.2
        model.demo_mode = True
        model.demo_routes = {1: [{"name": "next", "waypoints": ROUTE}]}
        model.houses = {}
        agent = CarAgent(model, id=1, route=Route("first", ROUTE, []), car_scaled_speed=0.5)

        source = SimulationIndicatorSource(model)
        self.assertEqual(source.collect_indicators("run").fleet["lane_departures"], 0)

        agent._movement_controller.position = {"x": 1.0, "y": 0.3}
        agent.agent_cycle()
        first = source.collect_indicators("run")
        self.assertEqual(agent.lane_departures, 1)
        self.assertEqual(first.fleet["lane_departures"], 1)
        self.assertEqual(agent.last_lane_departure.sequence, 1)

        # The next cycle replaces the controller because the route ended.
        agent._movement_controller.finished = True
        agent.agent_cycle()
        self.assertEqual(agent.route.name, "next")
        self.assertEqual(agent.lane_departures, 1)

        agent._movement_controller.position = {"x": 1.0, "y": 0.3}
        agent.agent_cycle()
        self.assertEqual(agent.lane_departures, 2)
        self.assertEqual(agent.last_lane_departure.sequence, 2)
        self.assertEqual(source.collect_indicators("run").fleet["lane_departures"], 2)
        self.assertEqual(first.fleet["lane_departures"], 1)


if __name__ == "__main__":
    unittest.main()
