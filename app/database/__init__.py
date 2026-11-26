"""Public database foundation components."""

from typing import Any

from app.database.base import Base, TimestampMixin, utc_now
from app.database.types import UTCDateTime

__all__ = [
    "Base",
    "SessionLocal",
    "TimestampMixin",
    "UTCDateTime",
    "build_engine",
    "build_session_factory",
    "engine",
    "get_db",
    "utc_now",
]


def __getattr__(name: str) -> Any:
    """Load session exports only after a caller needs database configuration."""
    if name in {
        "SessionLocal",
        "build_engine",
        "build_session_factory",
        "engine",
        "get_db",
    }:
        from app.database import session

        return getattr(session, name)
    raise AttributeError(name)
