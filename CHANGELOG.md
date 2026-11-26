# Changelog

## Unreleased

- Initialize SQLite with Alembic before starting the application or seeding.
  Existing databases can verify their schema and adopt the baseline with a backup.
- Readiness now requires the database revision to match the installed Alembic head.

- Added `GET /ready`, which checks the database with a trivial query and returns
  `503` with a generic body when it fails. `/health` remains liveness only.
- Added project-scoped experiment item routes:
  `GET`, `PATCH`, and `DELETE /api/v1/projects/{project_id}/experiments/{experiment_id}`.
  An experiment requested under the wrong project returns `404`.
- Deprecated the unscoped `/api/v1/experiments/{experiment_id}` routes. They keep
  working unchanged and are removed only in the next major API version.

## v1.0.1 — 2026-11-26

- Project creation rejects unknown fields. Clients must remove extra keys.
- Experiment JSON objects have UTF-8 size and nesting limits. Write requests over 512 KiB return 413.
- Removed the inactive debug setting. Existing environment entries are ignored.
- Run Python 3.12 checks on Ubuntu and Windows.

## v1.0.0

- FastAPI foundation with environment-based settings, health reporting, Swagger UI, and OpenAPI.
- SQLAlchemy 2.x sessions, SQLite foreign-key enforcement, UTC timestamps, and cascading deletes.
- Project, task, and experiment CRUD with filters, pagination, and JSON experiment fields.
- Project summaries with database-driven status counts, priority counts, and completion percentages.
- Input validation, sanitized error responses, explicit rollback, and server-side logging.
- Development-only synthetic data seeding with dry run and a guarded, transactional reset.
- Python 3.12 CI with Ruff, compilation, dependency checks, vulnerability auditing, coverage enforcement, and Dependabot.
- Installation, architecture, API, seeding, CI, and contribution documentation.

See the [installation guide](README.md#installation-and-startup),
[API reference](docs/api.md), and [architecture guide](docs/architecture.md).

The release is SQLite-focused and intended for a trusted local environment.
Authentication, user management, a frontend, ML execution, and a supported
PostgreSQL profile are outside the current scope. Seeded metrics are illustrative.
