"""Response schemas for database-driven project statistics."""

from typing import Annotated

from pydantic import BaseModel, Field, NonNegativeInt

from app.models import ProjectStatus

type Percentage = Annotated[float, Field(ge=0, le=100)]


class TaskStatusStatistics(BaseModel):
    planned: NonNegativeInt = 0
    in_progress: NonNegativeInt = 0
    completed: NonNegativeInt = 0
    blocked: NonNegativeInt = 0


class TaskPriorityStatistics(BaseModel):
    low: NonNegativeInt = 0
    medium: NonNegativeInt = 0
    high: NonNegativeInt = 0
    urgent: NonNegativeInt = 0


class TaskStatistics(BaseModel):
    total: NonNegativeInt
    by_status: TaskStatusStatistics
    by_priority: TaskPriorityStatistics
    completion_percentage: Percentage


class ExperimentStatusStatistics(BaseModel):
    planned: NonNegativeInt = 0
    running: NonNegativeInt = 0
    completed: NonNegativeInt = 0
    failed: NonNegativeInt = 0


class ExperimentStatistics(BaseModel):
    total: NonNegativeInt
    by_status: ExperimentStatusStatistics
    completion_percentage: Percentage


class ProjectSummaryResponse(BaseModel):
    project_id: int
    project_title: str
    project_status: ProjectStatus
    tasks: TaskStatistics
    experiments: ExperimentStatistics
