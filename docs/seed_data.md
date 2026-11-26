# Demonstration data

The seed command creates three clearly labelled synthetic research projects,
nine tasks (three per project), and six experiments (two per project). All
numerical metrics are illustrative synthetic values. The command requires no
external datasets or services.

| Project | Status | Focus |
| --- | --- | --- |
| Multimodal Automotive Parts Matching | in_progress | Catalog extraction, OEM normalization, and product similarity |
| REST API Reliability Evaluation | planned | Input validation, transactions, and error handling |
| Accessible Interface Evaluation | completed | Accessibility inspection, evaluation, and reporting |

Every sample title and experiment name begins with `[RESEARCHFLOW DEMO]`.
Parameters show algorithms, random seeds, nested configuration, and arrays.
Metrics are stored under `illustrative_synthetic_values`, and experiment notes
identify the metrics as demonstration values.

## Configure and run

From the repository root on Windows, use `Copy-Item .env.example .env` if you
do not already have a local `.env`. On Linux, use `cp .env.example .env`.
Set `APP_ENV=development` and point `RESEARCHFLOW_DATABASE_URL` at your local
development SQLite file, for example `sqlite:///./researchflow.db`.

The command requires an explicit `APP_ENV=development` and a development
`RESEARCHFLOW_ENVIRONMENT` (the application's default). It refuses missing or
other `APP_ENV` values, in-memory SQLite, network paths, SQLite URI options,
and non-SQLite targets. When `RESEARCHFLOW_TEST_DATABASE_URL` is configured,
the command checks for the same file even if the two URLs use different paths.
The command prints the resolved target before opening a session for seeding.
Run `alembic upgrade head` before seeding a fresh database. Follow the
[migration guide](migrations.md) to adopt an existing unversioned database first.
Every seed mode requires the configured database to be at migration head.

| Command | Effect |
| --- | --- |
| `python -m scripts.seed_database` | Create missing demo records, then report created and skipped counts. |
| `python -m scripts.seed_database --dry-run` | List records that would be created or skipped. Refuses an unmigrated database without creating the file. |
| `python -m scripts.seed_database --reset` | Display the target and prompt for `RESET RESEARCHFLOW DEMO DATA` before replacing eligible demo records. |
| `python -m scripts.seed_database --reset --yes` | Apply the same reset rules without the prompt. |

`--yes` requires `--reset`. Use dry run separately from reset. Run the isolated
seed tests with `python -m pytest tests/test_seed_database.py`.

## How reruns and resets work

Normal seeding looks up a project by its exact demo title, a task by its
project ID and exact demo title, and an experiment by its task ID and exact
demo name. It creates missing rows and preserves existing values. Reserve these
exact names for the demonstration dataset. If a key matches multiple records,
the command stops and rolls back any changes.

Reset deletes matching experiments first. It then deletes a matching task only
if no experiments remain, and a matching project only if no tasks remain.
Unrelated descendants and the demo parents that contain them are preserved.
Preserved parents retain their current values, and the command reports them.
Eligible demo records are recreated with the predefined values in the same
transaction. A failed reset rolls back both deletion and recreation.

A clean database ends up with 3 projects, 9 tasks, and 6 experiments. Running
normal seeding a second time reports all 18 demonstration records as skipped.
Existing user records can increase the total number of rows in your database.
