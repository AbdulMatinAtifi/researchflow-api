"""HTTP endpoints for tasks nested under research projects."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.api import CONFLICT, NOT_FOUND, PageOffset, ResourceID
from app.database.session import get_db
from app.models import Task, TaskPriority, TaskStatus
from app.schemas.task import TaskCreate, TaskListResponse, TaskResponse, TaskUpdate
from app.services import task_service

router = APIRouter(
    prefix="/projects/{project_id}/tasks", tags=["Tasks"], responses=NOT_FOUND
)
Database = Annotated[Session, Depends(get_db)]


@router.post(
    "",
    response_model=TaskResponse,
    status_code=status.HTTP_201_CREATED,
    responses=CONFLICT,
)
def create_task(
    project_id: ResourceID, payload: TaskCreate, database: Database
) -> Task:
    return task_service.create_task(database, project_id, payload)


@router.get("", response_model=TaskListResponse)
def list_tasks(
    project_id: ResourceID,
    database: Database,
    offset: PageOffset = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    status: TaskStatus | None = None,
    priority: TaskPriority | None = None,
) -> TaskListResponse:
    tasks, total = task_service.get_tasks(
        database,
        project_id,
        offset=offset,
        limit=limit,
        status=status,
        priority=priority,
    )
    return TaskListResponse(
        items=[TaskResponse.model_validate(task) for task in tasks],
        total=total,
        offset=offset,
        limit=limit,
    )


@router.get("/{task_id}", response_model=TaskResponse)
def get_task(project_id: ResourceID, task_id: ResourceID, database: Database) -> Task:
    return task_service.get_task_by_id(database, project_id, task_id)


@router.patch("/{task_id}", response_model=TaskResponse, responses=CONFLICT)
def update_task(
    project_id: ResourceID, task_id: ResourceID, payload: TaskUpdate, database: Database
) -> Task:
    return task_service.update_task(database, project_id, task_id, payload)


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT, responses=CONFLICT)
def delete_task(
    project_id: ResourceID, task_id: ResourceID, database: Database
) -> Response:
    task_service.delete_task(database, project_id, task_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
