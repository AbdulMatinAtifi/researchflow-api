# ResearchFlow API

A modular RESTful API for managing research projects, tasks, and experimental
records, built with Python and FastAPI.

> **Project status:** Part 1 — initial application foundation. The current release
> includes configuration, database wiring, a health endpoint, tests, and CI. Project,
> task, and experiment functionality has not been implemented yet.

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
│   ├── models/        # ORM models (future phase)
│   ├── routers/       # API routes (health endpoint initially)
│   ├── schemas/       # Pydantic schemas
│   ├── services/      # Business logic (future phase)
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

## Quality checks

Run from the project root with the virtual environment activated:

~~~powershell
ruff check .
ruff format --check .
pytest
~~~

## Configuration

Application settings use the RESEARCHFLOW_ environment-variable prefix. For local
development, copy .env.example to .env. Never commit your real .env file or local
SQLite database.

| Variable | Default | Purpose |
|---|---|---|
| RESEARCHFLOW_APP_NAME | ResearchFlow API | OpenAPI application title |
| RESEARCHFLOW_APP_VERSION | 0.1.0 | API version |
| RESEARCHFLOW_ENVIRONMENT | development | Deployment environment label |
| RESEARCHFLOW_DEBUG | false | FastAPI debug mode |
| RESEARCHFLOW_DATABASE_URL | sqlite:///./researchflow.db | SQLAlchemy database URL |
| RESEARCHFLOW_LOG_LEVEL | INFO | Application logging level |

## Scope and next steps

Part 1 deliberately stops at the application foundation. Database tables, migrations,
user authentication, research projects, tasks, experiment records, and CRUD endpoints
will be designed and implemented in later approved phases.

## License

This project is licensed under the MIT License. See LICENSE.
