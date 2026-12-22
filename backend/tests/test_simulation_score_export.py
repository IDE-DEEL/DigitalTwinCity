"""Verify that simulation CSV exports identify the actual scoring configuration."""

import csv
import io
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import pandas as pd

from backend.digital_sim.controller.v1.score_config_validator import ScoreConfigPayload
from backend.digital_sim.service.simulation_service import SimulationService


class SimulationScoreExportTests(unittest.TestCase):
    def setUp(self):
        self.service = SimulationService()
        self.agent_data = pd.DataFrame(
            {"distance_travelled": [1.234, 2.345, 3.456], "packages_delivered": [1, 2, 3]},
            index=pd.MultiIndex.from_tuples(
                [(0, 1), (0, 2), (1, 1)], names=["Step", "AgentID"]
            ),
        )
        self.model_data = pd.DataFrame(
            {"total_packages_undelivered": [5, 2]}, index=[0, 1]
        )

        def make_model(**kwargs):
            return SimpleNamespace(
                agents=[],
                get_simulation_state=lambda: {},
                datacollector=SimpleNamespace(
                    get_agent_vars_dataframe=lambda: self.agent_data.copy(),
                    get_model_vars_dataframe=lambda: self.model_data.copy(),
                ),
            )

        model_patch = patch(
            "backend.digital_sim.service.simulation_service.CarModel",
            side_effect=make_model,
        )
        model_patch.start()
        self.addCleanup(model_patch.stop)

    def read_export(self):
        reader = csv.DictReader(io.StringIO(self.service.export_data_as_csv()))
        rows = list(reader)
        return reader.fieldnames, rows

    def assert_config_columns(self, rows, expected):
        for row in rows:
            for group, prefix in (
                ("weights", "score_weight"),
                ("advanced", "score_advanced"),
                ("fixed", "score_fixed"),
            ):
                for name, value in expected[group].items():
                    self.assertEqual(float(row[f"{prefix}_{name}"]), value)

    def test_default_configuration_and_existing_metrics_are_exported(self):
        expected = self.service.start_simulation({})["score_config"]
        headers, rows = self.read_export()
        self.assertEqual(headers[:5], [
            "Step", "AgentID", "distance_travelled", "packages_delivered",
            "total_packages_undelivered",
        ])
        self.assertEqual(len(rows), 3)
        self.assertEqual(len(headers), 5 + 6 + 9 + 8)
        self.assertEqual([row["Step"] for row in rows], ["0", "0", "1"])
        self.assertEqual([row["AgentID"] for row in rows], ["1", "2", "1"])
        self.assertEqual([row["total_packages_undelivered"] for row in rows], ["5", "5", "2"])
        self.assertEqual([row["packages_delivered"] for row in rows], ["1", "2", "3"])
        self.assertEqual(float(rows[0]["distance_travelled"]), 1.23)
        self.assert_config_columns(rows, expected)

    def test_custom_values_and_zero_weights_are_exported_after_stop(self):
        config = ScoreConfigPayload().model_dump()
        config["weights"]["environment"] = 0.0
        config["advanced"]["speedWearFactor"] = 0.123456789
        expected = self.service.start_simulation({"scoreConfig": config})["score_config"]
        # The request object may change after the start, but the run settings must not.
        config["weights"]["environment"] = 20.0
        config["advanced"]["speedWearFactor"] = 2.0
        self.service.stop_simulation()
        _, rows = self.read_export()
        self.assert_config_columns(rows, expected)
        self.assertEqual(float(rows[0]["score_weight_environment"]), 0.0)
        self.assertEqual(float(rows[0]["score_advanced_speedWearFactor"]), 0.123456789)

    def test_new_run_exports_its_own_settings(self):
        config = ScoreConfigPayload().model_dump()
        config["weights"]["safety"] = 20.0
        self.service.start_simulation({"scoreConfig": config})
        first = self.service.export_data_as_csv()
        expected = self.service.start_simulation({})["score_config"]
        _, rows = self.read_export()
        self.assert_config_columns(rows, expected)
        self.assertNotEqual(first, self.service.export_data_as_csv())

    def test_missing_model_still_returns_none(self):
        self.assertIsNone(self.service.export_data_as_csv())

    def test_empty_data_preserves_headers_without_inventing_agent_rows(self):
        self.agent_data = self.agent_data.iloc[:0]
        self.service.start_simulation({})
        headers, rows = self.read_export()
        self.assertIn("score_weight_environment", headers)
        self.assertIn("score_advanced_wrongWayPenalty", headers)
        self.assertEqual(rows, [])


if __name__ == "__main__":
    unittest.main()
