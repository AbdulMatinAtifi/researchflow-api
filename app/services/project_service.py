"""Database operations for research projects."""

from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.exceptions import ApplicationError
from app.database.base import utc_now
from app.models import Project, ProjectStatus
from app.schemas.project import ProjectCreate, ProjectUpdate


def _commit(database: Session) -> None:
    try:
        database.commit()
    except SQLAlchemyError:
        database.rollback()
        raise


def create_project(database: Session, payload: ProjectCreate) -> Project:
    project = Project(**payload.model_dump())
    database.add(project)
    _commit(database)
    return project


def get_project_by_id(database: Session, project_id: int) -> Project:
    project = database.scalar(select(Project).where(Project.id == project_id))
    if project is None:
        raise ApplicationError("Project not found", status_code=404)
    return project


def get_projects(
    database: Session, *, offset: int, limit: int, status: ProjectStatus | None
) -> tuple[list[Project], int]:
    filters = () if status is None else (Project.status == status,)
    total = database.execute(
        select(func.count()).select_from(Project).where(*filters)
    ).scalar_one()
    projects = database.scalars(
        select(Project).where(*filters).order_by(Project.id).offset(offset).limit(limit)
    )
    return list(projects), total


def update_project(
    database: Session, project_id: int, changes: ProjectUpdate
) -> Project:
    project = get_project_by_id(database, project_id)
    start_date = changes.get("start_date", project.start_date)
    end_date = changes.get("end_date", project.end_date)
    if end_date is not None and end_date < start_date:
        raise ApplicationError(
            "end_date cannot be earlier than start_date", status_code=422
        )

    if changes:
        for field, value in changes.items():
            setattr(project, field, value)
        project.updated_at = utc_now()
        _commit(database)
    return project


def delete_project(database: Session, project_id: int) -> None:
    project = get_project_by_id(database, project_id)
    database.delete(project)
    _commit(database)
