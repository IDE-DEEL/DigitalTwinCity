import json
import unittest
from dataclasses import FrozenInstanceError

from backend.score.stakeholder.catalogue import (
    CATALOGUE_VERSION,
    CRITERION_CATALOGUE,
    INDICATOR_CATALOGUE,
    CollectionStatus,
    Scope,
    get_catalogue,
)


class StakeholderCatalogueTests(unittest.TestCase):
    def test_pilot_catalogue_contains_the_school_board_example(self):
        for indicator_id in ("lane_departures_school_zone", "passes_school_tiles"):
            with self.subTest(indicator=indicator_id):
                definition = INDICATOR_CATALOGUE[indicator_id]
                self.assertIn(Scope.FLEET, definition.scopes)
                self.assertIn(Scope.CAR, definition.scopes)
                self.assertTrue(definition.is_count)
                self.assertEqual(definition.collection_status, CollectionStatus.REQUIRES_TRACKING)

        self.assertEqual(CRITERION_CATALOGUE["road_safety"].value, "safety")
        self.assertEqual(CRITERION_CATALOGUE["liveability"].value, "health")

    def test_fixed_criteria_match_design(self):
        self.assertEqual(set(CRITERION_CATALOGUE), {
            "air_quality", "traffic_congestion", "road_safety", "liveability",
            "energy_grid", "cost_effectiveness", "service_level", "vehicle_condition",
        })

    def test_indicator_metadata_is_complete(self):
        self.assertEqual(len(INDICATOR_CATALOGUE), 13)
        for key, definition in INDICATOR_CATALOGUE.items():
            with self.subTest(indicator=key):
                self.assertEqual(key, definition.id)
                self.assertTrue(key.isidentifier())
                self.assertTrue(definition.label)
                self.assertTrue(definition.unit)
                self.assertTrue(definition.description)
                self.assertTrue(definition.rationale)
                self.assertTrue(definition.source_variables)
                self.assertTrue(definition.aggregation)
                self.assertIn(Scope.FLEET, definition.scopes)
        for key, criterion in CRITERION_CATALOGUE.items():
            with self.subTest(criterion=key):
                self.assertEqual(key, criterion.id)
                self.assertTrue(criterion.description)
                self.assertTrue(criterion.value)
                self.assertTrue(criterion.rationale)

    def test_static_legacy_inputs_are_not_exposed_as_indicators(self):
        for key in ("co2_emission_g_per_km", "pid_crash_value", "pid_wear_value", "is_rush_hour"):
            self.assertNotIn(key, INDICATOR_CATALOGUE)

    def test_definitions_and_catalogue_are_read_only(self):
        with self.assertRaises(TypeError):
            INDICATOR_CATALOGUE["new"] = INDICATOR_CATALOGUE["km_total"]
        with self.assertRaises(FrozenInstanceError):
            INDICATOR_CATALOGUE["km_total"].unit = "m"
        with self.assertRaises(TypeError):
            CRITERION_CATALOGUE["new"] = CRITERION_CATALOGUE["road_safety"]
        with self.assertRaises(FrozenInstanceError):
            CRITERION_CATALOGUE["road_safety"].value = "health"

    def test_catalogue_serialization_is_json_compatible_and_independent(self):
        payload = get_catalogue()
        self.assertEqual(json.loads(json.dumps(payload)), payload)
        self.assertEqual(payload["catalogueVersion"], CATALOGUE_VERSION)

        payload["indicators"][0]["sourceVariables"].clear()
        payload["criteria"][0]["label"] = "Changed"

        fresh = get_catalogue()
        self.assertTrue(fresh["indicators"][0]["sourceVariables"])
        self.assertNotEqual(fresh["criteria"][0]["label"], "Changed")


if __name__ == "__main__":
    unittest.main()
