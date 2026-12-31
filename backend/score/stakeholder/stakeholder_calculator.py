"""Calculate one stakeholder's criterion scores from an indicator snapshot."""

from collections.abc import Iterable
from math import fsum

from backend.score.stakeholder.definitions import StakeholderRole
from backend.score.stakeholder.formula_engine import (
    FormulaError,
    MissingIndicatorError,
    evaluate_formula,
    validate_formula,
)
from backend.score.stakeholder.models import IndicatorSet
from backend.score.stakeholder.results import (
    CriterionScore,
    StakeholderFailure,
    StakeholderScore,
)


class StakeholderCalculationError(ValueError):
    """Expected invalid-input or formula failure, with context for the caller."""

    def __init__(
        self,
        message: str,
        *,
        stage: str,
        stakeholder: str | None = None,
        criterion: str | None = None,
        indicator: str | None = None,
    ):
        self.stage = stage
        self.stakeholder = stakeholder
        self.criterion = criterion
        self.indicator = indicator
        context = []
        if stakeholder is not None:
            context.append(f"Stakeholder {stakeholder!r}")
        if criterion is not None:
            context.append(f"criterion {criterion!r}")
        context.append(message)
        super().__init__(": ".join(context))


def _validate_indicator_set(indicators: IndicatorSet) -> None:
    if not isinstance(indicators, IndicatorSet):
        raise StakeholderCalculationError(
            "A valid IndicatorSet is required.", stage="indicators"
        )


class StakeholderCalculator:
    """Stateless evaluator, independent of the simulation and legacy scoring."""

    def validate_role(self, role: StakeholderRole) -> tuple[frozenset[str], ...]:
        """Validate all formulas before calculating, returning references in criterion order.

        StakeholderRole and CriterionFormula already enforce catalogue membership,
        unique criteria, valid weights, required text and schema versions.
        """
        if not isinstance(role, StakeholderRole):
            raise StakeholderCalculationError(
                "A valid StakeholderRole is required.", stage="definition"
            )
        references = []
        for criterion in role.criteria:
            try:
                references.append(validate_formula(criterion.formula))
            except FormulaError as error:
                raise StakeholderCalculationError(
                    str(error),
                    stage="formula",
                    stakeholder=role.name,
                    criterion=criterion.criterion,
                ) from error
        return tuple(references)

    def calculate(self, role: StakeholderRole, indicators: IndicatorSet) -> StakeholderScore:
        """Evaluate every selected criterion and return its score breakdown.

        No partial or replacement score is returned after any expected failure.
        """
        _validate_indicator_set(indicators)
        references = self.validate_role(role)
        if role.catalogue_version != indicators.catalogue_version:
            raise StakeholderCalculationError(
                "The role and indicator catalogue versions must match.",
                stage="definition",
                stakeholder=role.name,
            )

        # Every selected criterion is evaluated, even when its weight is zero.
        # A missing measurement must not be hidden by dropping a criterion.
        results = []
        for criterion, weight, required in zip(
            role.criteria, role.normalized_weights, references, strict=True
        ):
            try:
                score = evaluate_formula(criterion.formula, indicators)
            except FormulaError as error:
                raise StakeholderCalculationError(
                    str(error),
                    stage="evaluation",
                    stakeholder=role.name,
                    criterion=criterion.criterion,
                    indicator=error.indicator if isinstance(error, MissingIndicatorError) else None,
                ) from error

            used = {key: indicators.fleet[key] for key in sorted(required)}
            contribution = weight * score
            results.append(CriterionScore(
                definition=criterion,
                indicator_values=used,
                score=score,
                contribution=contribution,
                normalized_weight=weight,
            ))

        # A weighted mean is bounded by the criterion scores. Clamp only
        # floating-point drift at the boundaries; retain unrounded contributions.
        total = min(100.0, max(0.0, fsum(item.contribution for item in results)))
        return StakeholderScore(
            run_id=indicators.run_id,
            role=role,
            criteria=tuple(results),
            total=total,
        )


    def calculate_many(
        self, roles: Iterable[StakeholderRole], indicators: IndicatorSet
    ) -> tuple[StakeholderScore | StakeholderFailure, ...]:
        """Evaluate roles independently, preserving input order and duplicate names.

        Expected role-specific errors become failure objects; no fallback score,
        partial result, or aggregate city score is produced. An invalid shared
        IndicatorSet is a request-level error, not a role-specific failure.
        """
        _validate_indicator_set(indicators)
        outcomes = []
        for role in roles:
            try:
                outcomes.append(self.calculate(role, indicators))
            except StakeholderCalculationError as error:
                outcomes.append(StakeholderFailure(
                    run_id=indicators.run_id,
                    stakeholder=error.stakeholder,
                    stage=error.stage,
                    criterion=error.criterion,
                    indicator=error.indicator,
                    message=str(error),
                ))
        return tuple(outcomes)
