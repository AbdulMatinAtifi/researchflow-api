"""Application-level exception types and HTTP handling."""

from fastapi import Request
from fastapi.responses import JSONResponse


class ApplicationError(Exception):
    """Exception for expected application errors."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        self.message = message
        self.status_code = status_code
        super().__init__(message)


async def application_error_handler(
    _: Request, exc: ApplicationError
) -> JSONResponse:
    """Convert an application error into a consistent JSON response."""
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.message},
    )
