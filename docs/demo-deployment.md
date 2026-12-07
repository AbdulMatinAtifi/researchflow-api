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

## Deploy after approval

1. In your Render account, connect only this repository. It can remain private.
2. Use the reviewed demo branch and its `render.yaml`. Review the proposed
   Free web service and current charges before applying the Blueprint.
3. Leave automatic deployments off. Use the provided start command and
   `/ready` health check. Supply no credentials or real data.
4. Test the assigned HTTPS URL. Verify reads, the OpenAPI schema, and rejection
   of POST, PATCH, and DELETE before sharing it. Restart once and verify the
   synthetic records reappear.

The free instance sleeps when idle and discards its local filesystem when it
restarts. The launcher recreates the synthetic database, so the demo needs no
external database or disk. See [Render's Free limits](https://render.com/docs/free)
and [pricing](https://render.com/pricing) before enabling the service.
