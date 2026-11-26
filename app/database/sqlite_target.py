"""Validate plain local SQLite URLs for database maintenance commands."""

from pathlib import Path

from sqlalchemy.engine import URL


class SQLiteTargetError(ValueError):
    """A database URL does not identify a supported local file."""


def sqlite_file_path(url: URL) -> Path:
    if url.drivername not in ("sqlite", "sqlite+pysqlite"):
        raise SQLiteTargetError("Use a local SQLite database.")
    name = url.database
    if not name or name == ":memory:":
        raise SQLiteTargetError("Use a file-backed SQLite database.")
    if (
        url.host is not None
        or url.username is not None
        or url.password is not None
        or url.port is not None
        or url.query
        or name.lower().startswith("file:")
        or name.startswith(("//", "\\\\"))
    ):
        raise SQLiteTargetError(
            "Use a plain local SQLite file URL without URI options."
        )
    target = Path(name).resolve()
    if str(target).startswith(("//", "\\\\")):
        raise SQLiteTargetError("Use a plain local SQLite file URL.")
    if target.exists() and not target.is_file():
        raise SQLiteTargetError("The SQLite target must be a regular file.")
    return target
