"""Readiness endpoint tests with isolated SQLite databases."""

import logging
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.engine import Engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from app import main
from app.core.config import get_settings
from app.database import session

READINESS_LOGGER = "app.routers.health"
NOT_READY = {"detail": "Service is not ready."}


@pytest.fixture
def client(
    monkeypatch: pytest.MonkeyPatch,
    database_engine: Engine,
    database_session_factory: sessionmaker[Session],
) -> Iterator[TestClient]:
    monkeypatch.setattr(main, "engine", database_engine)
    monkeypatch.setattr(session, "SessionLocal", database_session_factory)
    with TestClient(main.app, raise_server_exceptions=False) as test_client:
        yield test_client


@pytest.fixture
def database_down(monkeypatch: pytest.MonkeyPatch) -> None:
    class FailingSession:
        def execute(self, *args: object, **kwargs: object) -> None:
            raise OperationalError(
                "private-sql-statement",
                {"value": "private-sql-value"},
                RuntimeError("private-driver-message"),
            )

    def failing_database() -> Iterator[FailingSession]:
        yield FailingSession()

    monkeypatch.setitem(main.app.dependency_overrides, session.get_db, failing_database)


def test_ready_reports_ready_when_database_answers(client: TestClient) -> None:
    response = client.get("/ready")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "version": get_settings().app_version,
    }


def test_ready_runs_a_database_query(
    client: TestClient, database_engine: Engine
) -> None:
    statements: list[str] = []

    def record(connection, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    event.listen(database_engine, "before_cursor_execute", record)
    try:
        assert client.get("/ready").status_code == 200
    finally:
        event.remove(database_engine, "before_cursor_execute", record)
    assert "SELECT 1" in statements


def test_ready_returns_503_without_leaking_database_details(
    client: TestClient,
    database_down: None,
    caplog: pytest.LogCaptureFixture,
) -> None:
    response = client.get("/ready")
    assert response.status_code == 503
    assert response.json() == NOT_READY
    records = [r for r in caplog.records if r.name == READINESS_LOGGER]
    assert len(records) == 1 and records[0].levelno == logging.WARNING
    assert "OperationalError" in records[0].getMessage()
    for text in (response.text, caplog.text):
        assert "private-sql" not in text
        assert "private-driver-message" not in text
    assert "Traceback" not in caplog.text


def test_ready_returns_503_when_the_database_file_is_unreachable(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    unreachable = session.build_engine(f"sqlite:///{tmp_path / 'missing' / 'ready.db'}")
    monkeypatch.setattr(
        session, "SessionLocal", session.build_session_factory(unreachable)
    )
    try:
        response = client.get("/ready")
    finally:
        unreachable.dispose()
    assert response.status_code == 503
    assert response.json() == NOT_READY


def test_health_stays_ok_when_the_database_is_down(
    client: TestClient, database_down: None
) -> None:
    assert client.get("/ready").status_code == 503
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json() == {"status": "ok", "version": get_settings().app_version}


def test_openapi_documents_the_ready_route(client: TestClient) -> None:
    operation = client.get("/openapi.json").json()["paths"]["/ready"]["get"]
    assert {"200", "503"} <= operation["responses"].keys()
    assert not operation.get("deprecated")
