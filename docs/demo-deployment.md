# Read-only portfolio demo

The demo creates a new temporary SQLite database on each launch, applies Alembic
migrations, and loads only the repository's synthetic demo records. It then
serves the API through a SQLite connection opened in read-only mode. The demo
registers only read operations, so Swagger and OpenAPI expose no write
operations. Normal local startup through `app.main:app` still supports CRUD.

## Rehearse locally

Install `requirements.txt` in a Python 3.12 virtual environment and run:

```sh
python -m scripts.run_demo
```

Open `http://127.0.0.1:8000/docs`. Check `/health`, `/ready`,
`/openapi.json`, and the project, task, experiment, and summary GET operations.
Sending POST, PATCH, or DELETE to a corresponding read-only path returns 405.
The launcher owns the temporary database. It needs no configured database URL.

## Deploy on Render

In Render, authorize access only to `AbdulMatinAtifi/researchflow-api`. The
GitHub repository can remain private even though the demo service is public.
Create a Blueprint from the repository's `main` branch using `render.yaml`,
or create a native Python Web Service with these settings:

| Setting | Value |
| --- | --- |
| Branch and root directory | `main`, repository root |
| Instance | Free |
| Automatic deploys | Off |
| Build command | `python -m pip install -r requirements.txt` |
| Start command | `python -m scripts.run_demo --host 0.0.0.0` |
| Health check path | `/ready` |
| Environment variable | `PYTHON_VERSION=3.12.10` |

Render provides `PORT`, which the launcher reads automatically. Leave
`RESEARCHFLOW_DATABASE_URL`, `RESEARCHFLOW_TEST_DATABASE_URL`, and `APP_ENV`
unset in Render. The launcher selects a new SQLite file and supplies the seed
settings itself. Use the launcher as the start command so the service starts
with the synthetic, read-only database.

Before sharing the assigned HTTPS address, verify that `/docs`, `/health`,
`/ready`, and the project, task, experiment, and summary reads return 200.
Inspect `/openapi.json` for GET-only operations. Send POST to
`/api/v1/projects` and PATCH and DELETE to `/api/v1/projects/1`, and confirm
all three return 405. Restart the service and confirm the synthetic records
reappear.

The free instance sleeps when idle and discards its local filesystem when it
restarts. The launcher recreates the synthetic database, so the demo needs no
external database or disk. See [Render's Free limits](https://render.com/docs/free)
and [pricing](https://render.com/pricing) before enabling the service.
