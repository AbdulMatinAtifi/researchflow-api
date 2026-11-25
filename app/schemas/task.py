"""Schemas for task requests and responses."""

from datetime import date, datetime
from typing import Annotated, TypedDict

from pydantic import BaseModel, ConfigDict, StringConstraints, with_config

from app.models.task import (
    DESCRIPTION_MAX_LENGTH,
    TITLE_MAX_LENGTH,
    TaskPriority,
    TaskStatus,
)

type TaskTitle = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=TITLE_MAX_LENGTH),
]
type TaskDescription = Annotated[
    str, StringConstraints(max_length=DESCRIPTION_MAX_LENGTH)
]


class TaskCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: TaskTitle
    description: TaskDescription | None = None
    status: TaskStatus = TaskStatus.PLANNED
    priority: TaskPriority = TaskPriority.MEDIUM
    due_date: date | None = None


@with_config(ConfigDict(extra="forbid"))
class TaskUpdate(TypedDict, total=False):
    """Allow omitted fields and explicit nulls for clearable fields."""

    title: TaskTitle
    description: TaskDescription | None
    status: TaskStatus
    priority: TaskPriority
    due_date: date | None


class TaskResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    title: str
    description: str | None
    status: TaskStatus
    priority: TaskPriority
    due_date: date | None
    created_at: datetime
    updated_at: datetime


class TaskListResponse(BaseModel):
    items: list[TaskResponse]
    total: int
    offset: int
    limit: int
