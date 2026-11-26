"""API error contracts and transaction safety with isolated SQLite databases."""

from collections.abc import Iterator

import httpx2
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from app import main
from app.core.body_limit import MAX_BODY_BYTES
from app.database import session
from app.models import Project
from app.services import project_service

PROJECTS = "/api/v1/projects"
EXPERIMENTS = "/api/v1/experiments"
VALID_PROJECT = {"title": "Research project", "start_date": "2026-01-01"}
CORE_LOGGER = "app.core.exceptions"
OVERSIZED_INTEGER = 1 << 63


@pytest.fixture
def client(
    monkeypatch: pytest.MonkeyPatch,
    database_engine: Engine,
    database_session_factory: sessionmaker[Session],
    migrated_database: None,
) -> Iterator[TestClient]:
    monkeypatch.setattr(main, "engine", database_engine)
    monkeypatch.setattr(session, "SessionLocal", database_session_factory)
    with TestClient(main.app, raise_server_exceptions=False) as test_client:
        yield test_client


def create_project(client: TestClient, **fields: str) -> int:
    response = client.post(PROJECTS, json={**VALID_PROJECT, **fields})
    assert response.status_code == 201, response.text
    return response.json()["id"]


@pytest.mark.parametrize(
    ("path", "payload", "location"),
    [
        (PROJECTS, {}, ("body", "title")),
        (PROJECTS, {**VALID_PROJECT, "title": ""}, ("body", "title")),
        (PROJECTS, {**VALID_PROJECT, "title": " " * 10}, ("body", "title")),
        (PROJECTS, {**VALID_PROJECT, "title": "x" * 201}, ("body", "title")),
        (
            PROJECTS,
            {**VALID_PROJECT, "description": "x" * 5001},
            ("body", "description"),
        ),
        (PROJECTS, {**VALID_PROJECT, "end_date": "2025-01-01"}, ("body",)),
        (
            f"{PROJECTS}/1/tasks",
            {"title": "Task", "priority": "invalid"},
            ("body", "priority"),
        ),
        (f"{PROJECTS}/1/tasks", {"title": None}, ("body", "title")),
        (
            f"{PROJECTS}/1/experiments",
            {
                "task_id": 1,
                "name": "Experiment",
                "research_method": "Observation",
                "parameters": [],
            },
            ("body", "parameters"),
        ),
        (
            f"{PROJECTS}/1/experiments",
            {
                "task_id": 1,
                "name": "Experiment",
                "research_method": "Observation",
                "status": "unknown",
            },
            ("body", "status"),
        ),
        (
            f"{PROJECTS}/1/experiments",
            {
                "task_id": OVERSIZED_INTEGER,
                "name": "Experiment",
                "research_method": "Observation",
            },
            ("body", "task_id"),
        ),
    ],
)
def test_validation_keeps_field_errors_without_input(
    client: TestClient, path: str, payload: dict[str, object], location: tuple[str, ...]
) -> None:
    response = client.post(path, json=payload)
    assert response.status_code == 422
    errors = response.json()["detail"]
    assert any(error["loc"] == list(location) for error in errors)
    assert all(set(error) == {"type", "loc", "msg"} for error in errors)


@pytest.mark.parametrize("number", ["NaN", "Infinity", "-Infinity", "1e999"])
def test_nonfinite_values_never_break_error_serialization(
    client: TestClient, number: str
) -> None:
    for path, raw, loc in [
        (
            PROJECTS,
            '{"title":' + number + ',"start_date":"2026-01-01"}',
            ["body", "title"],
        ),
        (
            f"{PROJECTS}/1/experiments",
            '{"task_id":1,"name":"Trial","research_method":"Observation","metrics":{"score":'
            + number
            + "}}",
            ["body", "metrics"],
        ),
    ]:
        response = client.post(
            path, content=raw, headers={"Content-Type": "application/json"}
        )
        assert response.status_code == 422
        assert response.json()["detail"][0]["loc"] == loc


def test_validation_does_not_echo_sensitive_values(client: TestClient) -> None:
    response = client.post(
        PROJECTS,
        json={
            **VALID_PROJECT,
            "end_date": "2025-01-01",
            "description": "private-request-value",
        },
    )
    assert response.status_code == 422
    assert "private-request-value" not in response.text
    response = client.get(f"{PROJECTS}?status=private-query-value")
    assert response.status_code == 422
    assert "private-query-value" not in response.text


@pytest.mark.parametrize(
    "url",
    [
        f"{PROJECTS}/0",
        f"{PROJECTS}/-1/summary",
        f"{PROJECTS}/{OVERSIZED_INTEGER}/tasks",
        f"{PROJECTS}/1/tasks/{OVERSIZED_INTEGER}",
        f"{EXPERIMENTS}/{OVERSIZED_INTEGER}",
        f"{PROJECTS}?offset={OVERSIZED_INTEGER}",
        f"{PROJECTS}/1/tasks?limit=0",
        f"{PROJECTS}/1/experiments?task_id={OVERSIZED_INTEGER}",
    ],
)
def test_invalid_identifiers_and_pagination(client: TestClient, url: str) -> None:
    assert client.get(url).status_code == 422


def test_effective_patch_dates_keep_existing_error_contract(client: TestClient) -> None:
    project = create_project(client, end_date="2026-02-01")
    url = f"{PROJECTS}/{project}"
    before = client.get(url).json()
    response = client.patch(url, json={"start_date": "2026-02-02"})
    assert response.status_code == 422
    assert response.json() == {"detail": "end_date cannot be earlier than start_date"}
    assert client.get(url).json() == before


def test_missing_and_wrong_parent_resources(client: TestClient) -> None:
    project = create_project(client)
    other = create_project(client)
    task = client.post(f"{PROJECTS}/{project}/tasks", json={"title": "Task"}).json()[
        "id"
    ]
    for url, detail in [
        (f"{PROJECTS}/999/summary", "Project not found"),
        (f"{PROJECTS}/{project}/tasks/999", "Task not found"),
        (f"{PROJECTS}/{other}/tasks/{task}", "Task not found"),
        (f"{EXPERIMENTS}/999", "Experiment not found"),
    ]:
        response = client.get(url)
        assert response.status_code == 404
        assert response.json() == {"detail": detail}
    response = client.post(
        f"{PROJECTS}/{other}/experiments",
        json={"name": "Trial", "research_method": "Observation", "task_id": task},
    )
    assert response.status_code == 404
    assert response.json() == {"detail": "Task not found"}


def test_http_exception_status_details_and_headers(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def unavailable() -> None:
        raise HTTPException(
            503, detail={"reason": "Unavailable"}, headers={"Retry-After": "30"}
        )

    monkeypatch.setitem(main.app.dependency_overrides, session.get_db, unavailable)
    response = client.get(PROJECTS)
    assert response.status_code == 503
    assert response.json() == {"detail": {"reason": "Unavailable"}}
    assert response.headers["Retry-After"] == "30"


def test_failed_write_rolls_back_and_closes_session(
    client: TestClient,
    database_engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    class TrackedSession(Session):
        def close(self) -> None:
            super().close()
            closed.append(self)

    closed: list[Session] = []
    factory = session.build_session_factory(
        database_engine, session_class=TrackedSession
    )
    monkeypatch.setattr(session, "SessionLocal", factory)
    with database_engine.begin() as connection:
        # FAIL leaves the inserted row pending until rollback.
        connection.exec_driver_sql(
            "CREATE TRIGGER reject_project AFTER INSERT ON projects "
            "WHEN NEW.title = 'Rejected' BEGIN "
            "SELECT RAISE(FAIL, 'internal-trigger'); END"
        )
    response = client.post(
        PROJECTS,
        json={
            **VALID_PROJECT,
            "title": "Rejected",
            "description": "private-sql-parameter",
        },
    )
    assert response.status_code == 409
    assert response.json() == {
        "detail": "The operation conflicts with database constraints."
    }
    assert len(closed) == 1 and not closed[0].in_transaction()
    records = [record for record in caplog.records if record.name == CORE_LOGGER]
    assert len(records) == 1
    assert "SQLITE_CONSTRAINT_TRIGGER" in records[0].getMessage()
    for text in (response.text, caplog.text):
        assert "internal-trigger" not in text
        assert "private-sql-parameter" not in text
        assert "INSERT INTO" not in text
    with factory() as database:
        assert list(database.scalars(select(Project))) == []
    assert create_project(client) > 0


def test_unexpected_exception_is_logged_and_returns_generic_500(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    def fail() -> None:
        raise RuntimeError("controlled internal failure")

    monkeypatch.setitem(main.app.dependency_overrides, session.get_db, fail)
    response = client.get(f"{PROJECTS}?offset=0")
    assert response.status_code == 500
    assert response.json() == {"detail": "An unexpected error occurred."}
    records = [record for record in caplog.records if record.name == CORE_LOGGER]
    assert len(records) == 1
    assert records[0].exc_info is not None
    assert records[0].exc_info[0] is RuntimeError
    assert "controlled internal failure" in caplog.text
    assert "Traceback" in caplog.text
    assert records[0].getMessage() == "Unexpected error on GET /projects"


def test_unexpected_database_failure_omits_sql_from_logs(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    def fail() -> None:
        raise OperationalError(
            "private-sql-statement",
            {"value": "private-sql-value"},
            RuntimeError("private-driver-message"),
        )

    monkeypatch.setitem(main.app.dependency_overrides, session.get_db, fail)
    response = client.get(PROJECTS)
    assert response.status_code == 500
    assert response.json() == {"detail": "An unexpected error occurred."}
    assert "OperationalError" in caplog.text
    assert "private-sql" not in caplog.text
    assert "private-driver-message" not in caplog.text


def test_response_validation_failure_does_not_log_payload(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setattr(
        project_service, "get_project_by_id", lambda *_: {"title": "private-response"}
    )
    response = client.get(f"{PROJECTS}/1")
    assert response.status_code == 500
    assert response.json() == {"detail": "An unexpected error occurred."}
    assert "Response validation failed" in caplog.text
    assert "private-response" not in caplog.text


def test_openapi_documents_errors_and_bodyless_delete(client: TestClient) -> None:
    paths = client.get("/openapi.json").json()["paths"]
    for path in (
        f"{PROJECTS}/{{project_id}}",
        f"{PROJECTS}/{{project_id}}/tasks/{{task_id}}",
        f"{EXPERIMENTS}/{{experiment_id}}",
    ):
        item = paths[path]
        assert {"200", "404", "422", "500"} <= item["get"]["responses"].keys()
        assert {"200", "404", "409", "422", "500"} <= item["patch"]["responses"].keys()
        assert {"204", "404", "409", "422", "500"} <= item["delete"]["responses"].keys()
        assert "content" not in item["delete"]["responses"]["204"]
    assert client.get("/docs").status_code == 200


@pytest.mark.anyio
@pytest.mark.parametrize("method", ["POST", "PATCH"])
async def test_body_limit_counts_streamed_bytes_without_content_length(
    method: str,
) -> None:
    async def body():
        yield b"x" * MAX_BODY_BYTES
        yield b"x"

    async with httpx2.AsyncClient(
        transport=httpx2.ASGITransport(app=main.app), base_url="http://test"
    ) as client:
        path = PROJECTS if method == "POST" else f"{PROJECTS}/1"
        response = await client.request(method, path, content=body())
    assert "content-length" not in response.request.headers
    assert response.status_code == 413
