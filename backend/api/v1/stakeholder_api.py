"""Stateless catalogue, definition validation and formula preview endpoints."""

from typing import Any

from fastapi import APIRouter, Body, HTTPException, Request

from backend.score.stakeholder.catalogue import CRITERION_CATALOGUE
from backend.score.stakeholder.definitions import StakeholderRole
from backend.score.stakeholder.exchange import MAX_DEFINITION_BYTES, read_definition_document
from backend.score.stakeholder.formula_engine import (
    FormulaError,
    MissingIndicatorError,
    evaluate_formula,
    validate_formula,
)
from backend.score.stakeholder.models import IndicatorSet
from backend.score.stakeholder.role_cards import get_role_configuration_catalogue
from backend.score.stakeholder.stakeholder_calculator import (
    StakeholderCalculationError,
    StakeholderCalculator,
)


router = APIRouter(prefix="/stakeholders", tags=["stakeholders"])


@router.get("/catalogue")
def read_stakeholder_catalogue() -> dict:
    return get_role_configuration_catalogue()


@router.post("/validate")
def validate_stakeholder_definition(payload: Any = Body(...)) -> dict:
    """Validate structure and formula syntax without starting or scoring a run."""
    try:
        # Reject oversized selections before constructing the domain objects.
        if isinstance(payload, dict) and isinstance(payload.get("criteria"), list):
            if len(payload["criteria"]) > len(CRITERION_CATALOGUE):
                raise ValueError("Too many criteria; select each catalogue criterion at most once.")
        role = StakeholderRole.from_dict(payload)
        StakeholderCalculator().validate_role(role)
    except StakeholderCalculationError as error:
        raise HTTPException(
            status_code=422,
            detail={"code": "invalid_formula", "criterion": error.criterion, "message": str(error)},
        ) from None
    except ValueError as error:
        raise HTTPException(
            status_code=422,
            detail={"code": "invalid_stakeholder_definition", "message": str(error)},
        ) from None

    # No server-side configuration is stored or linked to an active simulation.
    return {"valid": True, "definition": role.to_dict()}


@router.post("/imports/validate")
async def validate_imported_definition(request: Request) -> dict:
    """Validate a bounded raw JSON file without changing any saved state."""
    if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/json":
        raise HTTPException(status_code=415, detail={
            "code": "invalid_content_type", "message": "Use application/json.",
        })

    def too_large() -> HTTPException:
        return HTTPException(status_code=413, detail={
            "code": "file_too_large", "message": "Definition file exceeds 64 KiB.",
        })

    # Check the announced size and count actual streamed bytes independently.
    length = request.headers.get("content-length")
    if length is not None:
        try:
            if int(length) < 0:
                raise ValueError
            if int(length) > MAX_DEFINITION_BYTES:
                raise too_large()
        except ValueError:
            raise HTTPException(status_code=400, detail={
                "code": "invalid_content_length", "message": "Invalid content length.",
            }) from None
    content = bytearray()
    async for chunk in request.stream():
        if len(content) + len(chunk) > MAX_DEFINITION_BYTES:
            raise too_large()
        content.extend(chunk)
    try:
        definition = read_definition_document(bytes(content))
    except StakeholderCalculationError as error:
        raise HTTPException(status_code=422, detail={
            "code": "invalid_formula", "criterion": error.criterion, "message": str(error),
        }) from None
    except ValueError as error:
        raise HTTPException(status_code=422, detail={
            "code": "invalid_definition_file", "message": str(error),
        }) from None
    return {"valid": True, "definition": definition}


def _formula_payload(payload: Any, *, preview: bool = False) -> str:
    fields = {"formula", "indicatorValues"} if preview else {"formula"}
    if not isinstance(payload, dict) or set(payload) != fields:
        raise HTTPException(
            status_code=422,
            detail={"code": "invalid_payload", "message": f"Expected fields: {', '.join(sorted(fields))}."},
        )
    return payload["formula"]


def _formula_error(error: FormulaError, code: str) -> HTTPException:
    detail = {"code": code, "message": str(error)}
    if isinstance(error, MissingIndicatorError):
        detail["indicator"] = error.indicator
    return HTTPException(status_code=422, detail=detail)


@router.post("/formulas/validate")
def validate_criterion_formula(payload: Any = Body(...)) -> dict:
    """Return referenced fleet indicators without evaluating measurements."""
    formula = _formula_payload(payload)
    try:
        indicators = validate_formula(formula)
    except FormulaError as error:
        raise _formula_error(error, "invalid_formula") from None
    return {"valid": True, "indicators": sorted(indicators)}


@router.post("/formulas/preview")
def preview_criterion_formula(payload: Any = Body(...)) -> dict:
    """Evaluate only caller-supplied test values; never read or modify a run."""
    formula = _formula_payload(payload, preview=True)
    try:
        required = validate_formula(formula)
    except FormulaError as error:
        raise _formula_error(error, "invalid_formula") from None

    values = payload["indicatorValues"]
    try:
        if not isinstance(values, dict):
            raise ValueError("indicatorValues must be an object.")
        if set(values) - required:
            raise ValueError("Test values may only include indicators referenced by the formula.")
        for indicator in sorted(required):
            if values.get(indicator) is None:
                raise MissingIndicatorError(indicator)
        # Reuse the same input constraints as real measurements, but create an
        # isolated, temporary snapshot rather than accessing simulation state.
        snapshot = IndicatorSet(run_id="formula-preview", source="test", fleet=values)
        score = evaluate_formula(formula, snapshot)
    except MissingIndicatorError as error:
        raise _formula_error(error, "missing_indicator") from None
    except FormulaError as error:
        raise _formula_error(error, "evaluation_error") from None
    except ValueError as error:
        raise HTTPException(
            status_code=422,
            detail={"code": "invalid_test_values", "message": str(error)},
        ) from None

    return {
        "source": "test",
        "score": score,
        "indicatorValues": {indicator: snapshot.fleet[indicator] for indicator in sorted(required)},
    }
