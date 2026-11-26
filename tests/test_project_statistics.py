"""Project summary tests using the shared isolated SQLite fixtures."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app import main
from app.database import session

PROJECTS = "/api/v1/projects"
EXPERIMENTS = "/api/v1/experiments"
ZERO_TASK_STATUS = {"planned": 0, "in_progress": 0, "completed": 0, "blocked": 0}
ZERO_TASK_PRIORITY = {"low": 0, "medium": 0, "high": 0, "urgent": 0}
ZERO_EXPERIMENT_STATUS = {"planned": 0, "running": 0, "completed": 0, "failed": 0}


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
        yield test_client


def create_project(client: TestClient, title: str, status: str = "planned") -> str:
    response = client.post(
        PROJECTS, json={"title": title, "status": status, "start_date": "2026-01-01"}
    )
    assert response.status_code == 201, response.text
    return f"{PROJECTS}/{response.json()['id']}"


def create_task(client: TestClient, project: str, status: str, priority: str) -> int:
    response = client.post(
        f"{project}/tasks",
        json={"title": "Task", "status": status, "priority": priority},
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def create_experiment(
    client: TestClient, project: str, task_id: int, status: str
) -> int:
    response = client.post(
        f"{project}/experiments",
        json={
            "task_id": task_id,
            "name": "Experiment",
            "research_method": "Observation",
            "status": status,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_missing_project_uses_established_error(client: TestClient) -> None:
    response = client.get(f"{PROJECTS}/999/summary")
    assert response.status_code == 404
    assert response.json() == {"detail": "Project not found"}


def test_empty_project_returns_all_categories(client: TestClient) -> None:
    project = create_project(client, "Empty")
    response = client.get(f"{project}/summary")
    assert response.status_code == 200
    assert response.json() == {
        "project_id": int(project.rsplit("/", 1)[-1]),
        "project_title": "Empty",
        "project_status": "planned",
        "tasks": {
            "total": 0,
            "by_status": ZERO_TASK_STATUS,
            "by_priority": ZERO_TASK_PRIORITY,
            "completion_percentage": 0.0,
        },
        "experiments": {
            "total": 0,
            "by_status": ZERO_EXPERIMENT_STATUS,
            "completion_percentage": 0.0,
        },
    }


def test_counts_across_tasks_and_projects_are_isolated(client: TestClient) -> None:
    first = create_project(client, "First project", "in_progress")
    second = create_project(client, "Second project", "completed")
    planned = create_task(client, first, "planned", "low")
    active = create_task(client, first, "in_progress", "medium")
    completed = create_task(client, first, "completed", "high")
    create_task(client, first, "completed", "urgent")
    create_task(client, first, "blocked", "high")
    other = create_task(client, second, "blocked", "low")
    create_experiment(client, first, planned, "planned")
    create_experiment(client, first, active, "running")
    create_experiment(client, first, active, "completed")
    create_experiment(client, first, active, "completed")
    create_experiment(client, first, completed, "failed")
    create_experiment(client, first, completed, "planned")
    create_experiment(client, second, other, "failed")

    first_response = client.get(f"{first}/summary")
    assert first_response.status_code == 200
    assert first_response.json() == {
        "project_id": int(first.rsplit("/", 1)[-1]),
        "project_title": "First project",
        "project_status": "in_progress",
        "tasks": {
            "total": 5,
            "by_status": {"planned": 1, "in_progress": 1, "completed": 2, "blocked": 1},
            "by_priority": {"low": 1, "medium": 1, "high": 2, "urgent": 1},
            "completion_percentage": 40.0,
        },
        "experiments": {
            "total": 6,
            "by_status": {"planned": 2, "running": 1, "completed": 2, "failed": 1},
            "completion_percentage": 33.33,
        },
    }
    second_response = client.get(f"{second}/summary")
    assert second_response.status_code == 200
    assert second_response.json() == {
        "project_id": int(second.rsplit("/", 1)[-1]),
        "project_title": "Second project",
        "project_status": "completed",
        "tasks": {
            "total": 1,
            "by_status": {**ZERO_TASK_STATUS, "blocked": 1},
            "by_priority": {**ZERO_TASK_PRIORITY, "low": 1},
            "completion_percentage": 0.0,
        },
        "experiments": {
            "total": 1,
            "by_status": {**ZERO_EXPERIMENT_STATUS, "failed": 1},
            "completion_percentage": 0.0,
        },
    }


def test_summary_reflects_updates_and_cascades(client: TestClient) -> None:
    project = create_project(client, "Fresh counts")
    task = create_task(client, project, "completed", "medium")
    experiment = create_experiment(client, project, task, "completed")
    url = f"{project}/summary"
    response = client.get(url)
    assert response.json()["tasks"]["completion_percentage"] == 100.0
    assert response.json()["experiments"]["completion_percentage"] == 100.0

    blocked = create_task(client, project, "blocked", "urgent")
    planned = create_task(client, project, "planned", "medium")
    create_experiment(client, project, planned, "failed")
    create_experiment(client, project, planned, "running")
    response = client.get(url)
    assert response.json()["tasks"]["completion_percentage"] == 33.33
    assert response.json()["experiments"]["completion_percentage"] == 33.33

    assert (
        client.patch(
            f"{project}/tasks/{blocked}", json={"status": "completed"}
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"{EXPERIMENTS}/{experiment}", json={"status": "failed"}
        ).status_code
        == 200
    )
    assert (
        client.patch(
            project, json={"title": "Renamed", "status": "in_progress"}
        ).status_code
        == 200
    )
    response = client.get(url)
    assert response.json()["project_title"] == "Renamed"
    assert response.json()["project_status"] == "in_progress"
    assert response.json()["tasks"]["completion_percentage"] == 66.67
    assert response.json()["experiments"]["completion_percentage"] == 0.0

    assert client.delete(f"{project}/tasks/{planned}").status_code == 204
    response = client.get(url)
    assert response.json()["tasks"]["total"] == 2
    assert response.json()["tasks"]["completion_percentage"] == 100.0
    assert response.json()["experiments"]["total"] == 1
    assert response.json()["experiments"]["by_status"] == {
        **ZERO_EXPERIMENT_STATUS,
        "failed": 1,
    }


def test_summary_is_documented(client: TestClient) -> None:
    assert client.get("/health").status_code == 200
    assert client.get("/docs").status_code == 200
    response = client.get("/openapi.json")
    assert response.status_code == 200
    spec = response.json()
    operation = spec["paths"][f"{PROJECTS}/{{project_id}}/summary"]["get"]
    assert [
        (parameter["name"], parameter["in"]) for parameter in operation["parameters"]
    ] == [("project_id", "path")]
    assert operation["responses"]["200"]["content"]["application/json"]["schema"] == {
        "$ref": "#/components/schemas/ProjectSummaryResponse"
    }
