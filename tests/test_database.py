"""Isolated tests for SQLAlchemy engine, sessions, and UTC timestamps."""

import time
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import pytest
from pydantic import BaseModel
from sqlalchemy import ForeignKey, Integer, String, inspect, select, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError, StatementError
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from app.database.base import TimestampMixin
from app.database.session import build_engine, build_session_factory
from app.database.types import UTCDateTime


class FixtureBase(DeclarativeBase):
    """Metadata reserved for synthetic test tables."""


class DatabaseRecord(TimestampMixin, FixtureBase):
    """Temporary mapped record used only by database tests."""

    __tablename__ = "test_database_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    optional_at: Mapped[datetime | None] = mapped_column(
        UTCDateTime(),
        nullable=True,
    )


class ForeignKeyParent(FixtureBase):
    """Temporary parent table for SQLite foreign-key tests."""

    __tablename__ = "test_fk_parents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)


class ForeignKeyChild(FixtureBase):
    """Temporary child table for SQLite foreign-key tests."""

    __tablename__ = "test_fk_children"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    parent_id: Mapped[int] = mapped_column(
        ForeignKey("test_fk_parents.id"),
        nullable=False,
    )


class TimestampPayload(BaseModel):
    """Pydantic representation used to verify ISO 8601 UTC serialization."""

    timestamp: datetime


def create_test_tables(database_engine: Engine) -> None:
    """Create only the temporary tables declared in this test module."""
    FixtureBase.metadata.create_all(database_engine)


def test_sqlite_engine_is_created_with_expected_configuration(
    database_engine: Engine,
) -> None:
    assert database_engine.dialect.name == "sqlite"
    assert database_engine.url.database is not None

    with database_engine.connect() as connection:
        assert connection.execute(text("SELECT 1")).scalar_one() == 1
        assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1


def test_sqlite_foreign_keys_are_enabled_on_every_engine(tmp_path: Path) -> None:
    first_engine = build_engine(f"sqlite:///{tmp_path / 'first.db'}")
    second_engine = build_engine(f"sqlite:///{tmp_path / 'second.db'}")

    try:
        for current_engine in (first_engine, second_engine):
            with current_engine.connect() as connection:
                assert (
                    connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
                )
    finally:
        first_engine.dispose()
        second_engine.dispose()


def test_test_engines_are_isolated(
    database_engine: Engine,
    tmp_path: Path,
) -> None:
    second_engine = build_engine(f"sqlite:///{tmp_path / 'separate.db'}")

    try:
        create_test_tables(database_engine)

        assert inspect(database_engine).has_table("test_database_records")
        assert not inspect(second_engine).has_table("test_database_records")
        assert Path(database_engine.url.database).parent == tmp_path
    finally:
        second_engine.dispose()


def test_sqlite_rejects_a_foreign_key_violation(database_engine: Engine) -> None:
    create_test_tables(database_engine)

    with pytest.raises(IntegrityError):
        with database_engine.begin() as connection:
            connection.execute(
                ForeignKeyChild.__table__.insert().values(parent_id=9999)
            )


def test_session_factory_creates_working_sessions(database_engine: Engine) -> None:
    factory = build_session_factory(database_engine)

    assert factory.kw["autoflush"] is False
    assert factory.kw["autocommit"] is False
    assert factory.kw["expire_on_commit"] is False

    with factory() as database:
        assert database.execute(text("SELECT 1")).scalar_one() == 1


def test_database_dependency_yields_and_closes_session(
    database_engine: Engine,
    database_session_factory: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.database import session as session_module

    create_test_tables(database_engine)

    class TrackingSession(Session):
        closed_by_dependency = False

        def close(self) -> None:
            self.closed_by_dependency = True
            super().close()

    factory = sessionmaker(
        bind=database_engine,
        class_=TrackingSession,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )
    monkeypatch.setattr(session_module, "SessionLocal", factory)

    dependency = session_module.get_db()
    database = next(dependency)

    assert isinstance(database, TrackingSession)
    assert database.execute(text("SELECT 1")).scalar_one() == 1
    database.add(DatabaseRecord(name="must not auto commit"))
    database.flush()

    dependency.close()

    assert database.closed_by_dependency is True
    with database_session_factory() as verification_session:
        remaining = verification_session.scalar(
            select(DatabaseRecord).where(DatabaseRecord.name == "must not auto commit")
        )
        assert remaining is None


def test_database_dependency_rolls_back_exceptions_and_closes_session(
    database_engine: Engine,
    database_session_factory: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.database import session as session_module

    create_test_tables(database_engine)

    class TrackingSession(Session):
        closed_by_dependency = False

        def close(self) -> None:
            self.closed_by_dependency = True
            super().close()

    factory = sessionmaker(
        bind=database_engine,
        class_=TrackingSession,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )
    monkeypatch.setattr(session_module, "SessionLocal", factory)

    dependency = session_module.get_db()
    database = next(dependency)
    database.add(DatabaseRecord(name="must roll back"))
    database.flush()

    with pytest.raises(RuntimeError, match="simulated request failure"):
        dependency.throw(RuntimeError("simulated request failure"))

    assert database.closed_by_dependency is True

    with database_session_factory() as verification_session:
        remaining = verification_session.scalar(
            select(DatabaseRecord).where(DatabaseRecord.name == "must roll back")
        )
        assert remaining is None


def test_utc_datetime_normalizes_aware_values_on_storage_and_retrieval(
    database_engine: Engine,
    database_session_factory: sessionmaker[Session],
) -> None:
    create_test_tables(database_engine)
    local_timezone = timezone(timedelta(hours=5, minutes=30))
    local_datetime = datetime(2025, 3, 4, 12, 30, tzinfo=local_timezone)
    expected_utc = datetime(2025, 3, 4, 7, 0, tzinfo=UTC)

    with database_session_factory() as database:
        record = DatabaseRecord(name="timezone conversion", optional_at=local_datetime)
        database.add(record)
        database.commit()
        record_id = record.id

        with database_engine.connect() as connection:
            stored_value = connection.exec_driver_sql(
                "SELECT optional_at FROM test_database_records WHERE id = ?",
                (record_id,),
            ).scalar_one()
        stored_datetime = datetime.fromisoformat(stored_value)
        assert stored_datetime.tzinfo is None
        assert stored_datetime == expected_utc.replace(tzinfo=None)

        database.expire_all()
        loaded = database.get(DatabaseRecord, record_id)

        assert loaded is not None
        assert loaded.optional_at == expected_utc
        assert loaded.optional_at.tzinfo is UTC


def test_utc_datetime_rejects_naive_values(
    database_engine: Engine,
    database_session_factory: sessionmaker[Session],
) -> None:
    create_test_tables(database_engine)

    with database_session_factory() as database:
        database.add(
            DatabaseRecord(
                name="naive datetime",
                optional_at=datetime(2025, 1, 1, 12, 0),
            )
        )

        with pytest.raises(StatementError, match="timezone-aware"):
            database.flush()

        database.rollback()


def test_utc_datetime_handles_null_values(
    database_engine: Engine,
    database_session_factory: sessionmaker[Session],
) -> None:
    create_test_tables(database_engine)

    with database_session_factory() as database:
        record = DatabaseRecord(name="null datetime", optional_at=None)
        database.add(record)
        database.commit()
        record_id = record.id

        database.expire_all()
        loaded = database.get(DatabaseRecord, record_id)

        assert loaded is not None
        assert loaded.optional_at is None


def test_utc_datetime_serializes_with_explicit_utc_designator(
    database_engine: Engine,
    database_session_factory: sessionmaker[Session],
) -> None:
    create_test_tables(database_engine)
    timestamp = datetime(2025, 5, 6, 7, 8, tzinfo=UTC)

    with database_session_factory() as database:
        record = DatabaseRecord(name="serialization", optional_at=timestamp)
        database.add(record)
        database.commit()
        record_id = record.id

        database.expire_all()
        loaded = database.get(DatabaseRecord, record_id)

        assert loaded is not None
        payload = TimestampPayload(timestamp=loaded.optional_at)
        assert payload.model_dump_json().endswith('Z"}')


def test_timestamp_mixin_generates_and_updates_utc_timestamps(
    database_engine: Engine,
    database_session_factory: sessionmaker[Session],
) -> None:
    create_test_tables(database_engine)

    with database_session_factory() as database:
        record = DatabaseRecord(name="timestamp lifecycle")
        database.add(record)
        database.commit()
        record_id = record.id

        assert record.created_at.tzinfo is UTC
        assert record.updated_at.tzinfo is UTC
        original_created_at = record.created_at
        original_updated_at = record.updated_at

        time.sleep(0.01)
        record.name = "updated timestamp lifecycle"
        database.commit()
        database.expire_all()

        loaded = database.get(DatabaseRecord, record_id)

        assert loaded is not None
        assert loaded.created_at == original_created_at
        assert loaded.updated_at > original_updated_at
        assert loaded.created_at.tzinfo is UTC
        assert loaded.updated_at.tzinfo is UTC


@pytest.mark.anyio
async def test_application_lifespan_disposes_database_engine(
    database_engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app import main as main_module

    disposed = False
    dispose = database_engine.dispose

    def mark_disposed() -> None:
        nonlocal disposed
        disposed = True
        dispose()

    monkeypatch.setattr(main_module, "engine", database_engine)
    monkeypatch.setattr(database_engine, "dispose", mark_disposed)

    async with main_module.lifespan(main_module.app):
        assert disposed is False

    assert disposed is True
