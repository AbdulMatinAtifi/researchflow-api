"""Exercise the demo boundary against a migrated, seeded read-only database."""

import sqlite3
from contextlib import closing
from importlib import import_module
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app import main
from app.core import config
from app.database import session
from scripts.run_demo import prepare_database


def test_read_only_demo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "portfolio demo.sqlite3"
    url = prepare_database(path)
    before = path.read_bytes()
    engine = session.build_engine(url)
    monkeypatch.setattr(main, "engine", engine)
    monkeypatch.setattr(session, "SessionLocal", session.build_session_factory(engine))
    settings = config.get_settings()
    monkeypatch.setattr(
        config,
        "get_settings",
        lambda: settings.model_copy(update={"database_url": url}),
    )
    demo = import_module("app.demo")
    with TestClient(demo.app) as client:
        projects = "/api/v1/projects"
        project = f"{projects}/1"
        tasks = f"{project}/tasks"
        experiments = f"{project}/experiments"
        alias = "/api/v1/experiments/1"
        for url in (
            "/health",
            "/ready",
            "/docs",
            projects,
            project,
            f"{project}/summary",
            tasks,
            f"{tasks}/1",
            experiments,
            f"{experiments}/1",
            alias,
        ):
            assert client.get(url).status_code == 200
        paths = client.get("/openapi.json").json()["paths"]
        assert all(set(operations) == {"get"} for operations in paths.values())
        assert len(paths) == 10
        for url in (
            projects,
            project,
            tasks,
            f"{tasks}/1",
            experiments,
            f"{experiments}/1",
            alias,
        ):
            for method in ("POST", "PATCH", "PUT", "DELETE"):
                assert (
                    client.request(method, url, json={"title": "changed"}).status_code
                    == 405
                )

        with (
            engine.begin() as connection,
            pytest.raises(OperationalError, match="readonly"),
        ):
            connection.exec_driver_sql("DELETE FROM projects")
    monkeypatch.setattr(demo, "get_settings", lambda: settings)
    with pytest.raises(RuntimeError, match="python -m scripts.run_demo"):
        demo.create_demo_app()
    assert path.read_bytes() == before
    with closing(sqlite3.connect(path)) as database:
        assert database.execute("SELECT count(*) FROM projects").fetchone() == (3,)
        assert database.execute("SELECT count(*) FROM tasks").fetchone() == (9,)
        assert database.execute("SELECT count(*) FROM experiments").fetchone() == (6,)


def test_demo_initializer_refuses_existing_file(tmp_path: Path) -> None:
    path = tmp_path / "existing.db"
    path.write_bytes(b"existing content")
    with pytest.raises(FileExistsError):
        prepare_database(path)
    assert path.read_bytes() == b"existing content"
