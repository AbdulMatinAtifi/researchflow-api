"""Verify a legacy ResearchFlow SQLite database and optionally adopt it."""

import argparse
import os
import re
import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from alembic import command
from alembic.script import ScriptDirectory
from alembic.util import CommandError
from pydantic import ValidationError
from sqlalchemy import inspect
from sqlalchemy.engine import Connection, Engine, make_url
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.pool import NullPool

from app.core.config import get_settings
from app.database.migrations import (
    BASELINE_REVISION,
    MigrationStateError,
    current_revisions,
    expected_heads,
    migration_config,
)
from app.database.sqlite_target import SQLiteTargetError, sqlite_file_path

DatabaseState = Literal["empty", "legacy", "current", "older"]

CONFIRMATION = "ADOPT RESEARCHFLOW DATABASE"
_SQL_TOKEN = re.compile(r"""'(?:''|[^'])*'|"(?:""|[^"])*"|\w+|[^\s]""")


class AdoptionError(Exception):
    """A safe, actionable reason to refuse adoption."""


def schema_objects(connection: Connection) -> dict[tuple[str, str], tuple[str, ...]]:
    """Capture SQLite DDL, including details omitted by SQLAlchemy reflection."""
    objects = connection.exec_driver_sql(
        "SELECT type, name, sql FROM sqlite_schema "
        "WHERE name NOT GLOB 'sqlite_*' AND tbl_name != 'alembic_version'"
    )
    return {
        (kind, name): tuple(
            token if token.startswith("'") else token.lower()
            for token in _SQL_TOKEN.findall(sql or "")
        )
        for kind, name, sql in objects
    }


def baseline_schema() -> dict[tuple[str, str], tuple[str, ...]]:
    """Build the reference schema from the frozen revision in memory."""
    from app.database.session import build_engine

    engine = build_engine("sqlite:///:memory:")
    try:
        with engine.begin() as connection:
            config = migration_config()
            config.attributes["connection"] = connection
            command.upgrade(config, BASELINE_REVISION)
            return schema_objects(connection)
    finally:
        engine.dispose()


def classify_database(connection: Connection) -> DatabaseState:
    revisions = current_revisions(connection)
    if revisions:
        heads = expected_heads()
        if len(revisions) == len(heads) and set(revisions) == heads:
            return "current"
        scripts = ScriptDirectory.from_config(migration_config())
        known = {revision.revision for revision in scripts.walk_revisions()}
        if len(revisions) == 1 and revisions[0] in known:
            return "older"
        raise AdoptionError("Unknown or inconsistent migration revision.")
    actual = schema_objects(connection)
    version_table = inspect(connection).has_table("alembic_version")
    if not actual:
        return "empty"
    if version_table:
        raise AdoptionError("Application tables exist but no migration is recorded.")

    expected = baseline_schema()
    differences = [
        f"{label} {kind} {name!r}"
        for label, keys in (
            ("missing", expected.keys() - actual.keys()),
            ("unexpected", actual.keys() - expected.keys()),
            (
                "changed definition for",
                {
                    key
                    for key in expected.keys() & actual.keys()
                    if expected[key] != actual[key]
                },
            ),
        )
        for kind, name in sorted(keys)
    ]
    if differences:
        raise AdoptionError(
            "Schema differs from the baseline: " + "; ".join(differences)
        )
    if connection.exec_driver_sql("PRAGMA foreign_key_check").first() is not None:
        raise AdoptionError(
            "Foreign-key violations found. Repair them before adoption."
        )
    return "legacy"


def sqlite_connection(target: Path, mode: str) -> sqlite3.Connection:
    return sqlite3.connect(f"{target.as_uri()}?mode={mode}", uri=True, timeout=0)


def target_engine(target: Path, mode: Literal["ro", "rw"]) -> Engine:
    from app.database.session import build_engine

    return build_engine(
        "sqlite://",
        creator=lambda: sqlite_connection(target, mode),
        poolclass=NullPool,
    )


def inspect_target(target: Path) -> DatabaseState:
    """Classify the target through a read-only SQLite connection."""
    if not target.exists():
        return "empty"
    engine = target_engine(target, "ro")
    try:
        with engine.connect() as connection:
            connection.exec_driver_sql("BEGIN")
            return classify_database(connection)
    finally:
        engine.dispose()


def create_verified_backup(target: Path) -> Path:
    """Use SQLite's snapshot API, including committed WAL content."""
    timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    backup = target.with_name(f"{target.name}.backup-{timestamp}.sqlite3")
    # Reserve the filename exclusively, with private permissions on POSIX.
    os.close(os.open(backup, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
    try:
        with (
            closing(sqlite_connection(target, "ro")) as source,
            closing(sqlite_connection(backup, "rw")) as destination,
        ):
            source.backup(destination)
        with closing(sqlite_connection(backup, "ro")) as destination:
            if destination.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise AdoptionError("Backup integrity check failed.")
            if destination.execute("PRAGMA foreign_key_check").fetchone() is not None:
                raise AdoptionError("Backup foreign-key check failed.")
    except (OSError, sqlite3.Error, AdoptionError):
        backup.unlink(missing_ok=True)
        raise
    return backup


def adopt_target(target: Path) -> Path | None:
    """Reverify under a writer lock, back up the database, and stamp atomically."""
    engine = target_engine(target, "rw")
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql("BEGIN IMMEDIATE")
            state = classify_database(connection)
            if state == "current":
                return None
            if state != "legacy":
                raise AdoptionError(
                    "The target is no longer an adoptable legacy database."
                )
            backup = create_verified_backup(target)
            print(f"Verified backup: {backup}", flush=True)
            config = migration_config()
            config.attributes["connection"] = connection
            command.stamp(config, BASELINE_REVISION)
            if current_revisions(connection) != (BASELINE_REVISION,):
                raise AdoptionError("Could not verify the baseline stamp.")
            return backup
    finally:
        engine.dispose()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--adopt", action="store_true", help="Back up and stamp after confirmation."
    )
    args = parser.parse_args(argv)
    try:
        target = sqlite_file_path(make_url(get_settings().database_url))
        print(f"Database target: {target}", flush=True)
        state = inspect_target(target)
        if state == "empty":
            print("Fresh database. Run alembic upgrade head.")
        elif state == "current":
            print("Database is already at migration head.")
        elif state == "older":
            print("Back up the versioned database, then run alembic upgrade head.")
        elif not args.adopt:
            print(
                "Legacy schema verified. Rerun with --adopt to back it up and stamp it."
            )
        else:
            print(
                "Stop the application and all other database writers before continuing."
            )
            if (
                input(f"Type {CONFIRMATION} to confirm they are stopped: ")
                != CONFIRMATION
            ):
                print("Adoption cancelled. No changes were made.")
                return 1
            if adopt_target(target) is not None:
                print(f"Adopted baseline {BASELINE_REVISION}.")
            else:
                print("Database is already at migration head.")
    except (EOFError, KeyboardInterrupt):
        print("Adoption interrupted.")
        return 1
    except (AdoptionError, SQLiteTargetError) as exc:
        print(f"Adoption refused: {exc}")
        return 1
    except (
        OSError,
        sqlite3.Error,
        SQLAlchemyError,
        CommandError,
        MigrationStateError,
        ValidationError,
    ):
        print(
            "Adoption failed. Check the database, writer locks, and backup permissions."
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
