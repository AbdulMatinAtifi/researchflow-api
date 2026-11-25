"""SQLAlchemy engine construction and synchronous session management."""

from collections.abc import Generator
from sqlite3 import Connection
from typing import Any

from sqlalchemy import create_engine, event
from sqlalchemy.engine import URL, Engine, make_url
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings


def _enable_sqlite_foreign_keys(
    dbapi_connection: Connection,
    connection_record: Any,
) -> None:
    """Enable SQLite foreign-key enforcement on each new DBAPI connection."""
    cursor = dbapi_connection.cursor()
    try:
        cursor.execute("PRAGMA foreign_keys=ON")
    finally:
        cursor.close()


def build_engine(
    database_url: str | URL | None = None,
    **engine_options: Any,
) -> Engine:
    """Build an engine using shared project defaults and SQLite safeguards."""
    resolved_url = database_url or get_settings().database_url
    options = dict(engine_options)
    options.setdefault("pool_pre_ping", True)

    if make_url(resolved_url).get_backend_name() == "sqlite":
        connect_args = dict(options.pop("connect_args", {}))
        connect_args.setdefault("check_same_thread", False)
        options["connect_args"] = connect_args

        database_engine = create_engine(resolved_url, **options)
        event.listen(database_engine, "connect", _enable_sqlite_foreign_keys)
        return database_engine

    return create_engine(resolved_url, **options)


def build_session_factory(
    bind: Engine,
    *,
    session_class: type[Session] = Session,
) -> sessionmaker[Session]:
    """Create a synchronous session factory with consistent transaction defaults."""
    return sessionmaker(
        bind=bind,
        class_=session_class,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )


engine = build_engine()
SessionLocal = build_session_factory(engine)


def commit_or_rollback(database: Session) -> None:
    """Commit pending changes or roll back a failed transaction."""
    try:
        database.commit()
    except SQLAlchemyError:
        database.rollback()
        raise


def get_db() -> Generator[Session, None, None]:
    """Yield a session, roll back failures, and always release its resources."""
    database = SessionLocal()
    try:
        yield database
    except BaseException:
        database.rollback()
        raise
    finally:
        database.close()
