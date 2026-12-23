"""Tests for physical tile identities and dynamic spatial zones."""

import unittest
from importlib.util import find_spec
from dataclasses import FrozenInstanceError

from pydantic import ValidationError

from backend.digital_sim.controller.v1.simulation_validator import SimulationStartPayload
from backend.digital_sim.domain.board_zones import BoardZones


def tile(variant, kind, x, y, connections, houses=(), rotation=0):
    return {
        "variant": variant, "type": kind, "x": x, "y": y,
        "rotation": rotation, "connections": list(connections),
        "houseIds": list(houses),
    }


def start_payload():
    return {
        "carTargetSpeed": 50, "simulationSpeed": 1,
        "cars": [{"id": 1, "maxPackages": 5, "routeName": "route",
                  "routeWaypoints": [{"x": 1, "y": 1}, {"x": 2, "y": 1}]}],
        "scenario": {"name": "test", "houses": [{
            "houseInstanceId": "house-1", "expectedPackages": 1,
            "roadCoords": [{"x": 1, "y": 1}, {"x": 2, "y": 1},
                           {"x": 2, "y": 2}, {"x": 1, "y": 2}],
        }]},
        "housesOnRoutes": {"route": ["house-1"]}, "mapRows": 7,
    }


class BoardZonesTests(unittest.TestCase):
    def zones(self, *tiles):
        return BoardZones.from_payload(list(tiles), map_rows=7)

    def test_school_zone_uses_reciprocal_connections(self):
        zones = self.zones(
            tile("4.3-straight", "straight", 2, 2, "EW"),
            tile("4.4-curve", "curve", 3, 2, "WN"),
            tile("cross", "cross_split", 1, 2, "NESW"),
            tile("north", "straight", 2, 1, "NS"),
            tile("disconnected", "straight", 3, 1, "EW"),
            tile("second-neighbour", "straight", 0, 2, "EW"),
        )
        self.assertEqual(zones.school_tiles, {"4.3-straight", "4.4-curve"})
        self.assertEqual(zones.school_zone_tiles, {
            "4.3-straight", "4.4-curve", "cross",
        })
        self.assertEqual(zones.junction_tiles, {"cross"})

    def test_zones_follow_moved_pieces(self):
        school = tile("4.3-straight", "straight", 1, 1, "NS")
        house = tile("2.2-curve", "curve", 1, 2, "NE", ["house-1"])
        junction = tile("cross", "cross_split", 2, 2, "NESW")
        original = self.zones(school, house, junction)
        school.update(x=5, y=4, rotation=90, connections=["E", "W"])
        house.update(x=4, y=4, connections=["E", "S"])
        junction.update(x=5, y=3)
        moved = self.zones(school, house, junction)
        self.assertEqual(original.tile_at(1.5, 5.5).variant, school["variant"])
        self.assertIsNone(moved.tile_at(1.5, 5.5))
        self.assertEqual(moved.tile_at(5.5, 2.5).variant, school["variant"])
        self.assertEqual(moved.school_zone_tiles, {school["variant"], house["variant"]})
        self.assertEqual(moved.residential_tiles, {house["variant"]})
        self.assertEqual(moved.junction_tiles, {"cross"})
        self.assertEqual(moved.tile_at(5.5, 3.5).variant, "cross")

    def test_mathematical_coordinates_and_half_open_boundaries(self):
        zones = self.zones(
            tile("a", "straight", 0, 0, "NS"),
            tile("b", "straight", 1, 1, "NS"),
            tile("c", "straight", 6, 6, "NS"),
        )
        self.assertEqual(zones.tile_at(0, 7).variant, "a")
        self.assertEqual(zones.tile_at(1, 6).variant, "b")
        self.assertEqual(zones.tile_at(6.999, 0.001).variant, "c")
        for coordinates in [(0, 0), (7, 7), (-0.001, 7), (0, 7.01),
                            (2, 5), (float("nan"), 1), (0, float("inf")),
                            (True, 1), ("0", 1)]:
            with self.subTest(coordinates=coordinates):
                self.assertIsNone(zones.tile_at(*coordinates))

    def test_all_junction_types_and_no_school(self):
        kinds = ["t_split", "cross_split", "roundabout", "t_split_in", "t_split_out"]
        zones = self.zones(*(tile(kind, kind, i, 0, "NES")
                             for i, kind in enumerate(kinds)))
        self.assertEqual(zones.junction_tiles, set(kinds))
        self.assertEqual(zones.school_tiles, frozenset())
        self.assertEqual(zones.school_zone_tiles, frozenset())

    def test_snapshot_is_immutable(self):
        data = tile("a", "straight", 0, 0, "NS", ["house-1"])
        zones = self.zones(data)
        data["connections"].clear()
        data["houseIds"].clear()
        self.assertEqual(zones.tiles[0].connections, ("N", "S"))
        self.assertEqual(zones.tiles[0].house_ids, ("house-1",))
        with self.assertRaises(FrozenInstanceError):
            zones.tiles[0].x = 2
        with self.assertRaises(FrozenInstanceError):
            zones.school_zone_tiles = frozenset({"a"})

    def test_invalid_layouts_are_rejected(self):
        valid = tile("a", "straight", 0, 0, "NS", ["house-1"])
        cases = [
            [], [valid, dict(valid, x=1)], [valid, dict(valid, variant="b")],
            [valid, dict(valid, variant="b", x=1)],
            [dict(valid, x=7)], [dict(valid, y=-1)], [dict(valid, x=True)],
            [dict(valid, rotation=45)], [dict(valid, type="unknown")],
            [dict(valid, connections=["N", "N"])], [dict(valid, connections=["X"])],
            [dict(valid, houseIds=["house-1", "house-1"])],
            [dict(valid, unexpected=True)], [{}],
        ]
        for data in cases:
            with self.subTest(data=data), self.assertRaises(ValueError):
                BoardZones.from_payload(data, map_rows=7)

    def test_validator_keeps_legacy_payload_and_accepts_board(self):
        parameters = start_payload()
        self.assertIsNone(SimulationStartPayload.model_validate(parameters).boardTiles)
        self.assertIsNone(BoardZones.from_payload(None, map_rows=7))
        parameters["boardTiles"] = [tile("4.3-straight", "straight", 1, 1, "NS")]
        self.assertEqual(SimulationStartPayload.model_validate(parameters).boardTiles,
                         parameters["boardTiles"])

    def test_validator_rejects_bad_board_before_start(self):
        parameters = start_payload()
        parameters["boardTiles"] = [tile("a", "straight", 10, 0, "NS")]
        with self.assertRaises(ValidationError):
            SimulationStartPayload.model_validate(parameters)


@unittest.skipUnless(find_spec("mesa"), "Mesa is required for simulation integration")
class BoardZonesIntegrationTests(unittest.TestCase):
    def test_service_snapshots_board_for_each_new_run(self):
        from backend.digital_sim.service.simulation_service import SimulationService

        service = SimulationService()
        self.addCleanup(service.dispose)
        parameters = start_payload()
        parameters["boardTiles"] = [tile("4.3-straight", "straight", 1, 1, "NS")]
        self.assertEqual(service.start_simulation(parameters)["status"], "simulation_started")
        original = service.model.board_zones
        parameters["boardTiles"][0]["x"] = 4
        self.assertEqual(original.tile_at(1.5, 5.5).variant, "4.3-straight")

        invalid = start_payload()
        invalid["boardTiles"] = [tile("a", "straight", 7, 0, "NS")]
        with self.assertRaises(ValueError):
            service.start_simulation(invalid)
        self.assertIs(service.model.board_zones, original)

        next_run = start_payload()
        next_run["boardTiles"] = parameters["boardTiles"]
        service.start_simulation(next_run)
        self.assertIsNone(service.model.board_zones.tile_at(1.5, 5.5))
        self.assertEqual(service.model.board_zones.tile_at(4.5, 5.5).variant,
                         "4.3-straight")

        service.start_simulation(start_payload())
        self.assertIsNone(service.model.board_zones)


if __name__ == "__main__":
    unittest.main()
