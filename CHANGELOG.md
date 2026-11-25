# Changelog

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
