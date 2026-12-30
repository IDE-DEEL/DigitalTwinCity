"""Calculate one stakeholder's criterion scores from an indicator snapshot."""

from math import fsum

from backend.score.stakeholder.definitions import StakeholderRole
from backend.score.stakeholder.formula_engine import evaluate_formula, validate_formula
from backend.score.stakeholder.models import IndicatorSet
from backend.score.stakeholder.results import CriterionScore, StakeholderScore


class StakeholderCalculator:
    """Stateless evaluator, independent of the simulation and legacy scoring."""

    def calculate(self, role: StakeholderRole, indicators: IndicatorSet) -> StakeholderScore:
        """Evaluate every selected criterion and return its score breakdown."""
        if not isinstance(role, StakeholderRole):
            raise ValueError("A valid StakeholderRole is required.")
        if not isinstance(indicators, IndicatorSet):
            raise ValueError("A valid IndicatorSet is required.")

        # Use precisely the fleet measurements referenced by each formula.
        results = []
        for criterion, weight in zip(role.criteria, role.normalized_weights, strict=True):
            required = validate_formula(criterion.formula)
            score = evaluate_formula(criterion.formula, indicators)
            used = {key: indicators.fleet[key] for key in sorted(required)}
            contribution = weight * score
            results.append(CriterionScore(criterion, used, score, contribution))

        # A weighted mean is bounded by the criterion scores. Clamp only
        # floating-point drift at the boundaries; retain unrounded contributions.
        total = min(100.0, max(0.0, fsum(item.contribution for item in results)))
        return StakeholderScore(
            run_id=indicators.run_id,
            role=role,
            criteria=tuple(results),
            total=total,
        )
