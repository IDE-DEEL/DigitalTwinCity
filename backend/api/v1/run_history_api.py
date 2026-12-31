"""Authenticated endpoints for saved simulation runs and new assessments."""

import logging
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Body, Depends, HTTPException, Request, Response
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backend.api.v1.auth_dependencies import verify_access_token
from backend.core.error_logging import log_unexpected_error
from backend.core.config import settings
from backend.data.db.database import get_db
from backend.data.repositories.run_history_repo import RunHistoryRepository
from backend.score.stakeholder.stakeholder_calculator import StakeholderCalculationError
from backend.services.run_history_access import authorized_owner, trusted_origin
from backend.services.run_history_service import RunHistoryService


router = APIRouter(prefix="/simulation-runs", tags=["simulation-runs"])
logger = logging.getLogger(__name__)


def _storage_error(error):
    log_unexpected_error(logger, "Simulation history database request failed", error)
    return HTTPException(status_code=503, detail="De opslag van simulatieruns is tijdelijk niet beschikbaar.")


def _owner(payload: dict = Depends(verify_access_token), db: Session = Depends(get_db)):
    try:
        return authorized_owner(payload, db)
    except SQLAlchemyError as error:
        raise _storage_error(error) from None


def _service(db: Session = Depends(get_db)):
    return RunHistoryService(RunHistoryRepository(db))


def _not_found():
    # A foreign run is indistinguishable from a non-existent run.
    return HTTPException(status_code=404, detail="Simulatierun niet gevonden.")


@router.get("")
def list_runs(response: Response, owner: str = Depends(_owner), service: RunHistoryService = Depends(_service)):
    response.headers["Cache-Control"] = "no-store"
    try:
        return {"schemaVersion": 1, "runs": service.list_runs(owner)}
    except SQLAlchemyError as error:
        raise _storage_error(error) from None


@router.get("/{run_id}")
def get_run(run_id: UUID, response: Response, owner: str = Depends(_owner),
            service: RunHistoryService = Depends(_service)):
    response.headers["Cache-Control"] = "no-store"
    try:
        return service.get_run(owner, run_id.hex)
    except LookupError:
        raise _not_found() from None
    except SQLAlchemyError as error:
        raise _storage_error(error) from None


@router.post("/{run_id}/assessments", status_code=201)
def reassess_run(run_id: UUID, request: Request, response: Response, definition: Any = Body(...),
                 owner: str = Depends(_owner), service: RunHistoryService = Depends(_service)):
    response.headers["Cache-Control"] = "no-store"
    if not trusted_origin(request, settings.cors_allow_origins):
        raise HTTPException(status_code=403, detail="Ongeldige herkomst van het verzoek.")
    if request.headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
        raise HTTPException(status_code=415, detail="Gebruik application/json.")
    try:
        return service.reassess(owner, run_id.hex, definition)
    except LookupError:
        raise _not_found() from None
    except StakeholderCalculationError as error:
        raise HTTPException(status_code=422, detail={
            "code": "assessment_failed",
            "message": str(error),
            "criterion": error.criterion,
            "indicator": error.indicator,
        }) from None
    except ValueError as error:
        raise HTTPException(status_code=422, detail={
            "code": "invalid_stakeholder_definition", "message": str(error),
        }) from None
    except SQLAlchemyError as error:
        raise _storage_error(error) from None
