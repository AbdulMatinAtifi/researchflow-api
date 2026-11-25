"""Health and liveness endpoint."""

from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from app.core.config import get_settings

router = APIRouter(tags=["Health"])


class HealthResponse(BaseModel):
    """Public response returned by the health endpoint."""

    status: Literal["ok"]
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
