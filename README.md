# ResearchFlow API

A REST API for managing research projects, tasks, and experiment records with FastAPI, SQLAlchemy, and Alembic.

[![CI](https://github.com/AbdulMatinAtifi/researchflow-api/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/AbdulMatinAtifi/researchflow-api/actions/workflows/ci.yml)

[Stable release v1.1.0](https://github.com/AbdulMatinAtifi/researchflow-api/releases/tag/v1.1.0) · [API reference](docs/api.md) · [Migration guide](docs/migrations.md)

## Overview

ResearchFlow gives students and research teams a structured way to organize
projects, track work, and record experiments. Projects describe the research
initiative, tasks break down the work, and experiments capture methods,
parameters, metrics, and observations. Project summaries show progress from
the current database records.

## Key features

- Project, task, and experiment CRUD, with scoped relationships and cascading deletion.
- Filtered, paginated collections and project summaries by status and task priority.
- JSON experiment parameters and metrics, with UTC-aware creation and update timestamps.
- Validated inputs, centralized error responses, and explicit transaction rollback.
- A development-only seed command with preview and guarded reset.
- Explicit SQLite migrations and verified backup and adoption for legacy databases.

## Technology stack

| Component | Version or role |
| --- | --- |
| Python | 3.12 |
| FastAPI / Uvicorn | 0.148.0 / 0.38.0 |
| Alembic | 1.20.1 |
| SQLAlchemy / SQLite | 2.0.44 / SQLite bundled with Python |
| Pydantic / pydantic-settings | 2.12.5 / 2.14.2 |
| Pytest / HTTPX2 / Ruff | 9.0.3 / 2.16.2 / 0.14.14 |
| GitHub Actions / Dependabot | CI and weekly dependency updates |

## Architecture

Routers accept HTTP requests and Pydantic schemas validate inputs. Services
apply domain rules and query SQLAlchemy models through a request-scoped
database session. FastAPI serializes the result through response schemas.
Core modules handle configuration, logging, and errors. Each experiment
belongs to one task and inherits its project through that task.

See the [architecture guide](docs/architecture.md) for the ER diagram, request
lifecycle, transaction boundaries, and summary queries.

## Installation and startup

### Windows PowerShell

```powershell
git clone https://github.com/AbdulMatinAtifi/researchflow-api.git
cd researchflow-api
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
alembic upgrade head
uvicorn app.main:app --reload
```

### Linux and macOS

```sh
git clone https://github.com/AbdulMatinAtifi/researchflow-api.git
cd researchflow-api
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
alembic upgrade head
uvicorn app.main:app --reload
```

HTTP error responses omit debug tracebacks.

The example configuration uses development mode and a local SQLite file.
Keep `RESEARCHFLOW_ENVIRONMENT=development` and, for seeding,
`APP_ENV=development`. If you change `RESEARCHFLOW_DATABASE_URL`, point it at
your local database. Keep your actual `.env` out of Git.

| Setting | Default |
| --- | --- |
| `RESEARCHFLOW_APP_NAME` | `ResearchFlow API` |
| `RESEARCHFLOW_APP_VERSION` | `1.1.0` |
| `RESEARCHFLOW_ENVIRONMENT` | `development` |
| `RESEARCHFLOW_DATABASE_URL` | `sqlite:///./researchflow.db` |
| `RESEARCHFLOW_LOG_LEVEL` | `INFO` |
| `APP_ENV` | Unset. The example opts in to development seeding. |
| `RESEARCHFLOW_TEST_DATABASE_URL` | Unset. Set it to protect a test database from the seed command. |

### Database initialization

Run `alembic upgrade head` to initialize a fresh database. For an existing
unversioned SQLite database, follow the [migration guide](docs/migrations.md)
to verify the schema, create a backup, and adopt the baseline before upgrading.
The default file is `researchflow.db` in the repository root. SQLite foreign
keys are enabled per connection and the ORM restores UTC-aware timestamps.

### Running the demonstration database

After migrating, run these commands from the repository root with the virtual
environment active:

```text
python -m scripts.seed_database
python -m scripts.seed_database --dry-run
python -m scripts.seed_database --reset
python -m scripts.seed_database --reset --yes
```

A clean database gets three projects, nine tasks, and six experiments.
These are synthetic records, and all numerical metrics are illustrative.
The command validates the development environment and target SQLite file.
A reset matches exact demo names, preserves parents with unrelated children,
and requires typed confirmation unless `--yes` is supplied with `--reset`.
See the [seed guide](docs/seed_data.md) for setup and safety details.

## Try the demo

On a freshly migrated local database, run `python -m scripts.seed_database`
before starting Uvicorn. In Swagger UI, open `GET /api/v1/projects`, choose
a demo project ID, then run `GET /api/v1/projects/{project_id}/summary` and
`GET /api/v1/projects/{project_id}/experiments`. The responses show progress
counts and illustrative experiment metrics from synthetic records.

## API overview

The default server is `http://127.0.0.1:8000`. Open [Swagger UI](http://127.0.0.1:8000/docs),
[OpenAPI JSON](http://127.0.0.1:8000/openapi.json), [health](http://127.0.0.1:8000/health),
or [ready](http://127.0.0.1:8000/ready).
The API exposes 18 current operations, including liveness and readiness, plus three deprecated experiment aliases.

| Methods | Path |
| --- | --- |
| GET | `/health` |
| GET | `/ready` |
| GET, POST | `/api/v1/projects` |
| GET, PATCH, DELETE | `/api/v1/projects/{project_id}` |
| GET | `/api/v1/projects/{project_id}/summary` |
| GET, POST | `/api/v1/projects/{project_id}/tasks` |
| GET, PATCH, DELETE | `/api/v1/projects/{project_id}/tasks/{task_id}` |
| GET, POST | `/api/v1/projects/{project_id}/experiments` |
| GET, PATCH, DELETE | `/api/v1/projects/{project_id}/experiments/{experiment_id}` |
| GET, PATCH, DELETE | `/api/v1/experiments/{experiment_id}` (deprecated alias) |

See the [API reference](docs/api.md) for fields, query parameters, errors, and examples.

## Testing and CI/CD

Install development dependencies inside your virtual environment. Use the
[CI guide](docs/ci.md) to set the test environment variables for isolated
database testing, then run:

```text
python -m pip install -r requirements-dev.txt
python -m pytest --cov=app --cov-report=term-missing --cov-report=xml --cov-fail-under=90
ruff check .
ruff format --check .
python -m pip check
python -m compileall -q app scripts migrations tests
python -m pip_audit --strict --progress-spinner off
```

GitHub Actions runs these checks on pushes to `main`, pull requests targeting
`main`, and manual dispatch. CI enforces 90% application coverage and retains
the XML artifact for seven days. Dependabot checks pip and Actions weekly.
At the v1.1.0 release, 238 tests passed with 98.40% application coverage. [Release CI run](https://github.com/AbdulMatinAtifi/researchflow-api/actions/runs/45790897675)

## Project structure

```text
app/
  main.py          FastAPI app and lifespan
  core/           Settings, shared API bounds, logging, and error handlers
  database/       Engine, sessions, declarative base, and UTC type
  models/         Project, Task, and Experiment tables
  routers/        Health, projects, tasks, and experiments
  schemas/        Request and response models, including project summary
  services/       CRUD, ownership checks, and statistics
migrations/       Alembic environment and schema revisions
scripts/          Legacy adoption, seed CLI, and synthetic dataset
tests/            Database, API, seed, and reliability tests
docs/             Architecture, API reference, migrations, CI, and seeding
.github/          CI workflow and Dependabot configuration
```

## Current limitations and roadmap

This is a SQLite-focused backend. Authentication, user management, a
frontend, and ML execution are outside the release scope. PostgreSQL is not
configured or verified for this release. Run the unauthenticated service on
a trusted local network boundary. Possible future work includes authentication
and a supported PostgreSQL profile.

## License and contribution

The repository uses the existing [MIT license](LICENSE).
See [CONTRIBUTING.md](CONTRIBUTING.md) for the development workflow and
[CHANGELOG.md](CHANGELOG.md) for release history.
