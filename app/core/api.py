"""Shared API parameter bounds and error response documentation."""

from typing import Annotated

from fastapi import Path, Query
from pydantic import BaseModel

# SQLite binds integer values as signed 64-bit integers.
MAX_DATABASE_INTEGER = (1 << 63) - 1
ResourceID = Annotated[int, Path(gt=0, le=MAX_DATABASE_INTEGER)]
PageOffset = Annotated[int, Query(ge=0, le=MAX_DATABASE_INTEGER)]


class ErrorResponse(BaseModel):
    detail: str


NOT_FOUND = {404: {"model": ErrorResponse, "description": "Resource not found"}}
CONFLICT = {409: {"model": ErrorResponse, "description": "Database integrity conflict"}}
SERVER_ERROR = {500: {"model": ErrorResponse, "description": "Unexpected server error"}}
NOT_READY = {503: {"model": ErrorResponse, "description": "Service not ready"}}
