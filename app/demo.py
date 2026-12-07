"""Read-only ASGI entry point for the synthetic portfolio demo."""

from fastapi import FastAPI
from sqlalchemy.engine import make_url

from app.core.config import get_settings


def create_demo_app() -> FastAPI:
    """Require a read-only SQLite connection before exposing the demo."""
    url = make_url(get_settings().database_url)
    if (
        url.drivername != "sqlite"
        or not (url.database or "").startswith("file:")
        or url.query != {"mode": "ro", "uri": "true"}
    ):
        raise RuntimeError("Use python -m scripts.run_demo to start the demo.")

    from app.main import create_app

    return create_app(read_only=True)


app = create_demo_app()
