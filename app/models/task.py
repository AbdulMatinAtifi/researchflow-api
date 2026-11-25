"""Tasks associated with research projects."""

from datetime import date
from enum import StrEnum
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, Enum, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.experiment import Experiment
    from app.models.project import Project

TITLE_MAX_LENGTH = 200
DESCRIPTION_MAX_LENGTH = 5000


class TaskStatus(StrEnum):
    PLANNED = "planned"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    BLOCKED = "blocked"


class TaskPriority(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"


class Task(TimestampMixin, Base):
    __tablename__ = "tasks"
    __table_args__ = (
        CheckConstraint(
            f"length(trim(title)) > 0 AND length(title) <= {TITLE_MAX_LENGTH}",
            name="ck_tasks_title",
        ),
        CheckConstraint(
            f"length(description) <= {DESCRIPTION_MAX_LENGTH}",
            name="ck_tasks_description",
        ),
        Index("ix_tasks_project_id_id", "project_id", "id"),
        Index("ix_tasks_project_id_status_id", "project_id", "status", "id"),
        Index("ix_tasks_project_id_priority_id", "project_id", "priority", "id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE")
    )
    title: Mapped[str] = mapped_column(String(TITLE_MAX_LENGTH))
    description: Mapped[str | None] = mapped_column(Text)
    status: Mapped[TaskStatus] = mapped_column(
        Enum(
            TaskStatus,
            name="ck_tasks_status",
            values_callable=lambda statuses: [status.value for status in statuses],
            native_enum=False,
            create_constraint=True,
            validate_strings=True,
        ),
        default=TaskStatus.PLANNED,
        server_default=TaskStatus.PLANNED.value,
    )
    priority: Mapped[TaskPriority] = mapped_column(
        Enum(
            TaskPriority,
            name="ck_tasks_priority",
            values_callable=lambda priorities: [
                priority.value for priority in priorities
            ],
            native_enum=False,
            create_constraint=True,
            validate_strings=True,
        ),
        default=TaskPriority.MEDIUM,
        server_default=TaskPriority.MEDIUM.value,
    )
    due_date: Mapped[date | None]
    project: Mapped["Project"] = relationship(back_populates="tasks")

    experiments: Mapped[list["Experiment"]] = relationship(
        back_populates="task", cascade="all, delete-orphan", passive_deletes=True
    )
