"""Task API and persistence tests using isolated SQLite databases."""

from collections.abc import Iterator
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app import main
from app.database import session
from app.models import Project, Task
from app.schemas.task import TaskCreate, TaskResponse
from app.services import task_service

PROJECTS = "/api/v1/projects"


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
        assert inspect(database_engine).has_table("tasks")
        yield test_client


def create_project(client: TestClient) -> int:
    response = client.post(
        PROJECTS, json={"title": "Field research", "start_date": "2026-01-10"}
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


@pytest.fixture
def tasks_url(client: TestClient) -> str:
    return f"{PROJECTS}/{create_project(client)}/tasks"


def create_task(client: TestClient, url: str, **fields: str) -> TaskResponse:
    response = client.post(url, json={"title": "Review records", **fields})
    assert response.status_code == 201, response.text
    return TaskResponse.model_validate(response.json())


def test_task_crud(client: TestClient, tasks_url: str) -> None:
    assert client.get(tasks_url).json() == {
        "items": [],
        "total": 0,
        "offset": 0,
        "limit": 20,
    }
    task = create_task(client, tasks_url, title="  Review records  ")
    assert task.project_id == int(tasks_url.split("/")[-2])
    assert task.title == "Review records"
    assert (task.status, task.priority) == ("planned", "medium")
    assert task.description is None and task.due_date is None
    assert (
        task.created_at.utcoffset()
        == task.updated_at.utcoffset()
        == UTC.utcoffset(None)
    )
    assert task.created_at <= task.updated_at
    url = f"{tasks_url}/{task.id}"
    response = client.get(url)
    assert response.status_code == 200
    assert TaskResponse.model_validate(response.json()) == task

    response = client.patch(
        url,
        json={
            "title": "  Review samples  ",
            "description": "Notes",
            "due_date": "2026-03-01",
            "status": "completed",
            "priority": "urgent",
        },
    )
    assert response.status_code == 200
    updated = response.json()
    assert updated["title"] == "Review samples"
    assert updated["description"] == "Notes"
    assert updated["due_date"] == "2026-03-01"
    assert (updated["status"], updated["priority"]) == ("completed", "urgent")
    assert datetime.fromisoformat(updated["created_at"]) == task.created_at
    assert datetime.fromisoformat(updated["updated_at"]) > task.updated_at
    assert client.patch(url, json={}).json() == updated
    partial = client.patch(url, json={"priority": "low"})
    assert partial.status_code == 200
    assert partial.json() == {
        **updated,
        "priority": "low",
        "updated_at": partial.json()["updated_at"],
    }
    response = client.patch(url, json={"description": None, "due_date": None})
    assert response.status_code == 200
    assert response.json()["description"] is None
    assert response.json()["due_date"] is None
    assert client.get(url).json() == response.json()
    response = client.delete(url)
    assert response.status_code == 204 and response.content == b""
    assert client.get(url).status_code == 404
    assert client.get(tasks_url).json()["total"] == 0


@pytest.mark.parametrize(
    "changes",
    [
        {"title": None},
        {"title": " \t\n "},
        {"title": "a" * 201},
        {"description": "a" * 5001},
        {"status": None},
        {"status": "archived"},
        {"priority": None},
        {"priority": "invalid"},
        {"due_date": "invalid"},
        {"project_id": 2},
    ],
)
def test_invalid_payloads(
    client: TestClient, tasks_url: str, changes: dict[str, str | int | None]
) -> None:
    assert client.post(tasks_url, json={"title": "Task", **changes}).status_code == 422
    assert client.get(tasks_url).json()["total"] == 0
    task = create_task(client, tasks_url, title=" " + "a" * 200, description="a" * 5000)
    url = f"{tasks_url}/{task.id}"
    assert client.patch(url, json=changes).status_code == 422
    assert TaskResponse.model_validate(client.get(url).json()) == task


def test_required_title(client: TestClient, tasks_url: str) -> None:
    assert client.post(tasks_url, json={}).status_code == 422


@pytest.mark.parametrize("method", ["GET", "PATCH", "DELETE"])
def test_task_ownership_and_missing_ids(
    client: TestClient, tasks_url: str, method: str
) -> None:
    task = create_task(client, tasks_url)
    other = f"{PROJECTS}/{create_project(client)}/tasks"
    payload = {"json": {"title": "Updated"}} if method == "PATCH" else {}
    for base, task_id, detail in [
        (other, task.id, "Task not found"),
        (tasks_url, task.id + 1, "Task not found"),
        (f"{PROJECTS}/999/tasks", task.id, "Project not found"),
    ]:
        response = client.request(method, f"{base}/{task_id}", **payload)
        assert response.status_code == 404
        assert response.json() == {"detail": detail}
    assert (
        TaskResponse.model_validate(client.get(f"{tasks_url}/{task.id}").json()) == task
    )


def test_missing_parent(client: TestClient) -> None:
    url = f"{PROJECTS}/999/tasks"
    for response in (client.get(url), client.post(url, json={"title": "Task"})):
        assert response.status_code == 404
        assert response.json() == {"detail": "Project not found"}


def test_filter_and_paginate(client: TestClient, tasks_url: str) -> None:
    first = create_task(client, tasks_url, status="blocked", priority="high")
    second = create_task(client, tasks_url, status="in_progress", priority="low")
    third = create_task(client, tasks_url, status="blocked", priority="high")
    fourth = create_task(client, tasks_url, status="completed", priority="high")
    other = f"{PROJECTS}/{create_project(client)}/tasks"
    create_task(client, other, status="blocked", priority="high")

    for params, expected, total in [
        ({}, [first, second, third, fourth], 4),
        ({"status": "blocked"}, [first, third], 2),
        ({"priority": "high"}, [first, third, fourth], 3),
        (
            {"status": "blocked", "priority": "high", "offset": 1, "limit": 1},
            [third],
            2,
        ),
        ({"offset": 10, "limit": 100}, [], 4),
    ]:
        response = client.get(tasks_url, params=params)
        assert response.status_code == 200
        page = response.json()
        assert page["total"] == total
        assert page["offset"] == params.get("offset", 0)
        assert page["limit"] == params.get("limit", 20)
        assert [TaskResponse.model_validate(item) for item in page["items"]] == expected


@pytest.mark.parametrize(
    "query", ["offset=-1", "limit=0", "limit=101", "status=invalid", "priority=invalid"]
)
def test_invalid_list_queries(client: TestClient, tasks_url: str, query: str) -> None:
    assert client.get(f"{tasks_url}?{query}").status_code == 422
    assert client.get(f"{tasks_url}/invalid").status_code == 422


@pytest.mark.parametrize("load_tasks", [False, True])
def test_project_delete_cascades(
    client: TestClient,
    tasks_url: str,
    database_session_factory: sessionmaker[Session],
    load_tasks: bool,
) -> None:
    task = create_task(client, tasks_url)
    sibling = create_task(client, tasks_url, due_date="2000-01-01")
    assert sibling.due_date is not None and sibling.due_date.isoformat() == "2000-01-01"
    other = create_task(client, f"{PROJECTS}/{create_project(client)}/tasks")
    if load_tasks:
        with database_session_factory() as database:
            project = database.get(Project, task.project_id)
            assert project is not None
            assert [item.id for item in project.tasks] == [task.id, sibling.id]
            assert project.tasks[0].project is project
            database.delete(project)
            database.commit()
    else:
        assert client.delete(f"{PROJECTS}/{task.project_id}").status_code == 204
    with database_session_factory() as database:
        assert database.get(Task, task.id) is None
        assert database.get(Task, sibling.id) is None
        assert database.get(Task, other.id) is not None


def test_constraints_and_rollback(
    client: TestClient,
    tasks_url: str,
    database_engine: Engine,
    database_session_factory: sessionmaker[Session],
) -> None:
    task = create_task(client, tasks_url)
    for column, value in [
        ("status", "invalid"),
        ("priority", "invalid"),
        ("project_id", 999),
        ("title", " "),
        ("title", "a" * 201),
        ("description", "a" * 5001),
    ]:
        with pytest.raises(IntegrityError), database_engine.begin() as connection:
            connection.exec_driver_sql(
                f"UPDATE tasks SET {column} = ? WHERE id = ?", (value, task.id)
            )

    with database_engine.begin() as connection:
        connection.exec_driver_sql(
            "CREATE TRIGGER reject_task BEFORE INSERT ON tasks "
            "WHEN NEW.title = 'Rejected' BEGIN SELECT RAISE(ABORT, 'Rejected'); END"
        )
    with database_session_factory() as database:
        with pytest.raises(IntegrityError):
            task_service.create_task(
                database, task.project_id, TaskCreate(title="Rejected")
            )
        result = task_service.create_task(
            database, task.project_id, TaskCreate(title="OK")
        )
        assert result.id != task.id


def test_documented_routes(client: TestClient) -> None:
    assert client.get("/health").status_code == 200
    assert client.get("/docs").status_code == 200
    response = client.get("/openapi.json")
    assert response.status_code == 200
    paths = response.json()["paths"]
    collection = f"{PROJECTS}/{{project_id}}/tasks"
    assert set(paths[collection]) == {"get", "post"}
    item = paths[f"{collection}/{{task_id}}"]
    assert set(item) == {"get", "patch", "delete"}
    assert "content" not in item["delete"]["responses"]["204"]
    assert set(paths[PROJECTS]) == {"get", "post"}
    assert set(paths[f"{PROJECTS}/{{project_id}}"]) == {"get", "patch", "delete"}
