"""Stateless catalogue and validation endpoints for learner stakeholder definitions."""

from typing import Any

from fastapi import APIRouter, Body, HTTPException

from backend.score.stakeholder.catalogue import CRITERION_CATALOGUE
from backend.score.stakeholder.definitions import StakeholderRole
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
