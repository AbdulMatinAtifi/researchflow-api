"""FastAPI application entry point."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError, ResponseValidationError
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.core.api import SERVER_ERROR
from app.core.body_limit import BodyLimitMiddleware
from app.core.config import get_settings
from app.core.exceptions import (
    ApplicationError,
    application_error_handler,
    database_error_handler,
    integrity_error_handler,
    response_validation_error_handler,
    unexpected_error_handler,
    validation_error_handler,
)
from app.core.logging import configure_logging
from app.database.base import Base
from app.database.session import engine
from app.routers import experiments_router, health_router, projects_router, tasks_router

settings = get_settings()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Configure process-level services and release them during shutdown."""
    configure_logging(settings.log_level)
    logger.info("Starting %s (%s)", settings.app_name, settings.app_version)
    try:
        Base.metadata.create_all(engine)
        yield
    finally:
        engine.dispose()
        logger.info("Shutting down %s", settings.app_name)


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    # Debug responses bypass the generic 500 handler in Starlette.
    debug=False,
    responses=SERVER_ERROR,
    lifespan=lifespan,
)
app.add_middleware(BodyLimitMiddleware)
app.add_exception_handler(ApplicationError, application_error_handler)
app.add_exception_handler(RequestValidationError, validation_error_handler)
app.add_exception_handler(ResponseValidationError, response_validation_error_handler)
app.add_exception_handler(IntegrityError, integrity_error_handler)
app.add_exception_handler(SQLAlchemyError, database_error_handler)
app.add_exception_handler(Exception, unexpected_error_handler)
app.include_router(health_router)
app.include_router(projects_router, prefix="/api/v1")
app.include_router(tasks_router, prefix="/api/v1")
app.include_router(experiments_router, prefix="/api/v1")
