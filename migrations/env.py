"""Run SQLite migrations using the application database configuration."""

from alembic import context
from alembic.util import CommandError
from sqlalchemy.engine import Connection, make_url
from sqlalchemy.exc import SQLAlchemyError

import app.models  # noqa: F401 - register metadata for autogeneration
from app.core.config import get_settings
from app.database.base import Base
from app.database.sqlite_target import sqlite_file_path
from app.database.types import UTCDateTime


def render_item(kind, item, autogen_context):
    """Render the SQLite storage type without importing mutable application code."""
    if kind == "type" and isinstance(item, UTCDateTime):
        return "sa.DateTime()"
    return False


def configured_url() -> str:
    database_url = get_settings().database_url
    try:
        sqlite_file_path(make_url(database_url))
    except (OSError, ValueError, SQLAlchemyError):
        raise CommandError(
            "Migrations require a plain local SQLite file URL."
        ) from None
    return database_url


def run_online(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=Base.metadata,
        render_as_batch=True,
        compare_server_default=True,
        render_item=render_item,
        transactional_ddl=True,
    )
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    context.configure(
        url=configured_url(),
        target_metadata=Base.metadata,
        literal_binds=True,
        render_as_batch=True,
        transactional_ddl=True,
    )
    with context.begin_transaction():
        context.run_migrations()
else:
    connection = context.config.attributes.get("connection")
    if connection is not None:
        run_online(connection)
    else:
        url = configured_url()
        from app.database.session import build_engine

        engine = build_engine(url)
        try:
            with engine.begin() as connection:
                # The SQLite driver does not implicitly begin on DDL.
                connection.exec_driver_sql("BEGIN IMMEDIATE")
                run_online(connection)
        finally:
            engine.dispose()
