"""Exercise the SQLite baseline and explicit deployment workflow."""

import subprocess
import sys
from os import environ
from pathlib import Path

import pytest
from alembic import command
from fastapi.testclient import TestClient
from sqlalchemy import inspect
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError

from app import main
from app.database import build_engine
from app.database.base import Base
from app.database.migrations import (
    BASELINE_REVISION,
    current_revisions,
    migration_config,
)
from app.models import Experiment, Project, Task
from scripts.adopt_database import schema_objects

TABLES = [model.__table__ for model in (Project, Task, Experiment)]


def test_baseline_matches_legacy_schema(
    database_engine: Engine, migrated_database: None, tmp_path: Path
) -> None:
    legacy = build_engine(f"sqlite:///{tmp_path / 'legacy.db'}")
    try:
        Base.metadata.create_all(legacy, tables=TABLES)
        with legacy.connect() as old, database_engine.begin() as new:
            assert schema_objects(old) == schema_objects(new)
            for table in TABLES:
                name = table.name
                for pragma in ("table_xinfo", "foreign_key_list"):
                    query = f"PRAGMA {pragma}({name})"
                    assert (
                        old.exec_driver_sql(query).all()
                        == new.exec_driver_sql(query).all()
                    )
                assert inspect(old).get_indexes(name) == inspect(new).get_indexes(name)
                assert inspect(old).get_unique_constraints(name) == inspect(
                    new
                ).get_unique_constraints(name)
            assert new.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
            assert current_revisions(new) == (BASELINE_REVISION,)
            config = migration_config()
            config.attributes["connection"] = new
            command.upgrade(config, "head")
            command.check(config)
            config.attributes["connection"] = old
            command.stamp(config, BASELINE_REVISION)
            command.check(config)
    finally:
        legacy.dispose()


@pytest.mark.parametrize("migrated", [False, True])
def test_constraints_and_cascades(
    database_engine: Engine, migrated: bool, request: pytest.FixtureRequest
) -> None:
    if migrated:
        request.getfixturevalue("migrated_database")
    else:
        Base.metadata.create_all(database_engine, tables=TABLES)
    with database_engine.begin() as db:
        db.exec_driver_sql(
            "INSERT INTO projects (id, title, start_date, created_at, updated_at) "
            "VALUES (1, 'Study', '2026-01-01', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
        )
        db.exec_driver_sql(
            "INSERT INTO tasks (id, project_id, title, created_at, updated_at) "
            "VALUES (2, 1, 'Trial', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
        )
        db.exec_driver_sql(
            "INSERT INTO experiments (id, task_id, name, research_method, "
            "created_at, updated_at) "
            "VALUES (3, 2, 'Run', 'Observation', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
        )
        for query in (
            "UPDATE projects SET end_date = '2025-12-31'",
            "UPDATE projects SET status = 'invalid'",
            "UPDATE tasks SET status = 'invalid'",
            "UPDATE tasks SET priority = 'invalid'",
            "UPDATE experiments SET status = 'invalid'",
            "UPDATE experiments SET task_id = 99",
        ):
            with pytest.raises(IntegrityError):
                db.exec_driver_sql(query)
        assert db.exec_driver_sql(
            "SELECT parameters, metrics FROM experiments"
        ).one() == (
            "{}",
            "{}",
        )
        db.exec_driver_sql("DELETE FROM projects WHERE id = 1")
        assert db.exec_driver_sql("SELECT count(*) FROM tasks").scalar_one() == 0
        assert db.exec_driver_sql("SELECT count(*) FROM experiments").scalar_one() == 0


def test_destructive_downgrade_is_repeatable_on_disposable_database(
    database_engine: Engine, migrated_database: None
) -> None:
    with database_engine.begin() as connection:
        config = migration_config()
        config.attributes["connection"] = connection
        command.downgrade(config, "base")
        assert inspect(connection).get_table_names() == ["alembic_version"]
        assert current_revisions(connection) == ()
        command.upgrade(config, "head")
        assert current_revisions(connection) == (BASELINE_REVISION,)


def test_lifespan_does_not_open_or_initialize_database(
    database_engine: Engine, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    unreachable = build_engine(f"sqlite:///{tmp_path / 'missing' / 'database.db'}")
    for engine in (unreachable, database_engine):
        monkeypatch.setattr(main, "engine", engine)
        with TestClient(main.app) as client:
            assert client.get("/health").status_code == 200
            assert client.get("/docs").status_code == 200
            assert client.get("/openapi.json").status_code == 200
    assert not (tmp_path / "missing").exists()
    assert not (tmp_path / "researchflow-test.db").exists()


def test_migration_cli_uses_configured_file_without_partial_legacy_upgrade(
    tmp_path: Path,
) -> None:
    path = tmp_path / "explicit.db"
    url = f"sqlite:///{path.as_posix()}"
    engine = build_engine(url)

    def run(*args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-m", "alembic", *args],
            env={**environ, "RESEARCHFLOW_DATABASE_URL": url},
            capture_output=True,
            text=True,
            check=False,
        )

    try:
        with engine.begin() as connection:
            connection.exec_driver_sql("CREATE TABLE tasks (legacy_data TEXT)")
            connection.exec_driver_sql("INSERT INTO tasks VALUES ('preserve')")
        assert run("upgrade", "head").returncode != 0
        with engine.begin() as connection:
            assert inspect(connection).get_table_names() == ["tasks"]
            assert connection.exec_driver_sql(
                "SELECT legacy_data FROM tasks"
            ).one() == ("preserve",)
            connection.exec_driver_sql("DROP TABLE tasks")
        for args in (
            ("upgrade", "head"),
            ("current", "--check-heads"),
            ("heads",),
            ("check",),
        ):
            result = run(*args)
            assert result.returncode == 0, result.stdout + result.stderr
    finally:
        engine.dispose()
