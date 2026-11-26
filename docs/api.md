# API reference

The local base URL is `http://127.0.0.1:8000`. Domain routes use `/api/v1`.
[Swagger UI](http://127.0.0.1:8000/docs) and the
[OpenAPI document](http://127.0.0.1:8000/openapi.json) describe the live API.
The API has no authentication. Use it within a trusted local environment.

## Conventions

- Path IDs and the experiment-list `task_id` filter are positive integers
  up to 9,223,372,036,854,775,807. Experiment creation requires an integer JSON
  `task_id`.
- Write request bodies are limited to 512 KiB. Oversized requests return 413.
- Send JSON objects for write requests. Dates are shown as `YYYY-MM-DD`.
  `created_at` and `updated_at` are UTC timestamps set by the server.
- PATCH updates only supplied fields. Omitted fields keep their current values.
  Required fields reject null. Nullable fields can be cleared with null.
- Every list accepts `offset` (default 0, non-negative) and `limit` (default
  20, range 1–100). Records are ordered by ascending ID. Filters apply before
  pagination. Lists return `items`, matching `total` before pagination,
  `offset`, and `limit`. Offsets past the end yield an empty `items` list.
- Successful DELETE operations return **204 with an empty body**.

| Domain | Accepted values |
| --- | --- |
| Project status | `planned`, `in_progress`, `completed`, `archived` |
| Task status | `planned`, `in_progress`, `completed`, `blocked` |
| Task priority | `low`, `medium`, `high`, `urgent` |
| Experiment status | `planned`, `running`, `completed`, `failed` |

## Health

| Method and path | Purpose | Success | Errors |
| --- | --- | --- | --- |
| `GET /health` | Report application liveness and version. No parameters or body. | 200 with `status` and `version` | 500 |
| `GET /ready` | Report whether the database answers a trivial query. No parameters or body. | 200 with `status` and `version` | 500, 503 |

Default release response:

```json
{"status": "ok", "version": "1.0.1"}
```

`GET /health` reports process liveness only and never touches the database.

`GET /ready` runs one trivial query (`SELECT 1`) and returns
`{"status": "ready", "version": "1.0.1"}` when the database answers. If the query
fails, it returns `503` with `{"detail": "Service is not ready."}`. The response
never includes driver messages, SQL, or file paths, and the server log records
only the exception type. The check is cheap enough for frequent orchestrator
probes. Use `/health` for liveness probes and `/ready` for readiness probes, so
a database outage stops traffic without restarting the process.

## Projects

| Method and path | Purpose and inputs | Success | Errors |
| --- | --- | --- | --- |
| `POST /api/v1/projects` | Create a project from the JSON fields below. | 201 project | 409, 422, 500 |
| `GET /api/v1/projects` | List projects. Optional `status`, `offset`, and `limit` query parameters. | 200 project page | 422, 500 |
| `GET /api/v1/projects/{project_id}` | Read a project by path ID. | 200 project | 404, 422, 500 |
| `PATCH /api/v1/projects/{project_id}` | Update supplied project fields by path ID. | 200 project | 404, 409, 422, 500 |
| `DELETE /api/v1/projects/{project_id}` | Delete the project, its tasks, and their experiments. | 204 | 404, 409, 422, 500 |

Create requires `title` and `start_date`. Titles are trimmed, non-empty, and
limited to 200 characters. Optional `description` is nullable and limited to
5,000 characters. `status` defaults to `planned`. Optional `end_date` is
nullable and must be on or after `start_date`. The PATCH date rule applies to
the effective dates after combining stored and supplied values.

Create request:

```json
{
  "title": "Interface accessibility study",
  "description": "Compare two synthetic interface prototypes.",
  "status": "in_progress",
  "start_date": "2026-01-12"
}
```

Example project response:

```json
{
  "id": 1,
  "title": "Interface accessibility study",
  "description": "Compare two synthetic interface prototypes.",
  "status": "in_progress",
  "start_date": "2026-01-12",
  "end_date": null,
  "created_at": "2026-01-12T09:00:00Z",
  "updated_at": "2026-01-12T09:00:00Z"
}
```

Save the request as `project.json` and send it from the terminal:

```sh
curl --json @project.json http://127.0.0.1:8000/api/v1/projects
```

In PowerShell use `curl.exe` with `"@project.json"` quoted.

## Tasks

| Method and path | Purpose and inputs | Success | Errors |
| --- | --- | --- | --- |
| `POST /api/v1/projects/{project_id}/tasks` | Create a task under the project path ID. JSON body below. | 201 task | 404, 409, 422, 500 |
| `GET /api/v1/projects/{project_id}/tasks` | List tasks under the project. Optional `status`, `priority`, `offset`, and `limit`. | 200 task page | 404, 422, 500 |
| `GET /api/v1/projects/{project_id}/tasks/{task_id}` | Read the task scoped to the project. | 200 task | 404, 422, 500 |
| `PATCH /api/v1/projects/{project_id}/tasks/{task_id}` | Update supplied task fields within the project. | 200 task | 404, 409, 422, 500 |
| `DELETE /api/v1/projects/{project_id}/tasks/{task_id}` | Delete the task and its experiments. | 204 | 404, 409, 422, 500 |

Create requires a trimmed, non-empty `title` of at most 200 characters.
Optional `description` is nullable and limited to 5,000 characters.
`status` defaults to `planned` and `priority` to `medium`. Optional
`due_date` is nullable and may be in the past. Project ownership comes from
the path and is fixed for updates.

Create request:

```json
{
  "title": "Inspect keyboard navigation",
  "status": "completed",
  "priority": "high",
  "due_date": "2026-01-20"
}
```

Filtering and pagination example:

```sh
curl "http://127.0.0.1:8000/api/v1/projects/1/tasks?status=completed&priority=high&offset=0&limit=10"
```

Example page with one task:

```json
{
  "items": [
    {
      "id": 1,
      "project_id": 1,
      "title": "Inspect keyboard navigation",
      "description": null,
      "status": "completed",
      "priority": "high",
      "due_date": "2026-01-20",
      "created_at": "2026-01-12T09:01:00Z",
      "updated_at": "2026-01-12T09:01:00Z"
    }
  ],
  "total": 1,
  "offset": 0,
  "limit": 10
}
```

## Experiments

| Method and path | Purpose and inputs | Success | Errors |
| --- | --- | --- | --- |
| `POST /api/v1/projects/{project_id}/experiments` | Create an experiment for a task in the project. JSON body below. | 201 experiment | 404, 409, 422, 500 |
| `GET /api/v1/projects/{project_id}/experiments` | List project experiments. Optional `status`, `task_id`, `offset`, and `limit`. | 200 experiment page | 404, 422, 500 |
| `GET /api/v1/projects/{project_id}/experiments/{experiment_id}` | Read an experiment that belongs to the project. | 200 experiment | 404, 422, 500 |
| `PATCH /api/v1/projects/{project_id}/experiments/{experiment_id}` | Update supplied experiment fields. | 200 experiment | 404, 409, 422, 500 |
| `DELETE /api/v1/projects/{project_id}/experiments/{experiment_id}` | Delete an experiment that belongs to the project. | 204 | 404, 409, 422, 500 |

The project-scoped item routes are canonical. They return `404` with
`{"detail":"Project not found"}` for a missing project and
`{"detail":"Experiment not found"}` when the experiment does not exist or
belongs to another project.

### Deprecated unscoped routes

These routes from v1.0.x still work and return the same responses. They are
marked `deprecated` in OpenAPI and are not checked against a project. They are
removed only in the next major API version, so migrate when convenient.

| Deprecated route | Replacement |
| --- | --- |
| `GET /api/v1/experiments/{experiment_id}` | `GET /api/v1/projects/{project_id}/experiments/{experiment_id}` |
| `PATCH /api/v1/experiments/{experiment_id}` | `PATCH /api/v1/projects/{project_id}/experiments/{experiment_id}` |
| `DELETE /api/v1/experiments/{experiment_id}` | `DELETE /api/v1/projects/{project_id}/experiments/{experiment_id}` |

The `project_id` for a replacement call is the project that owns the
experiment's task.

Create requires `task_id`, `name`, and `research_method`. Name and method are
trimmed and non-empty, with limits of 200 and 150 characters. `status` defaults
to `planned`. `parameters` and `metrics` default to empty JSON objects.
Nested JSON values are supported, with string object keys and finite numbers.
Each object is limited to 64 KiB as compact UTF-8 JSON and 32 container levels,
including the outer object. These limits apply to both create and update.
SQLite may store a larger escaped representation.
An update replaces a supplied object in full. Send `{}` to clear it.
Optional `notes` is nullable and limited to 5,000 characters. PATCH rejects
reassignment to another task. A list filter for a task outside the project
returns an empty page.

Create request:

```json
{
  "task_id": 1,
  "name": "Prototype keyboard comparison",
  "research_method": "Checklist-based observation",
  "status": "completed",
  "parameters": {"checklist": {"items": ["focus order", "activation"]}},
  "metrics": {"illustrative_synthetic_values": {"checks_passed": 2}},
  "notes": "Synthetic example. Metrics are illustrative."
}
```

Example experiment response:

```json
{
  "id": 1,
  "task_id": 1,
  "name": "Prototype keyboard comparison",
  "research_method": "Checklist-based observation",
  "status": "completed",
  "parameters": {"checklist": {"items": ["focus order", "activation"]}},
  "metrics": {"illustrative_synthetic_values": {"checks_passed": 2}},
  "notes": "Synthetic example. Metrics are illustrative.",
  "created_at": "2026-01-12T09:02:00Z",
  "updated_at": "2026-01-12T09:02:00Z"
}
```

Filtering and pagination example:

```sh
curl "http://127.0.0.1:8000/api/v1/projects/1/experiments?status=completed&task_id=1&offset=0&limit=10"
```

## Project summary

| Method and path | Purpose and inputs | Success | Errors |
| --- | --- | --- | --- |
| `GET /api/v1/projects/{project_id}/summary` | Aggregate the specified project. No query parameters or body. | 200 summary | 404, 422, 500 |

```sh
curl http://127.0.0.1:8000/api/v1/projects/1/summary
```

Example summary after creating the project, task, and experiment above:

```json
{
  "project_id": 1,
  "project_title": "Interface accessibility study",
  "project_status": "in_progress",
  "tasks": {
    "total": 1,
    "by_status": {"planned": 0, "in_progress": 0, "completed": 1, "blocked": 0},
    "by_priority": {"low": 0, "medium": 0, "high": 1, "urgent": 0},
    "completion_percentage": 100.0
  },
  "experiments": {
    "total": 1,
    "by_status": {"planned": 0, "running": 0, "completed": 1, "failed": 0},
    "completion_percentage": 100.0
  }
}
```

Completion is the percentage of records with status `completed`, rounded to
two decimals, or `0.0` when the total is zero.

## Error responses

| Status | Behavior |
| --- | --- |
| 404 | A missing resource or ownership mismatch returns a string such as `{"detail":"Task not found"}`. |
| 409 | An integrity conflict returns `{"detail":"The operation conflicts with database constraints."}`. |
| 413 | A write request exceeds the body size limit. |
| 422 | Request validation returns an array of field errors. An invalid effective Project PATCH date range returns `{"detail":"end_date cannot be earlier than start_date"}`. |
| 500 | An unexpected failure returns `{"detail":"An unexpected error occurred."}`. |
| 503 | `GET /ready` returns `{"detail":"Service is not ready."}` when the database check fails. |

Example request-validation error for a missing title:

```json
{"detail": [{"loc": ["body", "title"], "msg": "Field required", "type": "missing"}]}
```
