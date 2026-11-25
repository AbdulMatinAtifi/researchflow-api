"""Translate application, validation and server failures into HTTP responses."""

import logging
from traceback import format_tb

from fastapi import Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError, ResponseValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

logger = logging.getLogger(__name__)
UNEXPECTED_ERROR = "An unexpected error occurred."


class ApplicationError(Exception):
    """Exception for expected application errors."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        self.message = message
        self.status_code = status_code
        super().__init__(message)


async def application_error_handler(_: Request, exc: ApplicationError) -> JSONResponse:
    """Convert an application error into a consistent JSON response."""
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.message},
    )


async def validation_error_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    """Keep FastAPI's field errors without echoing submitted values or context."""
    errors = [
        {"type": error["type"], "loc": error["loc"], "msg": error["msg"]}
        for error in exc.errors()
    ]
    return await request_validation_exception_handler(
        request, RequestValidationError(errors)
    )


def _request_context(request: Request) -> str:
    route = request.scope.get("route")
    return f"{request.method} {getattr(route, 'path', '<unmatched>')}"


async def integrity_error_handler(
    request: Request, exc: IntegrityError
) -> JSONResponse:
    # The driver's message and SQL parameters can contain application data.
    logger.warning(
        "Database integrity conflict on %s (%s, driver=%s, code=%s)",
        _request_context(request),
        type(exc).__name__,
        type(exc.orig).__name__,
        getattr(exc.orig, "sqlite_errorname", None) or exc.code,
    )
    return JSONResponse(
        status_code=409,
        content={"detail": "The operation conflicts with database constraints."},
    )


async def database_error_handler(
    request: Request, exc: SQLAlchemyError
) -> JSONResponse:
    logger.error(
        "Database error on %s (%s, code=%s)\n%s",
        _request_context(request),
        type(exc).__name__,
        exc.code,
        "".join(format_tb(exc.__traceback__)),
    )
    return JSONResponse(status_code=500, content={"detail": UNEXPECTED_ERROR})


async def response_validation_error_handler(
    request: Request, exc: ResponseValidationError
) -> JSONResponse:
    logger.error(
        "Response validation failed on %s (%d errors)",
        _request_context(request),
        len(exc.errors()),
    )
    return JSONResponse(status_code=500, content={"detail": UNEXPECTED_ERROR})


async def unexpected_error_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unexpected error on %s", _request_context(request), exc_info=exc)
    return JSONResponse(status_code=500, content={"detail": UNEXPECTED_ERROR})
