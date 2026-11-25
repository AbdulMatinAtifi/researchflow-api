"""Database operations for tasks scoped to a research project."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import ApplicationError
from app.database.base import utc_now
from app.database.session import commit_or_rollback
from app.models import Task, TaskPriority, TaskStatus
from app.schemas.task import TaskCreate, TaskUpdate
from app.services.project_service import get_project_by_id


def create_task(database: Session, project_id: int, payload: TaskCreate) -> Task:
    get_project_by_id(database, project_id)
    task = Task(project_id=project_id, **payload.model_dump())
    database.add(task)
    commit_or_rollback(database)
    return task


def get_task_by_id(database: Session, project_id: int, task_id: int) -> Task:
    get_project_by_id(database, project_id)
    task = database.scalar(
        select(Task).where(Task.project_id == project_id, Task.id == task_id)
    )
    if task is None:
        raise ApplicationError("Task not found", status_code=404)
    return task


def get_tasks(
    database: Session,
    project_id: int,
    *,
    offset: int,
    limit: int,
    status: TaskStatus | None,
    priority: TaskPriority | None,
) -> tuple[list[Task], int]:
    get_project_by_id(database, project_id)
    filters = [Task.project_id == project_id]
    if status is not None:
        filters.append(Task.status == status)
    if priority is not None:
        filters.append(Task.priority == priority)
    total = database.execute(
        select(func.count()).select_from(Task).where(*filters)
    ).scalar_one()
    tasks = database.scalars(
        select(Task).where(*filters).order_by(Task.id).offset(offset).limit(limit)
    )
    return list(tasks), total


def update_task(
    database: Session, project_id: int, task_id: int, changes: TaskUpdate
) -> Task:
    task = get_task_by_id(database, project_id, task_id)
    if changes:
        for field, value in changes.items():
            setattr(task, field, value)
        task.updated_at = utc_now()
        commit_or_rollback(database)
    return task


def delete_task(database: Session, project_id: int, task_id: int) -> None:
    task = get_task_by_id(database, project_id, task_id)
    database.delete(task)
    commit_or_rollback(database)
