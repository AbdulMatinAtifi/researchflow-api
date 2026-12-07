# ResearchFlow API architecture

## Layers and request lifecycle

1. FastAPI dispatches the HTTP request to the matching router.
2. FastAPI and Pydantic validate path, query, and body values.
3. The router calls a service with validated inputs and the request's SQLAlchemy session.
4. The service applies ownership and domain rules, then runs ORM queries or mutations.
5. SQLAlchemy executes against SQLite. Services commit successful writes and roll
   back a failed commit. The dependency also rolls back an exceptional request
   and closes its session.
6. FastAPI serializes successful results using the endpoint's response schema.

| Layer | Responsibility |
| --- | --- |
| `app/main.py` | App creation, router registration, exception handlers, and lifespan |
| `app/routers/` | HTTP methods, URLs, parameter binding, and response models |
| `app/schemas/` | Validation and serialization, including partial updates |
| `app/services/` | Resource lookup, ownership checks, writes, and statistics |
| `app/models/` | Keys, fields, constraints, indexes, and relationships |
| `app/database/` | Shared engine, session factory and dependency, base, and UTC type |
| `app/core/` | Environment settings, API parameter bounds, exception mapping, and logging |

Alembic applies schema changes through an explicit deployment command. The
lifespan configures logging and disposes the engine at shutdown. `/health`
reports liveness and version. `/ready` checks database connectivity and
compares recorded revisions with the installed migration heads. See the
[migration guide](migrations.md) for initialization and legacy adoption.

```mermaid
sequenceDiagram
    participant C as API client
    participant R as FastAPI router
    participant S as Service
    participant D as SQLite via SQLAlchemy
    C->>R: HTTP request
    R->>R: Validate query, path, and body
    R->>S: Validated input and request session
    S->>D: Query or write
    D-->>S: Data or database error
    alt Write succeeds
        S->>D: Commit transaction
    else Write fails
        S->>D: Roll back transaction
    end
    S-->>R: Result or error
    R-->>C: Serialized response
```

## Database model

```mermaid
erDiagram
    PROJECT ||--o{ TASK : contains
    TASK ||--o{ EXPERIMENT : contains
    PROJECT {
        int id PK
        string title
        text description
        string status
        date start_date
        date end_date
        datetime created_at
        datetime updated_at
    }
    TASK {
        int id PK
        int project_id FK
        string title
        text description
        string status
        string priority
        date due_date
        datetime created_at
        datetime updated_at
    }
    EXPERIMENT {
        int id PK
        int task_id FK
        string name
        string research_method
        string status
        json parameters
        json metrics
        text notes
        datetime created_at
        datetime updated_at
    }
```

Every task has one project. Every experiment has one task, so its project
ownership comes from `Task.project_id`. SQLite foreign keys are enabled on
each connection. `ON DELETE CASCADE`, ORM delete-orphan behavior, and passive
deletes carry a parent deletion through its descendants. The shared timestamp
mixin stores UTC values through `UTCDateTime`, which restores timezone awareness
when values are read.

## Project statistics

The summary first resolves the project. A grouped task query counts each
status and priority combination. The service adds those counts into separate
status and priority totals. An independent query joins experiments to tasks,
filters by `Task.project_id`, and counts experiments by status. Separate
queries avoid multiplying task counts when a task has several experiments.

Task and experiment completion each use `completed / total × 100`, rounded
to two decimal places. Zero denominators yield `0.0`. All existing categories
appear, including those with zero records. Counts are read from the database
on each request.

## Errors and transactions

Missing resources and ownership misses return 404. Invalid inputs return 422
with field location, error type, and message. Submitted values and validation
context are omitted. An invalid effective project date range on PATCH returns
a string detail. Integrity failures return a generic 409. Unexpected
application, database, or response-validation failures return a generic 500.

The server logs unexpected application tracebacks. Database logs use
diagnostic types or codes and omit raw statements and parameters. Each write
service owns its transaction boundary. The shared session dependency supplies
rollback and cleanup when a request raises. Summary queries are read-only.

## Demonstration seeding

The explicit CLI reuses the configured development SQLite engine, models, and
session factory. Exact natural keys are project title, project ID plus task
title, and task ID plus experiment name. Normal runs create missing rows and
keep existing values. Dry run shows the plan without writing or creating a
missing database file. Reset deletes eligible demo children before parents,
preserves parents with unrelated descendants, and recreates the synthetic
dataset in one transaction. The environment and target database are checked
before the command opens a session. See the [seed guide](seed_data.md).
