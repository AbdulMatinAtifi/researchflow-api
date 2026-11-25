"""Persistent research projects and their lifecycle statuses."""

from datetime import date
from enum import StrEnum

from sqlalchemy import CheckConstraint, Enum, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin

TITLE_MAX_LENGTH = 200
DESCRIPTION_MAX_LENGTH = 5000


class ProjectStatus(StrEnum):
    PLANNED = "planned"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    ARCHIVED = "archived"


class Project(TimestampMixin, Base):
    __tablename__ = "projects"
    __table_args__ = (
        CheckConstraint(
            "end_date IS NULL OR end_date >= start_date",
            name="ck_projects_date_range",
        ),
        CheckConstraint(
            f"length(trim(title)) > 0 AND length(title) <= {TITLE_MAX_LENGTH}",
            name="ck_projects_title",
        ),
        CheckConstraint(
            f"length(description) <= {DESCRIPTION_MAX_LENGTH}",
            name="ck_projects_description",
        ),
        Index("ix_projects_status_id", "status", "id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(TITLE_MAX_LENGTH))
    description: Mapped[str | None] = mapped_column(Text)
    status: Mapped[ProjectStatus] = mapped_column(
        Enum(
            ProjectStatus,
            name="ck_projects_status",
            values_callable=lambda statuses: [status.value for status in statuses],
            native_enum=False,
            create_constraint=True,
            validate_strings=True,
        ),
        default=ProjectStatus.PLANNED,
        server_default=ProjectStatus.PLANNED.value,
    )
    start_date: Mapped[date]
    end_date: Mapped[date | None]
