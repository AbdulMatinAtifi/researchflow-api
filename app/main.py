"""FastAPI application entry point."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.core.config import get_settings
from app.core.exceptions import ApplicationError, application_error_handler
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
    debug=settings.debug,
    lifespan=lifespan,
)
app.add_exception_handler(ApplicationError, application_error_handler)
app.include_router(health_router)
app.include_router(projects_router, prefix="/api/v1")
app.include_router(tasks_router, prefix="/api/v1")
app.include_router(experiments_router, prefix="/api/v1")
