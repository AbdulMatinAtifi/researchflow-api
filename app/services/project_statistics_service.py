"""Compute project statistics from grouped database counts."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Experiment, Task, TaskPriority, TaskStatus
from app.schemas.project_summary import (
    ExperimentStatistics,
    ExperimentStatusStatistics,
    ProjectSummaryResponse,
    TaskPriorityStatistics,
    TaskStatistics,
    TaskStatusStatistics,
)
from app.services.project_service import get_project_by_id


def _completion_percentage(completed: int, total: int) -> float:
    return round(completed * 100 / total, 2) if total else 0.0


def get_project_summary(database: Session, project_id: int) -> ProjectSummaryResponse:
    project = get_project_by_id(database, project_id)

    task_counts = database.execute(
        select(Task.status, Task.priority, func.count())
        .where(Task.project_id == project_id)
        .group_by(Task.status, Task.priority)
    )
    status_counts = dict.fromkeys(TaskStatus, 0)
    priority_counts = dict.fromkeys(TaskPriority, 0)
    for status, priority, count in task_counts:
        status_counts[status] += count
        priority_counts[priority] += count
    tasks_by_status = TaskStatusStatistics(**status_counts)
    task_total = sum(status_counts.values())

    experiment_counts = {
        status: count
        for status, count in database.execute(
            select(Experiment.status, func.count())
            .join(Experiment.task)
            .where(Task.project_id == project_id)
            .group_by(Experiment.status)
        )
    }
    experiments_by_status = ExperimentStatusStatistics(**experiment_counts)
    experiment_total = sum(experiment_counts.values())

    return ProjectSummaryResponse(
        project_id=project.id,
        project_title=project.title,
        project_status=project.status,
        tasks=TaskStatistics(
            total=task_total,
            by_status=tasks_by_status,
            by_priority=TaskPriorityStatistics(**priority_counts),
            completion_percentage=_completion_percentage(
                tasks_by_status.completed, task_total
            ),
        ),
        experiments=ExperimentStatistics(
            total=experiment_total,
            by_status=experiments_by_status,
            completion_percentage=_completion_percentage(
                experiments_by_status.completed, experiment_total
            ),
        ),
    )
