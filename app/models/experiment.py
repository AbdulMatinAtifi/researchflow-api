"""Experiment records owned by research tasks."""

from enum import StrEnum
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    JSON,
    CheckConstraint,
    Enum,
    ForeignKey,
    Index,
    String,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.task import Task

NAME_MAX_LENGTH = 200
METHOD_MAX_LENGTH = 150
NOTES_MAX_LENGTH = 5000


class ExperimentStatus(StrEnum):
    PLANNED = "planned"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class Experiment(TimestampMixin, Base):
    __tablename__ = "experiments"
    __table_args__ = (
        CheckConstraint(
            f"length(trim(name)) > 0 AND length(name) <= {NAME_MAX_LENGTH}",
            name="ck_experiments_name",
        ),
        CheckConstraint(
            "length(trim(research_method)) > 0 "
            f"AND length(research_method) <= {METHOD_MAX_LENGTH}",
            name="ck_experiments_research_method",
        ),
        CheckConstraint(
            f"length(notes) <= {NOTES_MAX_LENGTH}", name="ck_experiments_notes"
        ),
        Index("ix_experiments_task_id_id", "task_id", "id"),
        Index("ix_experiments_task_id_status_id", "task_id", "status", "id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("tasks.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(NAME_MAX_LENGTH))
    research_method: Mapped[str] = mapped_column(String(METHOD_MAX_LENGTH))
    status: Mapped[ExperimentStatus] = mapped_column(
        Enum(
            ExperimentStatus,
            name="ck_experiments_status",
            values_callable=lambda statuses: [status.value for status in statuses],
            native_enum=False,
            create_constraint=True,
            validate_strings=True,
        ),
        default=ExperimentStatus.PLANNED,
        server_default=ExperimentStatus.PLANNED.value,
    )
    parameters: Mapped[dict[str, Any]] = mapped_column(
        JSON(none_as_null=True), default=dict, server_default=text("'{}'")
    )
    metrics: Mapped[dict[str, Any]] = mapped_column(
        JSON(none_as_null=True), default=dict, server_default=text("'{}'")
    )
    notes: Mapped[str | None] = mapped_column(Text)
    task: Mapped["Task"] = relationship(back_populates="experiments")
