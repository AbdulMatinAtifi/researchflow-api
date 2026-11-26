"""Shared pytest fixtures."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.database.migrations import migration_config
from app.database.session import build_engine, build_session_factory


@pytest.fixture
def anyio_backend() -> str:
    """Use asyncio for async HTTPX2 tests."""
    return "asyncio"


@pytest.fixture
def database_engine(tmp_path: Path) -> Iterator[Engine]:
    """Provide an isolated SQLite engine backed by a temporary database file."""
    database_path = tmp_path / "researchflow-test.db"
    test_engine = build_engine(f"sqlite:///{database_path}")
    try:
        yield test_engine
    finally:
        test_engine.dispose()


@pytest.fixture
def database_session_factory(
    database_engine: Engine,
) -> sessionmaker[Session]:
    """Provide a session factory bound to the isolated test database."""
    return build_session_factory(database_engine)


@pytest.fixture
def migrated_database(database_engine: Engine) -> None:
    """Apply the real revisions to the isolated database."""
    with database_engine.begin() as connection:
        config = migration_config()
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
