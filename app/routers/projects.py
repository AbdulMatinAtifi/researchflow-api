"""HTTP endpoints for research project management."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.api import CONFLICT, NOT_FOUND, PageOffset, ResourceID
from app.database.session import get_db
from app.models import Project, ProjectStatus
from app.schemas.project import (
    ProjectCreate,
    ProjectListResponse,
    ProjectResponse,
    ProjectUpdate,
)
from app.schemas.project_summary import ProjectSummaryResponse
from app.services import project_service, project_statistics_service

router = APIRouter(prefix="/projects", tags=["Projects"])
Database = Annotated[Session, Depends(get_db)]


@router.post(
    "",
    response_model=ProjectResponse,
    status_code=status.HTTP_201_CREATED,
    responses=CONFLICT,
)
def create_project(payload: ProjectCreate, database: Database) -> Project:
    return project_service.create_project(database, payload)


@router.get("", response_model=ProjectListResponse)
def list_projects(
    database: Database,
    offset: PageOffset = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    status: ProjectStatus | None = None,
) -> ProjectListResponse:
    projects, total = project_service.get_projects(
        database, offset=offset, limit=limit, status=status
    )
    return ProjectListResponse(
        items=[ProjectResponse.model_validate(project) for project in projects],
        total=total,
        offset=offset,
        limit=limit,
    )


@router.get("/{project_id}", response_model=ProjectResponse, responses=NOT_FOUND)
def get_project(project_id: ResourceID, database: Database) -> Project:
    return project_service.get_project_by_id(database, project_id)


@router.patch(
    "/{project_id}", response_model=ProjectResponse, responses={**NOT_FOUND, **CONFLICT}
)
def update_project(
    project_id: ResourceID, payload: ProjectUpdate, database: Database
) -> Project:
    return project_service.update_project(database, project_id, payload)


@router.delete(
    "/{project_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={**NOT_FOUND, **CONFLICT},
)
def delete_project(project_id: ResourceID, database: Database) -> Response:
    project_service.delete_project(database, project_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/{project_id}/summary", response_model=ProjectSummaryResponse, responses=NOT_FOUND
)
def get_project_summary(
    project_id: ResourceID, database: Database
) -> ProjectSummaryResponse:
    return project_statistics_service.get_project_summary(database, project_id)
