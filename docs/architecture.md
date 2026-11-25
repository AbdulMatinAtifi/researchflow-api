# Initial Architecture

ResearchFlow API starts with a small, layered FastAPI structure. This document
records the boundaries established in Part 1; domain functionality is intentionally
not implemented yet.

## Application layers

- app/main.py: constructs the FastAPI application and owns its lifespan.
- app/core/: environment settings, logging, and shared exception handling.
- app/routers/: HTTP route definitions. Part 1 includes only GET /health.
- app/schemas/: Pydantic request and response models.
- app/models/: SQLAlchemy ORM models (none are defined in Part 1).
- app/database/: SQLAlchemy engine, session dependency, and declarative base.
- app/services/: future business logic, kept separate from HTTP handlers.
- tests/: automated API tests.

## Current scope

The health endpoint reports application liveness and version. It does not perform a
database readiness check. The database engine and session dependency are configured,
but no tables are created and no project, task, or experiment operations exist yet.
