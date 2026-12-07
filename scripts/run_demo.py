"""Start an isolated, synthetic ResearchFlow API in read-only mode."""

import argparse
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import uvicorn


def prepare_database(path: Path) -> str:
    """Initialize a fresh SQLite file and return its read-only SQLAlchemy URL."""
    if path.exists():
        raise FileExistsError("The demonstration database must be new.")
    env = {
        **os.environ,
        "APP_ENV": "development",
        "RESEARCHFLOW_ENVIRONMENT": "development",
        "RESEARCHFLOW_DATABASE_URL": f"sqlite:///{path.resolve().as_posix()}",
        "RESEARCHFLOW_TEST_DATABASE_URL": "",
    }
    for args in (("alembic", "upgrade", "head"), ("scripts.seed_database",)):
        subprocess.run([sys.executable, "-m", *args], env=env, check=True)
    return f"sqlite:///{path.resolve().as_uri()}?mode=ro&uri=true"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=os.getenv("PORT", "8000"))
    args = parser.parse_args()

    with TemporaryDirectory(prefix="researchflow-demo-") as directory:
        os.environ["RESEARCHFLOW_DATABASE_URL"] = prepare_database(
            Path(directory) / "demo.sqlite3"
        )
        uvicorn.run("app.demo:app", host=args.host, port=args.port)


if __name__ == "__main__":
    main()
