"""Custom SQLAlchemy types for consistent UTC datetime handling."""

from datetime import datetime, timezone

from sqlalchemy.engine import Dialect
from sqlalchemy.types import DateTime, TypeDecorator


class UTCDateTime(TypeDecorator[datetime]):
    """Store UTC datetimes without a timezone and restore UTC on retrieval.

    SQLite does not preserve timezone information in its native DATETIME
    representation. This type normalizes aware values to UTC before storage
    and attaches UTC timezone information when values are loaded again.
    """

    impl = DateTime
    cache_ok = True

    def process_bind_param(
        self,
        value: datetime | None,
        dialect: Dialect,
    ) -> datetime | None:
        """Convert an aware datetime to a naive UTC value for database storage."""
        if value is None:
            return None

        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("UTCDateTime only accepts timezone-aware datetimes.")

        return value.astimezone(timezone.utc).replace(tzinfo=None)

    def process_result_value(
        self,
        value: datetime | None,
        dialect: Dialect,
    ) -> datetime | None:
        """Return database values as timezone-aware UTC datetimes."""
        if value is None:
            return None

        if value.tzinfo is None or value.utcoffset() is None:
            return value.replace(tzinfo=timezone.utc)

        return value.astimezone(timezone.utc)
