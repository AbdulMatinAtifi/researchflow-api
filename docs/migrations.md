# SQLite migrations

Alembic owns the schema. Run it explicitly from the repository root before
starting the application or seeding data. The commands read the same
`RESEARCHFLOW_DATABASE_URL` as the application. Stop the application and other
writers before upgrading an existing database.

```mermaid
flowchart TD
    A["Stop writers and identify the database"] --> B["Run read-only adoption verifier"]
    B -->|Empty or missing file| G["alembic upgrade head"]
    B -->|Matching unversioned schema| C["Confirm adoption"]
    C --> D["Verify schema again under writer lock"]
    D --> E["Create and verify SQLite backup"]
    E --> F["Stamp the baseline in the locked transaction"]
    F --> G
    B -->|Known migrated revision| H["Back up before applying upgrades"]
    H --> G
    B -->|Schema mismatch or unknown revision| I["Stop and investigate"]
    G --> J["Check migration head and GET /ready"]
```

## Fresh installation

These examples assume a fresh checkout and a new SQLite database. If the
configured file already contains ResearchFlow data, follow the adoption steps
below. Preserve an existing `.env` instead of copying over it.

### Windows PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
alembic upgrade head
alembic current --check-heads
python -m scripts.seed_database
uvicorn app.main:app --reload
```

### Linux

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
alembic upgrade head
alembic current --check-heads
python -m scripts.seed_database
uvicorn app.main:app --reload
```

Seeding is optional. It requires `APP_ENV=development` and a development
application environment. The example sets both and points at
`sqlite:///./researchflow.db`. Start Uvicorn only after migration. Expect
`GET /health` and `GET /ready` to return 200.

## Adopt an existing unversioned database

1. Shut down Uvicorn and all other database writers. Keep them stopped for
   verification, adoption, and any subsequent migrations.
2. Check that `RESEARCHFLOW_DATABASE_URL` points at the intended local SQLite
   file. Run `python -m scripts.adopt_database` to display its resolved path
   and classify it. Verification opens the file read-only.
3. If the utility reports a verified legacy schema, run
   `python -m scripts.adopt_database --adopt`. Check the path and type
   `ADOPT RESEARCHFLOW DATABASE` to confirm that all writers are stopped.
4. The command rechecks the schema with a SQLite writer lock held, uses
   SQLite's backup API to include committed WAL data, and verifies backup
   integrity and foreign keys. It prints the unique backup path next to the
   target. Keep that backup separate from the live file.
5. The utility stamps the verified baseline `0001_initial_schema` in the
   same locked transaction. Your application rows and identifiers stay intact.
   Run `alembic upgrade head`, then `alembic current --check-heads`.
6. Restart the app and confirm that `GET /ready` returns 200.

A missing or empty database can go straight to `alembic upgrade head`. A
database at the current revision needs no adoption. For an already versioned
older database, make and verify a backup before running `alembic upgrade head`.
An unknown revision, extra schema object, changed table or index definition,
or foreign-key violation blocks legacy adoption. Keep the original data and
investigate the diagnostic before doing anything that changes the schema.
The comparison is deliberately conservative for custom SQLite definitions.
Use the verifier and adoption command for legacy databases instead of stamping
a revision by hand.

### Verify or restore a backup

Before using a backup for recovery, restore it to a **new path** and verify the
copy. Replace the example names with the backup path printed by the command
and an unused destination name. The following works in PowerShell and Linux.

~~~text
python -c "import sqlite3, sys; from pathlib import Path; from contextlib import closing, ExitStack; stack = ExitStack(); source = stack.enter_context(closing(sqlite3.connect(Path(sys.argv[1]).resolve().as_uri() + '?mode=ro', uri=True))); Path(sys.argv[2]).touch(exist_ok=False); target = stack.enter_context(closing(sqlite3.connect(sys.argv[2]))); source.backup(target); print(target.execute('PRAGMA integrity_check').fetchone()); stack.close()" researchflow.db.backup-TIMESTAMP.sqlite3 restored.sqlite3
~~~

Expect `('ok',)`. Point a separate local configuration at the restored file
and verify the rows before using it. A pre-adoption backup is itself
unversioned, so adopt the restored file before using it with this application.
Keep the original database and its backup until the recovery is verified.

## Develop migrations

1. Use a disposable SQLite file and run `alembic upgrade head`.
2. Change the models, then run
   `alembic revision --autogenerate -m "describe the schema change"`.
3. Review the revision manually, especially SQLite batch operations, CHECK
   constraints, foreign keys, indexes, and data transformations. If an
   operation rebuilds a referenced table, explicitly plan for its foreign keys
   and test it with populated data.
4. Run `alembic upgrade head`, `alembic current --check-heads`,
   `alembic heads`, and `alembic check`. The latter detects differences
   covered by autogeneration. Tests also compare the raw SQLite baseline and
   exercise constraints.
5. Use disposable data to test downgrade and re-upgrade. **Downgrading to
   `base` drops all three application tables and their records.** Make and
   verify a backup before considering a destructive downgrade on real data.

`/health` reports process liveness. `/ready` requires connectivity and the
exact installed Alembic head set. It returns a generic 503 for unavailable,
uninitialized, or incompatible databases. It does not perform a comprehensive
schema audit. Neither endpoint applies migrations.
