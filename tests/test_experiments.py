"""Experiment API and database tests backed by temporary SQLite files."""

import json
from collections.abc import Iterator
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect, select
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app import main
from app.database import session
from app.models import Experiment, Task
from app.schemas.experiment import ExperimentCreate
from app.services import experiment_service

PROJECTS = "/api/v1/projects"
EXPERIMENTS = "/api/v1/experiments"  # deprecated unscoped aliases
RECORD = {"name": "Baseline", "research_method": "Simulation"}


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
        assert inspect(database_engine).has_table("experiments")
        yield test_client


def create_task(client: TestClient, project_id: int) -> int:
    response = client.post(f"{PROJECTS}/{project_id}/tasks", json={"title": "Task"})
    assert response.status_code == 201, response.text
    return response.json()["id"]


@pytest.fixture
def parent(client: TestClient) -> tuple[int, int]:
    response = client.post(
        PROJECTS, json={"title": "Project", "start_date": "2026-01-10"}
    )
    assert response.status_code == 201, response.text
    project_id = response.json()["id"]
    return project_id, create_task(client, project_id)


def collection(project_id: int) -> str:
    return f"{PROJECTS}/{project_id}/experiments"


def scoped(project_id: int, experiment_id: int) -> str:
    return f"{collection(project_id)}/{experiment_id}"


def create_experiment(
    client: TestClient, parent: tuple[int, int], **fields: object
) -> dict:
    project_id, task_id = parent
    response = client.post(
        collection(project_id), json={**RECORD, "task_id": task_id, **fields}
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_crud(client: TestClient, parent: tuple[int, int]) -> None:
    created = create_experiment(
        client, parent, name=" Baseline ", research_method=" Simulation "
    )
    assert created["name"] == "Baseline"
    assert created["research_method"] == "Simulation"
    assert created["status"] == "planned"
    assert created["task_id"] == parent[1]
    assert created["parameters"] == created["metrics"] == {}
    assert created["notes"] is None
    creation = datetime.fromisoformat(created["created_at"])
    initial_update = datetime.fromisoformat(created["updated_at"])
    assert creation.tzinfo is initial_update.tzinfo is UTC
    assert creation <= initial_update
    url = f"{EXPERIMENTS}/{created['id']}"
    assert client.get(url).status_code == 200
    assert client.get(url).json() == created

    changes = {
        "name": "Second trial",
        "research_method": "Observation",
        "status": "running",
        "parameters": {"layers": [{"size": 10}, None]},
        "metrics": {"scores": [0.5, True]},
        "notes": "Record environment",
    }
    response = client.patch(url, json=changes)
    assert response.status_code == 200
    updated = response.json()
    assert updated == {**created, **changes, "updated_at": updated["updated_at"]}
    timestamp = datetime.fromisoformat(updated["updated_at"])
    assert timestamp.tzinfo is UTC and timestamp > initial_update
    assert client.get(url).json() == updated
    assert client.patch(url, json={}).json() == updated

    response = client.patch(url, json={"parameters": {"replacement": True}})
    replaced = response.json()
    assert response.status_code == 200
    assert replaced == {
        **updated,
        "parameters": {"replacement": True},
        "updated_at": replaced["updated_at"],
    }
    response = client.patch(url, json={"notes": None, "parameters": {}, "metrics": {}})
    assert response.status_code == 200
    assert response.json()["notes"] is None
    assert response.json()["parameters"] == response.json()["metrics"] == {}
    assert client.get(url).json() == response.json()
    response = client.delete(url)
    assert response.status_code == 204 and response.content == b""
    assert client.get(url).status_code == 404


@pytest.mark.parametrize(
    "changes",
    [
        {"name": None},
        {"name": " \t "},
        {"name": "a" * 201},
        {"research_method": None},
        {"research_method": "  "},
        {"research_method": "a" * 151},
        {"status": "blocked"},
        {"status": None},
        {"notes": "x" * 5001},
        {"parameters": [1]},
        {"parameters": None},
        {"metrics": "invalid"},
        {"metrics": None},
    ],
)
def test_invalid_create_and_update(
    client: TestClient, parent: tuple[int, int], changes: dict[str, object]
) -> None:
    url = collection(parent[0])
    assert (
        client.post(url, json={**RECORD, "task_id": parent[1], **changes}).status_code
        == 422
    )
    assert client.get(url).json()["total"] == 0
    created = create_experiment(client, parent)
    item = f"{EXPERIMENTS}/{created['id']}"
    assert client.patch(item, json=changes).status_code == 422
    assert client.get(item).json() == created


@pytest.mark.parametrize("task_id", [0, -1, True, "1", 1.5, None])
def test_task_id_requires_positive_integer(
    client: TestClient, parent: tuple[int, int], task_id: object
) -> None:
    assert (
        client.post(
            collection(parent[0]), json={**RECORD, "task_id": task_id}
        ).status_code
        == 422
    )


@pytest.mark.parametrize("field", ["task_id", "name", "research_method"])
def test_required_fields(
    client: TestClient, parent: tuple[int, int], field: str
) -> None:
    payload = {**RECORD, "task_id": parent[1]}
    del payload[field]
    assert client.post(collection(parent[0]), json=payload).status_code == 422


@pytest.mark.parametrize("number", [float("nan"), float("inf"), float("-inf")])
def test_reject_non_finite_numbers(
    client: TestClient, parent: tuple[int, int], number: float
) -> None:
    headers = {"Content-Type": "application/json"}
    payload = {**RECORD, "task_id": parent[1], "parameters": {"nested": [number]}}
    response = client.post(
        collection(parent[0]), content=json.dumps(payload), headers=headers
    )
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", "parameters"]
    created = create_experiment(client, parent)
    response = client.patch(
        f"{EXPERIMENTS}/{created['id']}",
        content=json.dumps({"metrics": {"n": number}}),
        headers=headers,
    )
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", "metrics"]


def test_ownership(client: TestClient, parent: tuple[int, int]) -> None:
    project_id, task_id = parent
    other = client.post(
        PROJECTS, json={"title": "Other", "start_date": "2026-01-01"}
    ).json()["id"]
    other_task = create_task(client, other)
    for project, task, detail in [
        (999, task_id, "Project not found"),
        (project_id, 999, "Task not found"),
        (project_id, other_task, "Task not found"),
    ]:
        response = client.post(collection(project), json={**RECORD, "task_id": task})
        assert response.status_code == 404 and response.json()["detail"] == detail
    assert client.get(collection(999)).status_code == 404
    created = create_experiment(client, parent)
    url = f"{EXPERIMENTS}/{created['id']}"
    assert client.patch(url, json={"task_id": other_task}).status_code == 422
    assert client.get(url).json() == created


@pytest.mark.parametrize("method", ["GET", "PATCH", "DELETE"])
def test_missing_experiment(client: TestClient, method: str) -> None:
    response = client.request(
        method, f"{EXPERIMENTS}/999", **({"json": {}} if method == "PATCH" else {})
    )
    assert response.status_code == 404
    assert response.json() == {"detail": "Experiment not found"}


def test_filter_and_paginate(client: TestClient, parent: tuple[int, int]) -> None:
    project_id, task_id = parent
    url = collection(project_id)
    assert client.get(url).json() == {"items": [], "total": 0, "offset": 0, "limit": 20}
    second_task = create_task(client, project_id)
    other = client.post(
        PROJECTS, json={"title": "Other", "start_date": "2026-01-01"}
    ).json()["id"]
    other_task = create_task(client, other)
    first = create_experiment(client, parent, status="completed")
    second = create_experiment(client, (project_id, second_task), status="failed")
    third = create_experiment(client, parent, status="completed")
    create_experiment(client, (other, other_task), status="completed")
    for params, items, total in [
        ({}, [first, second, third], 3),
        ({"status": "completed"}, [first, third], 2),
        ({"task_id": second_task}, [second], 1),
        ({"task_id": other_task}, [], 0),
        ({"status": "failed", "task_id": task_id}, [], 0),
        (
            {"status": "completed", "task_id": task_id, "offset": 1, "limit": 1},
            [third],
            2,
        ),
        ({"offset": 10, "limit": 100}, [], 3),
    ]:
        response = client.get(url, params=params)
        assert response.status_code == 200
        assert response.json() == {
            "items": items,
            "total": total,
            "offset": params.get("offset", 0),
            "limit": params.get("limit", 20),
        }


@pytest.mark.parametrize(
    "query", ["offset=-1", "limit=0", "limit=101", "status=bad", "task_id=0"]
)
def test_invalid_filters(
    client: TestClient, parent: tuple[int, int], query: str
) -> None:
    assert client.get(f"{collection(parent[0])}?{query}").status_code == 422


@pytest.mark.parametrize("delete_parent", ["task", "project", "loaded_task"])
def test_relationships_and_cascade(
    client: TestClient,
    parent: tuple[int, int],
    delete_parent: str,
    database_session_factory: sessionmaker[Session],
) -> None:
    project_id, task_id = parent
    parameters = {"layers": [{"units": [16, 32]}, None]}
    metrics = {"samples": [{"scores": [0.2, 1]}, False]}
    first = create_experiment(client, parent, parameters=parameters, metrics=metrics)
    second = create_experiment(client, parent)
    other = client.post(
        PROJECTS, json={"title": "Other", "start_date": "2026-01-01"}
    ).json()["id"]
    unaffected = create_experiment(client, (other, create_task(client, other)))
    with database_session_factory() as database:
        task = database.get(Task, task_id)
        assert task is not None
        by_id = {experiment.id: experiment for experiment in task.experiments}
        assert set(by_id) == {first["id"], second["id"]}
        assert all(experiment.task is task for experiment in by_id.values())
        assert by_id[first["id"]].parameters == parameters
        assert by_id[first["id"]].metrics == metrics
        assert by_id[second["id"]].parameters == by_id[second["id"]].metrics == {}
        if delete_parent == "loaded_task":
            database.delete(task)
            database.commit()
    if delete_parent == "task":
        assert (
            client.delete(f"{PROJECTS}/{project_id}/tasks/{task_id}").status_code == 204
        )
    if delete_parent == "project":
        assert client.delete(f"{PROJECTS}/{project_id}").status_code == 204
    with database_session_factory() as database:
        assert database.get(Task, task_id) is None
        assert set(database.scalars(select(Experiment.id))) == {unaffected["id"]}


def test_constraints_and_rollback(
    client: TestClient,
    parent: tuple[int, int],
    database_engine: Engine,
    database_session_factory: sessionmaker[Session],
) -> None:
    created = create_experiment(client, parent)
    for column, value in [("status", "invalid"), ("task_id", 999)]:
        with pytest.raises(IntegrityError), database_engine.begin() as connection:
            connection.exec_driver_sql(
                f"UPDATE experiments SET {column} = ? WHERE id = ?",
                (value, created["id"]),
            )
    with database_engine.begin() as connection:
        connection.exec_driver_sql(
            "CREATE TRIGGER reject_experiment BEFORE INSERT ON experiments "
            "WHEN NEW.name = 'Rejected' BEGIN SELECT RAISE(ABORT, 'Rejected'); END"
        )
    with database_session_factory() as database:
        with pytest.raises(IntegrityError):
            experiment_service.create_experiment(
                database,
                parent[0],
                ExperimentCreate(
                    task_id=parent[1], name="Rejected", research_method="Simulation"
                ),
            )
        result = experiment_service.create_experiment(
            database, parent[0], ExperimentCreate(task_id=parent[1], **RECORD)
        )
        assert result.id != created["id"]


def test_openapi_and_existing_routes(client: TestClient) -> None:
    assert client.get("/health").status_code == 200
    assert client.get("/docs").status_code == 200
    response = client.get("/openapi.json")
    assert response.status_code == 200
    paths = response.json()["paths"]
    assert set(paths[f"{PROJECTS}/{{project_id}}/experiments"]) == {"get", "post"}
    item = paths[f"{EXPERIMENTS}/{{experiment_id}}"]
    assert set(item) == {"get", "patch", "delete"}
    assert "content" not in item["delete"]["responses"]["204"]
    assert all(operation["deprecated"] is True for operation in item.values())
    assert {method: operation["operationId"] for method, operation in item.items()} == {
        "get": "get_experiment_api_v1_experiments__experiment_id__get",
        "patch": "update_experiment_api_v1_experiments__experiment_id__patch",
        "delete": "delete_experiment_api_v1_experiments__experiment_id__delete",
    }
    canonical = paths[f"{PROJECTS}/{{project_id}}/experiments/{{experiment_id}}"]
    assert set(canonical) == {"get", "patch", "delete"}
    assert "content" not in canonical["delete"]["responses"]["204"]
    assert not any(operation.get("deprecated") for operation in canonical.values())
    assert {"404", "422"} <= canonical["get"]["responses"].keys()
    assert {"404", "409", "422"} <= canonical["patch"]["responses"].keys()
    assert set(paths[PROJECTS]) == {"get", "post"}
    assert set(paths[f"{PROJECTS}/{{project_id}}/tasks"]) == {"get", "post"}


@pytest.mark.parametrize("field", ["parameters", "metrics"])
def test_json_limits_on_create_and_patch(
    client: TestClient, parent: tuple[int, int], field: str
) -> None:
    path = collection(parent[0])
    overhead = len(json.dumps({"x": ""}, separators=(",", ":")).encode("utf-8"))
    allowed = {"x": "é" * ((64 * 1024 - overhead) // 2) + "a" * (overhead % 2)}
    experiment = create_experiment(client, parent, **{field: allowed})
    item = f"{EXPERIMENTS}/{experiment['id']}"
    nested = []
    for _ in range(30):
        nested = [nested]
    allowed_depth = {"x": nested}
    create_experiment(client, parent, **{field: allowed_depth})
    assert client.patch(item, json={field: allowed_depth}).status_code == 200
    assert client.patch(item, json={field: allowed}).status_code == 200
    for value in ({"x": allowed["x"] + "a"}, {"x": [nested]}):
        payload = {**RECORD, "task_id": parent[1], field: value}
        assert client.post(path, json=payload).status_code == 422
        assert client.patch(item, json={field: value}).status_code == 422
    assert client.get(item).json()[field] == allowed


def test_very_deep_json_is_rejected_safely(
    client: TestClient, parent: tuple[int, int]
) -> None:
    experiment = create_experiment(client, parent)
    deep = '{"x":' + "[" * 400 + "0" + "]" * 400 + "}"
    headers = {"content-type": "application/json"}
    path = collection(parent[0])
    fields = json.dumps({**RECORD, "task_id": parent[1]})[:-1]
    responses = [
        client.post(
            path, content=fields + ',"parameters":' + deep + "}", headers=headers
        ),
        client.patch(
            f"{EXPERIMENTS}/{experiment['id']}",
            content='{"metrics":' + deep + "}",
            headers=headers,
        ),
    ]
    for response in responses:
        assert response.status_code == 422


def test_scoped_crud_matches_deprecated_aliases(
    client: TestClient, parent: tuple[int, int], monkeypatch: pytest.MonkeyPatch
) -> None:
    project_id, _ = parent
    created = create_experiment(client, parent)
    url = scoped(project_id, created["id"])
    legacy = f"{EXPERIMENTS}/{created['id']}"
    assert client.get(url).json() == client.get(legacy).json() == created

    timestamp = datetime(2030, 1, 1, tzinfo=UTC)
    monkeypatch.setattr(experiment_service, "utc_now", lambda: timestamp)
    changes = {"status": "running", "notes": "Started"}
    canonical_response = client.patch(url, json=changes)
    legacy_response = client.patch(legacy, json=changes)
    assert canonical_response.status_code == legacy_response.status_code == 200
    updated = canonical_response.json()
    assert updated == legacy_response.json()
    assert updated["status"] == "running" and updated["notes"] == "Started"
    assert client.get(legacy).json() == updated

    other = create_experiment(client, parent)
    canonical_delete = client.delete(url)
    legacy_delete = client.delete(f"{EXPERIMENTS}/{other['id']}")
    assert canonical_delete.status_code == legacy_delete.status_code == 204
    assert canonical_delete.content == legacy_delete.content == b""
    assert client.get(url).status_code == 404
    assert client.get(legacy).status_code == 404
    assert client.get(scoped(project_id, other["id"])).status_code == 404


def test_scoped_routes_enforce_project_ownership(
    client: TestClient, parent: tuple[int, int]
) -> None:
    other_project = client.post(
        PROJECTS, json={"title": "Other", "start_date": "2026-01-01"}
    ).json()["id"]
    created = create_experiment(client, parent)
    url = scoped(other_project, created["id"])
    not_found = {"detail": "Experiment not found"}

    for method in ("GET", "PATCH", "DELETE"):
        kwargs = {"json": {"status": "failed"}} if method == "PATCH" else {}
        response = client.request(method, url, **kwargs)
        assert response.status_code == 404, method
        assert response.json() == not_found, method

    # The failed attempts must not have changed or removed the record.
    assert client.get(scoped(parent[0], created["id"])).json() == created


@pytest.mark.parametrize("method", ["GET", "PATCH", "DELETE"])
def test_scoped_routes_report_missing_project_and_experiment(
    client: TestClient, parent: tuple[int, int], method: str
) -> None:
    kwargs = {"json": {}} if method == "PATCH" else {}
    missing_project = client.request(method, scoped(999, 1), **kwargs)
    assert missing_project.status_code == 404
    assert missing_project.json() == {"detail": "Project not found"}

    missing_experiment = client.request(method, scoped(parent[0], 999), **kwargs)
    assert missing_experiment.status_code == 404
    assert missing_experiment.json() == {"detail": "Experiment not found"}


@pytest.mark.parametrize("method", ["GET", "PATCH", "DELETE"])
@pytest.mark.parametrize("path", ["/0/experiments/1", "/1/experiments/0"])
def test_scoped_routes_reject_non_positive_ids(
    client: TestClient, method: str, path: str
) -> None:
    kwargs = {"json": {}} if method == "PATCH" else {}
    assert client.request(method, f"{PROJECTS}{path}", **kwargs).status_code == 422


def test_scoped_patch_rejects_task_reassignment(
    client: TestClient, parent: tuple[int, int]
) -> None:
    project_id, _ = parent
    other_task = create_task(client, project_id)
    created = create_experiment(client, parent)
    url = scoped(project_id, created["id"])
    assert client.patch(url, json={"task_id": other_task}).status_code == 422
    assert client.get(url).json() == created
