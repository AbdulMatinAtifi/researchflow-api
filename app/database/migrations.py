"""Read Alembic migration state without changing the database."""

from functools import lru_cache
from pathlib import Path

from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy.engine import Connection

BASELINE_REVISION = "0001_initial_schema"
ROOT = Path(__file__).resolve().parents[2]


class MigrationStateError(Exception):
    """Migration metadata is unavailable or the database is not at head."""


def migration_config() -> Config:
    return Config(str(ROOT / "alembic.ini"))


@lru_cache(maxsize=1)
def expected_heads() -> frozenset[str]:
    try:
        heads = frozenset(ScriptDirectory.from_config(migration_config()).get_heads())
    except Exception:
        raise MigrationStateError(
            "Could not read installed migration metadata."
        ) from None
    if not heads:
        raise MigrationStateError("No installed migration heads.")
    return heads


def current_revisions(connection: Connection) -> tuple[str, ...]:
    return MigrationContext.configure(connection).get_current_heads()


def require_current_schema(connection: Connection) -> None:
    """Require the exact installed head set without duplicate revision rows."""
    revisions = current_revisions(connection)
    heads = expected_heads()
    if len(revisions) != len(heads) or frozenset(revisions) != heads:
        raise MigrationStateError("Database is not at the installed migration head.")
