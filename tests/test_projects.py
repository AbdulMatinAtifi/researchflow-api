"""Project API and persistence tests using temporary SQLite databases."""

from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app import main
from app.database import session
from app.schemas.project import ProjectCreate
from app.services import project_service

PROJECTS = "/api/v1/projects"
VALID_PROJECT = {"title": "Field research", "start_date": "2026-01-10"}


@pytest.fixture
def client(
    monkeypatch: pytest.MonkeyPatch,
    database_engine: Engine,
    database_session_factory: sessionmaker[Session],
    migrated_database: None,
) -> Iterator[TestClient]:
    monkeypatch.setattr(main, "engine", database_engine)
    monkeypatch.setattr(session, "SessionLocal", database_session_factory)
    with TestClient(main.app) as test_client:
        assert inspect(database_engine).has_table("projects")
        yield test_client


def create_project(client: TestClient, **fields: Any) -> dict[str, Any]:
    response = client.post(PROJECTS, json={**VALID_PROJECT, **fields})
    assert response.status_code == 201, response.text
    return response.json()


def test_create_and_retrieve_project(client: TestClient) -> None:
    project = create_project(client, title="  Field research  ")
    assert project["title"] == VALID_PROJECT["title"]
    assert project["start_date"] == VALID_PROJECT["start_date"]
    assert project["status"] == "planned"
    assert project["description"] is None
    assert project["end_date"] is None
    created_at = datetime.fromisoformat(project["created_at"])
    updated_at = datetime.fromisoformat(project["updated_at"])
    assert created_at.tzinfo is updated_at.tzinfo is UTC
    assert created_at <= updated_at

    response = client.get(f"{PROJECTS}/{project['id']}")
    assert response.status_code == 200
    assert response.json() == project


@pytest.mark.parametrize(
    "payload",
    [
        {"start_date": "2026-01-10"},
        {"title": "Missing start"},
        {**VALID_PROJECT, "title": ""},
        {**VALID_PROJECT, "title": " \t\n "},
        {**VALID_PROJECT, "title": "a" * 201},
        {**VALID_PROJECT, "description": "a" * 5001},
        {**VALID_PROJECT, "status": "invalid"},
        {**VALID_PROJECT, "start_date": "invalid"},
        {**VALID_PROJECT, "end_date": "2026-01-09"},
    ],
)
def test_create_rejects_invalid_payload(
    client: TestClient, payload: dict[str, str]
) -> None:
    assert client.post(PROJECTS, json=payload).status_code == 422
    assert client.get(PROJECTS).json()["total"] == 0


@pytest.mark.parametrize("method", ["GET", "PATCH", "DELETE"])
def test_missing_project_returns_404(client: TestClient, method: str) -> None:
    request = {"json": {"title": "Updated"}} if method == "PATCH" else {}
    response = client.request(method, f"{PROJECTS}/1", **request)
    assert response.status_code == 404
    assert response.json() == {"detail": "Project not found"}


def test_partial_update_preserves_fields_and_updates_timestamp(
    client: TestClient,
) -> None:
    project = create_project(client, end_date="2026-02-15")
    url = f"{PROJECTS}/{project['id']}"
    changes = {"title": "Updated", "description": "Notes", "status": "in_progress"}
    response = client.patch(url, json=changes)
    assert response.status_code == 200
    updated = response.json()
    assert updated == {**project, **changes, "updated_at": updated["updated_at"]}
    assert datetime.fromisoformat(updated["updated_at"]) > datetime.fromisoformat(
        project["updated_at"]
    )
    assert client.get(url).json() == updated
    assert client.patch(url, json={}).json() == updated

    response = client.patch(
        url, json={"description": None, "end_date": None, "start_date": "2026-03-01"}
    )
    assert response.status_code == 200
    assert response.json()["description"] is None
    assert response.json()["end_date"] is None
    assert response.json()["start_date"] == "2026-03-01"


@pytest.mark.parametrize(
    "changes",
    [
        {"title": None},
        {"start_date": None},
        {"status": None},
        {"title": "\t "},
        {"title": "a" * 201},
        {"description": "a" * 5001},
        {"status": "invalid"},
        {"start_date": "2026-02-16"},
        {"end_date": "2026-01-09"},
        {"start_date": "2026-02-10", "end_date": "2026-02-09"},
        {"id": 42},
    ],
)
def test_invalid_patch_leaves_project_unchanged(
    client: TestClient, changes: dict[str, str | int | None]
) -> None:
    project = create_project(client, end_date="2026-02-15")
    url = f"{PROJECTS}/{project['id']}"
    assert client.patch(url, json=changes).status_code == 422
    assert client.get(url).json() == project


def test_empty_listing(client: TestClient) -> None:
    response = client.get(PROJECTS)
    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 0, "offset": 0, "limit": 20}


def test_pagination_and_filtering(client: TestClient) -> None:
    first = create_project(client, status="in_progress")
    second = create_project(client)
    third = create_project(client, status="in_progress")
    default_page = client.get(PROJECTS).json()
    assert default_page == {
        "items": [first, second, third],
        "total": 3,
        "offset": 0,
        "limit": 20,
    }
    assert client.get(PROJECTS, params={"offset": 1, "limit": 1}).json() == {
        "items": [second],
        "total": 3,
        "offset": 1,
        "limit": 1,
    }
    assert client.get(PROJECTS, params={"status": "in_progress"}).json() == {
        "items": [first, third],
        "total": 2,
        "offset": 0,
        "limit": 20,
    }
    params = {"status": "in_progress", "offset": 1, "limit": 1}
    assert client.get(PROJECTS, params=params).json() == {
        "items": [third],
        "total": 2,
        "offset": 1,
        "limit": 1,
    }
    assert client.get(PROJECTS, params={"offset": 10, "limit": 100}).json() == {
        "items": [],
        "total": 3,
        "offset": 10,
        "limit": 100,
    }


@pytest.mark.parametrize(
    "query", ["limit=101", "limit=0", "offset=-1", "status=invalid"]
)
def test_invalid_list_query(client: TestClient, query: str) -> None:
    assert client.get(f"{PROJECTS}?{query}").status_code == 422


def test_delete_project_returns_empty_response(client: TestClient) -> None:
    project = create_project(client)
    url = f"{PROJECTS}/{project['id']}"
    response = client.delete(url)
    assert response.status_code == 204
    assert response.content == b""
    assert client.get(url).status_code == 404
    assert client.get(PROJECTS).json()["total"] == 0


def test_project_database_constraints_and_commit_rollback(
    client: TestClient,
    database_engine: Engine,
    database_session_factory: sessionmaker[Session],
) -> None:
    project = create_project(client)
    for assignment in ("status = 'invalid'", "end_date = '2026-01-09'"):
        with pytest.raises(IntegrityError), database_engine.begin() as connection:
            connection.exec_driver_sql(
                f"UPDATE projects SET {assignment} WHERE id = ?", (project["id"],)
            )

    with database_engine.begin() as connection:
        connection.exec_driver_sql(
            "CREATE TRIGGER reject_project BEFORE INSERT ON projects "
            "WHEN NEW.title = 'Rejected' BEGIN SELECT RAISE(ABORT, 'Rejected'); END"
        )

    with database_session_factory() as database:
        rejected = ProjectCreate.model_validate({**VALID_PROJECT, "title": "Rejected"})
        with pytest.raises(IntegrityError):
            project_service.create_project(database, rejected)
        result = project_service.create_project(
            database, ProjectCreate.model_validate(VALID_PROJECT)
        )
        assert result.id != project["id"]


def test_openapi_documents_project_routes_and_empty_delete(client: TestClient) -> None:
    paths = client.get("/openapi.json").json()["paths"]
    assert set(paths[PROJECTS]) == {"get", "post"}
    item = paths[f"{PROJECTS}/{{project_id}}"]
    assert set(item) == {"get", "patch", "delete"}
    assert "content" not in item["delete"]["responses"]["204"]


def test_project_create_rejects_unknown_fields(client: TestClient) -> None:
    payload = {"title": "Research", "start_date": "2026-01-01", "desciption": "Typo"}
    assert client.post("/api/v1/projects", json=payload).status_code == 422
