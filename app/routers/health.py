"""Health (liveness) and readiness endpoints."""

import logging
from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.api import NOT_READY
from app.core.config import get_settings
from app.core.exceptions import ApplicationError
from app.database.migrations import MigrationStateError, require_current_schema
from app.database.session import get_db

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Health"])
Database = Annotated[Session, Depends(get_db)]
NOT_READY_MESSAGE = "Service is not ready."


class HealthResponse(BaseModel):
    """Public response returned by the health endpoint."""

    status: Literal["ok"]
    version: str


class ReadinessResponse(BaseModel):
    """Public response returned by the readiness endpoint."""

    status: Literal["ready"]
    version: str


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Check application health",
)
async def health_check() -> HealthResponse:
    """Return basic application liveness information (not database readiness)."""
    settings = get_settings()
    return HealthResponse(status="ok", version=settings.app_version)


@router.get(
    "/ready",
    response_model=ReadinessResponse,
    responses=NOT_READY,
    summary="Check application readiness",
)
def readiness_check(database: Database) -> ReadinessResponse:
    """Return readiness when the database answers and is at migration head."""
    try:
        database.execute(text("SELECT 1"))
        require_current_schema(database.connection())
    except (SQLAlchemyError, MigrationStateError) as exc:
        # Log only the exception type: driver messages can contain paths or SQL.
        logger.warning("Readiness check failed (%s)", type(exc).__name__)
        raise ApplicationError(NOT_READY_MESSAGE, status_code=503) from None
    return ReadinessResponse(status="ready", version=get_settings().app_version)
