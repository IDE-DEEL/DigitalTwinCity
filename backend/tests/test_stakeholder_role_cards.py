import copy
import unittest

from backend.score.stakeholder.catalogue import CRITERION_CATALOGUE, INDICATOR_CATALOGUE
from backend.score.stakeholder.definitions import StakeholderRole
from backend.score.stakeholder.formula_engine import validate_formula
from backend.score.stakeholder.models import IndicatorSet
from backend.score.stakeholder.role_cards import (
    CRITERION_STARTERS,
    ROLE_CARDS,
    get_role_configuration_catalogue,
)
from backend.score.stakeholder.stakeholder_calculator import StakeholderCalculator


class StakeholderRoleCardTests(unittest.TestCase):
    def test_exactly_the_seven_agreed_roles(self):
        self.assertEqual(
            [card.label_nl for card in ROLE_CARDS.values()],
            ["Mobiliteit", "Gezonde leefomgeving", "Openbare ruimte & groen",
             "Energie", "Logistiek bedrijf", "Bewoners", "Schoolbestuur"],
        )
        self.assertEqual(len(set(ROLE_CARDS)), 7)
        for card in ROLE_CARDS.values():
            with self.subTest(role=card.id):
                data = card.to_dict()
                for field in ("labels", "descriptions", "interests"):
                    self.assertTrue(all(data[field][lang].strip() for lang in ("nl", "en")))
                self.assertEqual(StakeholderRole.from_dict(data["definition"]), card.definition)
                self.assertGreater(card.definition.total_weight, 0)
                for example in data["examples"].values():
                    self.assertTrue(example["nl"].strip())
                    self.assertTrue(example["en"].strip())

    def test_default_formulas_exist_for_every_catalogue_criterion(self):
        self.assertEqual(set(CRITERION_STARTERS), set(CRITERION_CATALOGUE))
        for starter in CRITERION_STARTERS.values():
            with self.subTest(criterion=starter.definition.criterion):
                references = validate_formula(starter.definition.formula)
                self.assertTrue(references)
                self.assertLessEqual(references, set(INDICATOR_CATALOGUE))
                self.assertGreater(starter.definition.weight, 0)

    def test_all_role_cards_are_calculable_on_a_complete_indicator_set(self):
        snapshot = IndicatorSet(
            run_id="role-cards", source="test",
            fleet={item: 1 for item in INDICATOR_CATALOGUE},
        )
        calculator = StakeholderCalculator()
        for card in ROLE_CARDS.values():
            with self.subTest(role=card.id):
                references = calculator.validate_role(card.definition)
                self.assertTrue(all(references))
                result = calculator.calculate(card.definition, snapshot)
                self.assertGreaterEqual(result.total, 0)
                self.assertLessEqual(result.total, 100)
                self.assertAlmostEqual(sum(item.contribution for item in result.criteria), result.total)

    def test_school_board_preserves_the_worked_example(self):
        school = ROLE_CARDS["school_board"].definition
        self.assertEqual(
            [(item.criterion, item.formula, item.weight) for item in school.criteria],
            [
                ("road_safety", "scale(lane_departures_school_zone, 3, 0)", 60.0),
                ("liveability", "scale(passes_school_tiles, 20, 0)", 40.0),
            ],
        )
        snapshot = IndicatorSet(
            run_id="school", source="test",
            fleet={"lane_departures_school_zone": 1, "passes_school_tiles": 8},
        )
        self.assertAlmostEqual(StakeholderCalculator().calculate(school, snapshot).total, 64.0)

    def test_catalogue_returns_independent_serialized_copies(self):
        first = get_role_configuration_catalogue()
        original = copy.deepcopy(first)
        first["roles"][0]["definition"]["criteria"][0]["weight"] = 0
        first["roles"][1]["descriptions"]["nl"] = "Changed"
        first["criterionDefaults"]["road_safety"]["definition"]["why"] = ""
        first["criteria"].clear()
        self.assertEqual(get_role_configuration_catalogue(), original)


if __name__ == "__main__":
    unittest.main()
