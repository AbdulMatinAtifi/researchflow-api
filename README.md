# ResearchFlow API

ResearchFlow is a FastAPI REST API for organizing research projects, tracking
tasks, and recording experiment methods, parameters, and metrics. Project
summaries give researchers a quick view of progress across tasks and
experiments.

[![CI](https://github.com/AbdulMatinAtifi/researchflow-api/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/AbdulMatinAtifi/researchflow-api/actions/workflows/ci.yml)
[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB)](https://www.python.org/downloads/)
[![MIT license](https://img.shields.io/badge/License-MIT-green)](LICENSE)
[![Latest stable release v1.1.0](https://img.shields.io/badge/Release-v1.1.0-blue)](https://github.com/AbdulMatinAtifi/researchflow-api/releases/latest)

**Verified v1.1.0 baseline:** 238 tests passed with 98.40% application coverage.
The release has 18 current API operations and three deprecated experiment
aliases. [Release verification](https://github.com/AbdulMatinAtifi/researchflow-api/actions/runs/45790897675)

<a id="installation-and-startup"></a>

[Try the live read-only demo](https://researchflow-readonly-demo-production.up.railway.app/docs) with synthetic research data.

## Quick start

Clone the repository and create a Python 3.12 virtual environment.

```sh
git clone https://github.com/AbdulMatinAtifi/researchflow-api.git
cd researchflow-api
python -m venv .venv
```

On Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
Copy-Item .env.example .env
```

On Linux or macOS:

```sh
source .venv/bin/activate
cp .env.example .env
```

Use the example configuration for a new local SQLite database. Install, migrate,
seed the synthetic demo, and start the API:

```sh
python -m pip install -r requirements.txt
alembic upgrade head
python -m scripts.seed_database
python -m uvicorn app.main:app --reload
```

Open [Swagger UI](http://127.0.0.1:8000/docs). For an existing unversioned
database, follow the [migration and backup guide](docs/migrations.md) before
running an upgrade. Seeding is optional. The [seed guide](docs/seed_data.md)
covers configuration, preview, and reset.

## API examples

Use the project ID returned by the first request. These examples assume the
first project in a freshly seeded database has ID `1`.

```sh
curl http://127.0.0.1:8000/api/v1/projects
curl http://127.0.0.1:8000/api/v1/projects/1/summary
curl http://127.0.0.1:8000/api/v1/projects/1/experiments
curl http://127.0.0.1:8000/health
curl http://127.0.0.1:8000/ready
```

Use `curl.exe` on Windows if PowerShell aliases `curl`. See the
[API reference](docs/api.md) for CRUD examples, filters, pagination, and errors.
The [OpenAPI document](http://127.0.0.1:8000/openapi.json) is generated at runtime.

## Screenshots

Captured from a local v1.1.0 instance using synthetic records and illustrative
metrics.

[![Swagger UI showing the locally running ResearchFlow API](docs/images/swagger-overview.png)](docs/images/swagger-overview.png)

| API response | Screenshot |
| --- | --- |
| Project summary with task and experiment counts | [View project summary](docs/images/project-summary.png) |
| Experiment parameters and illustrative metrics | [View experiment JSON](docs/images/experiment-json.png) |
| Process liveness | [View health response](docs/images/health.png) |
| Database and migration readiness | [View readiness response](docs/images/readiness.png) |

## Architecture

```mermaid
flowchart LR
    Client["API client or Swagger UI"] --> HTTP["FastAPI routers and Pydantic schemas"]
    HTTP --> Services["CRUD, ownership rules, and summary queries"]
    Services --> ORM["SQLAlchemy sessions and models"]
    ORM --> DB[("SQLite")]
    Alembic["Alembic CLI"] --> DB
```

```mermaid
erDiagram
    PROJECT ||--o{ TASK : contains
    TASK ||--o{ EXPERIMENT : contains
```

The API uses FastAPI, Pydantic, SQLAlchemy, SQLite, and Alembic. See the
[architecture guide](docs/architecture.md) for keys, cascading deletion, and
the request lifecycle. Windows and Ubuntu CI exercise migrations, adoption,
backup restoration, and the API. See the [CI guide](docs/ci.md) for the
pipeline and local quality checks.

## Limitations and future improvements

The shipped API is SQLite-focused and designed for trusted local use. It
records experiment inputs and results. It does not run experiments or provide
user accounts or a frontend.

Future work includes authentication and authorization, PostgreSQL support,
Docker containerization, advanced search and filtering, and a frontend
dashboard.

## License and contributions

[MIT license](LICENSE) · [Contributing](CONTRIBUTING.md) · [Changelog](CHANGELOG.md)
