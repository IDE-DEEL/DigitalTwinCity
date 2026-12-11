from dataclasses import FrozenInstanceError, fields, replace
import unittest

from backend.score import constants
from backend.score.config import ADVANCED_CONFIG
from backend.score.models import ScoreAdvancedConfig


class ScoreAdvancedConfigTests(unittest.TestCase):
    def test_defaults_match_existing_constants(self):
        for field in fields(ScoreAdvancedConfig):
            with self.subTest(field=field.name):
                self.assertEqual(getattr(ADVANCED_CONFIG, field.name),
                                 getattr(constants, field.name.upper()))

    def test_configuration_is_immutable(self):
        with self.assertRaises(FrozenInstanceError):
            ADVANCED_CONFIG.wrong_way_penalty = 50

    def test_custom_configuration_preserves_defaults(self):
        custom = replace(ADVANCED_CONFIG, wrong_way_penalty=50)
        self.assertEqual(custom.wrong_way_penalty, 50)
        self.assertEqual(ADVANCED_CONFIG.wrong_way_penalty, 30)
