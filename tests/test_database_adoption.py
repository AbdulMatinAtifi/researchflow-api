"""Verify legacy adoption, backups, and preservation on disposable databases."""

import sqlite3
import subprocess
import sys
from contextlib import closing
from datetime import UTC, date
from os import environ
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app import main
from app.core.config import Settings
from app.database import session
from app.database.base import Base
from app.database.migrations import BASELINE_REVISION, current_revisions
from app.models import Experiment, ExperimentStatus, Project, ProjectStatus, Task
from app.models.task import TaskPriority, TaskStatus
from scripts import adopt_database


@pytest.fixture
def target(database_engine: Engine, monkeypatch: pytest.MonkeyPatch) -> Path:
    models = (Project, Task, Experiment)
    Base.metadata.create_all(
        database_engine, tables=[model.__table__ for model in models]
    )
    settings = Settings(database_url=str(database_engine.url), _env_file=None)
    monkeypatch.setattr(adopt_database, "get_settings", lambda: settings)
    path = Path(database_engine.url.database).resolve()
    return path


def snapshot(path: Path) -> list[list[tuple]]:
    with closing(sqlite3.connect(path)) as connection:
        return [
            connection.execute(f"SELECT * FROM {table} ORDER BY id").fetchall()
            for table in ("projects", "tasks", "experiments")
        ]


def test_adoption_preserves_legacy_data_and_restorable_backup(
    target: Path,
    database_engine: Engine,
    database_session_factory: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    with database_engine.connect() as db:
        assert db.exec_driver_sql("PRAGMA journal_mode=WAL").scalar_one() == "wal"
    with database_session_factory.begin() as db:
        project = Project(
            id=12,
            title="Legacy project",
            description="Project description",
            start_date=date(2026, 1, 1),
            status=ProjectStatus.IN_PROGRESS,
        )
        task = Task(
            id=26,
            title="Legacy task",
            description="Task description",
            status=TaskStatus.BLOCKED,
            priority=TaskPriority.HIGH,
            project=project,
        )
        experiment = Experiment(
            id=41,
            name="Legacy experiment",
            research_method="Observation",
            status=ExperimentStatus.COMPLETED,
            notes="Experiment notes",
            parameters={"nested": ["legacy", {"weight": 0.5}]},
            metrics={"score": 0.8},
            task=task,
        )
        db.add(experiment)
    assert target.with_name(target.name + "-wal").exists()
    before = snapshot(target)
    monkeypatch.setattr("builtins.input", lambda _: adopt_database.CONFIRMATION)
    assert adopt_database.main([]) == 0
    assert adopt_database.main(["--adopt"]) == 0
    [backup] = list(tmp_path.glob("*.backup-*.sqlite3"))
    assert snapshot(target) == snapshot(backup) == before
    with (
        closing(sqlite3.connect(backup)) as source,
        closing(sqlite3.connect(tmp_path / "restore.db")) as restored,
    ):
        source.backup(restored)
        assert restored.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert (
            restored.execute(
                "SELECT name FROM sqlite_schema WHERE name = 'alembic_version'"
            ).fetchone()
            is None
        )
    assert snapshot(tmp_path / "restore.db") == before
    with database_engine.connect() as connection:
        assert current_revisions(connection) == (BASELINE_REVISION,)
    assert adopt_database.main(["--adopt"]) == 0
    assert list(tmp_path.glob("*.backup-*.sqlite3")) == [backup]
    monkeypatch.setattr(session, "SessionLocal", database_session_factory)
    monkeypatch.setattr(main, "engine", database_engine)
    with TestClient(main.app) as client:
        assert client.get("/ready").status_code == 200
        response = client.get("/api/v1/projects/12/experiments/41")
        assert response.status_code == 200
        assert response.json()["parameters"] == experiment.parameters
        assert response.json()["metrics"] == experiment.metrics
        assert response.json()["notes"] == experiment.notes
    with database_session_factory() as db:
        assert db.get(Experiment, 41).created_at.tzinfo is UTC
        assert db.get(Experiment, 41).task.project.id == 12


@pytest.mark.parametrize(
    ("statement", "diagnostic"),
    [
        ("DROP TABLE experiments", "missing table 'experiments'"),
        ("DROP INDEX ix_projects_status_id", "missing index 'ix_projects_status_id'"),
        ("CREATE TABLE extra (id INTEGER)", "unexpected table 'extra'"),
        ("ALTER TABLE projects ADD COLUMN extra TEXT", "changed definition"),
        (
            "CREATE TABLE rebuilt AS SELECT * FROM experiments",
            "unexpected table 'rebuilt'",
        ),
        (
            "CREATE INDEX wrong_index ON tasks (priority DESC)",
            "unexpected index 'wrong_index'",
        ),
    ],
)
def test_schema_drift_is_refused_without_writes(
    target: Path,
    database_engine: Engine,
    statement: str,
    diagnostic: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    with database_engine.begin() as db:
        db.exec_driver_sql(statement)
    before = target.read_bytes()
    assert adopt_database.main(["--adopt"]) == 1
    assert diagnostic in capsys.readouterr().out
    assert target.read_bytes() == before
    assert not list(target.parent.glob("*.backup-*.sqlite3"))


def test_missing_check_constraint_is_refused(
    target: Path, database_engine: Engine, capsys: pytest.CaptureFixture[str]
) -> None:
    with database_engine.begin() as db:
        ddl = db.exec_driver_sql(
            "SELECT sql FROM sqlite_schema WHERE name = 'experiments'"
        ).scalar_one()
        db.exec_driver_sql("DROP TABLE experiments")
        db.exec_driver_sql(
            ddl.replace(
                "CONSTRAINT ck_experiments_notes CHECK (length(notes) <= 5000),", ""
            )
        )
        for index in Experiment.__table__.indexes:
            index.create(db)
    assert adopt_database.main([]) == 1
    assert "changed definition for table 'experiments'" in capsys.readouterr().out


@pytest.mark.parametrize("failure", ["confirmation", "backup", "writer"])
def test_failed_adoption_leaves_legacy_database_unversioned(
    target: Path,
    database_engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
    failure: str,
) -> None:
    confirmation = (
        "incorrect" if failure == "confirmation" else adopt_database.CONFIRMATION
    )
    monkeypatch.setattr("builtins.input", lambda _: confirmation)

    def fail_backup(_: Path) -> Path:
        raise OSError("Backup is unavailable")

    if failure == "backup":
        monkeypatch.setattr(adopt_database, "create_verified_backup", fail_backup)
    with closing(sqlite3.connect(target)) as writer:
        if failure == "writer":
            writer.execute("BEGIN IMMEDIATE")
        before = target.read_bytes()
        assert adopt_database.main(["--adopt"]) == 1
        assert target.read_bytes() == before
        assert not inspect(database_engine).has_table("alembic_version")


@pytest.mark.parametrize("revision", [None, "unknown"])
def test_inconsistent_revision_is_refused(
    target: Path, database_engine: Engine, revision: str | None
) -> None:
    with database_engine.begin() as db:
        db.exec_driver_sql("CREATE TABLE alembic_version (version_num VARCHAR(32))")
        if revision:
            db.exec_driver_sql("INSERT INTO alembic_version VALUES (?)", (revision,))
    before = target.read_bytes()
    assert adopt_database.main(["--adopt"]) == 1
    assert target.read_bytes() == before


def test_orphaned_data_prevents_adoption(target: Path) -> None:
    with closing(sqlite3.connect(target)) as db, db:
        db.execute(
            "INSERT INTO tasks (project_id, title, created_at, updated_at) "
            "VALUES (91, 'Orphan', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
        )
    with pytest.raises(adopt_database.AdoptionError, match="Foreign-key violations"):
        adopt_database.inspect_target(target)


def test_unsupported_driver_is_refused_before_engine_construction() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "scripts.adopt_database", "--adopt"],
        env={
            **environ,
            "RESEARCHFLOW_DATABASE_URL": "postgresql://user:private-password@host/db",
        },
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 1
    assert "Use a local SQLite database." in result.stdout
    assert "private-password" not in result.stdout + result.stderr
    assert "Traceback" not in result.stderr


def test_stamp_failure_rolls_back_revision_and_keeps_verified_backup(
    target: Path,
    database_engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    real_stamp = adopt_database.command.stamp

    def fail_after_stamp(config, revision):
        real_stamp(config, revision)
        raise adopt_database.AdoptionError("Simulated failure after stamp.")

    monkeypatch.setattr(adopt_database.command, "stamp", fail_after_stamp)
    with pytest.raises(adopt_database.AdoptionError, match="Simulated failure"):
        adopt_database.adopt_target(target)
    assert not inspect(database_engine).has_table("alembic_version")
    [backup] = list(target.parent.glob("*.backup-*.sqlite3"))
    assert snapshot(backup) == snapshot(target)
