# Changelog

## v1.1.0 — 2026-11-26

### Added

- Project-scoped GET, PATCH, and DELETE routes for experiment items. Requests
  under the wrong project return 404. The original routes remain available as
  deprecated aliases and will be removed only in a major API version.
- Database readiness endpoint and SQLite migrations with Alembic 1.20.1.
- Verified legacy schema adoption with a SQLite backup and an explicit baseline
  stamp. Migration tests cover schema equivalence, adoption, and backup restore.
- Migration and recovery instructions for Windows and Linux. Migration
  integration tests run in both Python 3.12 CI jobs.

### Changed

- SQLite initialization and upgrades are explicit operations. FastAPI startup
  no longer creates tables. All seed modes require a database at migration head.
- `/ready` requires database connectivity and the installed migration revision.
  `/health` remains independent of the database.
- Cumulative changes since v1.0.0 include Windows and Ubuntu CI, stricter
  validation for unknown project creation fields, experiment JSON limits, and
  a request body size limit. See v1.0.1 below for the original changes.

### Upgrade

For a fresh SQLite database, run `alembic upgrade head` before starting the API
or seeding. For an existing unversioned database, stop all writers, run
`python -m scripts.adopt_database` to verify the schema, then run it with
`--adopt` to confirm the target, create a verified backup, and stamp the
baseline. Run `alembic upgrade head` and `alembic current --check-heads`,
then start the API and confirm `/ready` returns 200.

Existing CRUD routes and response contracts are preserved in v1.1.0.
The database initialization workflow has changed. See the
[migration guide](docs/migrations.md) and [API reference](docs/api.md).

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
