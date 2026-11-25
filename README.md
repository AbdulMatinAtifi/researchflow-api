# ResearchFlow API

A modular RESTful API for managing research projects, tasks, and experimental
records, built with Python and FastAPI.

> **Project status:** Parts 1–9 include project, task and experiment APIs, project
> summaries, API error handling, a local demonstration seed command, and CI quality checks.

## Technology stack

- Python 3.12
- FastAPI and Uvicorn
- SQLAlchemy 2.x with SQLite
- Pydantic v2 and pydantic-settings
- Pytest, HTTPX, and pytest-cov
- Ruff for linting and formatting

## Project structure

~~~text
researchflow-api/
├── app/
│   ├── core/          # Settings, logging, and shared exceptions
│   ├── database/      # SQLAlchemy engine, sessions, and base
│   ├── models/        # ORM models
│   ├── routers/       # API routes
│   ├── schemas/       # Pydantic schemas
│   ├── services/      # Business logic
│   └── main.py        # FastAPI application
├── docs/              # Architecture and project documentation
├── scripts/           # Developer scripts
├── tests/             # Automated tests
├── .github/workflows/ # Continuous integration
├── .env.example
├── .gitignore
├── pyproject.toml
├── requirements.txt
└── requirements-dev.txt
~~~

## Local setup (Windows PowerShell)

Run these commands from the cloned researchflow-api directory.

1. Confirm Python 3.12 is installed:

   ~~~powershell
   py -3.12 --version
   ~~~

2. Create and activate a virtual environment:

   ~~~powershell
   py -3.12 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ~~~

   If PowerShell blocks activation, use this for the current terminal only:

   ~~~powershell
   Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
   .\.venv\Scripts\Activate.ps1
   ~~~

3. Install dependencies and create your local environment file:

   ~~~powershell
   python -m pip install --upgrade pip
   pip install -r requirements-dev.txt
   Copy-Item .env.example .env
   ~~~

4. Start the development server:

   ~~~powershell
   uvicorn app.main:app --reload
   ~~~

5. Open the API documentation and health endpoint:

   - Swagger UI: http://127.0.0.1:8000/docs
   - Health: http://127.0.0.1:8000/health

## Running the demonstration database

From the repository root, copy the example settings if you have no local
`.env` yet.

~~~powershell
Copy-Item .env.example .env
~~~

Set `APP_ENV=development` and configure `RESEARCHFLOW_DATABASE_URL` in `.env`
to point to your local development SQLite file. Then use one of the following
commands with your Python 3.12 environment activated.

~~~powershell
python -m scripts.seed_database
python -m scripts.seed_database --dry-run
python -m scripts.seed_database --reset
python -m scripts.seed_database --reset --yes
python -m pytest tests/test_seed_database.py
~~~

Normal seeding creates 3 projects, 9 tasks, and 6 experiments on a clean
database. All records are synthetic demonstration data. Numerical metrics
illustrate the API and are not actual research results. See the
[demonstration data guide](docs/seed_data.md) for reset and safety rules.

## Continuous Integration and Quality Assurance

[![CI](https://github.com/AbdulMatinAtifi/researchflow-api/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/AbdulMatinAtifi/researchflow-api/actions/workflows/ci.yml)

CI runs on Python 3.12 for pushes and pull requests involving `main`, and on
manual dispatch. It enforces at least 90% application coverage, uploads the
XML coverage report, and audits installed dependencies.

Run the same checks locally from the repository root with your virtual
environment activated.

~~~text
python -m pip install -r requirements-dev.txt
python -m pip check
ruff check .
ruff format --check .
python -m compileall -q app scripts tests
python -m pytest --cov=app --cov-report=term-missing --cov-report=xml --cov-fail-under=90
python -m pip_audit --strict --progress-spinner off
~~~

See the [CI guide](docs/ci.md) for test isolation, Dependabot, and troubleshooting.

## Configuration

Application settings use the RESEARCHFLOW_ environment-variable prefix. For local
development, copy .env.example to .env. Never commit your real .env file or local
SQLite database.

| Variable | Default | Purpose |
|---|---|---|
| RESEARCHFLOW_APP_NAME | ResearchFlow API | OpenAPI application title |
| RESEARCHFLOW_APP_VERSION | 0.1.0 | API version |
| RESEARCHFLOW_ENVIRONMENT | development | Deployment environment label |
| RESEARCHFLOW_DEBUG | false | Legacy setting. HTTP tracebacks are disabled |
| APP_ENV | Unset | Explicit development opt-in for database seeding |
| RESEARCHFLOW_TEST_DATABASE_URL | Unset | Optional test database URL used to protect the file from seeding |
| RESEARCHFLOW_DATABASE_URL | sqlite:///./researchflow.db | SQLAlchemy database URL |
| RESEARCHFLOW_LOG_LEVEL | INFO | Application logging level |

## License

This project is licensed under the MIT License. See LICENSE.
