"""Persist experiment records and resolve their project through tasks."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import ApplicationError
from app.database.base import utc_now
from app.database.session import commit_or_rollback
from app.models import Experiment, ExperimentStatus, Task
from app.schemas.experiment import ExperimentCreate, ExperimentUpdate
from app.services.project_service import get_project_by_id
from app.services.task_service import get_task_by_id


def create_experiment(
    database: Session, project_id: int, payload: ExperimentCreate
) -> Experiment:
    get_task_by_id(database, project_id, payload.task_id)
    experiment = Experiment(**payload.model_dump())
    database.add(experiment)
    commit_or_rollback(database)
    return experiment


def get_experiment_by_id(
    database: Session, experiment_id: int, *, project_id: int | None = None
) -> Experiment:
    """Return an experiment, optionally requiring it to belong to a project.

    With ``project_id`` the project must exist and the experiment's task must
    belong to it. Without it, the lookup is global (deprecated unscoped routes).
    """
    query = select(Experiment).where(Experiment.id == experiment_id)
    if project_id is not None:
        get_project_by_id(database, project_id)
        query = query.join(Experiment.task).where(Task.project_id == project_id)
    experiment = database.scalar(query)
    if experiment is None:
        raise ApplicationError("Experiment not found", status_code=404)
    return experiment


def get_experiments(
    database: Session,
    project_id: int,
    *,
    offset: int,
    limit: int,
    status: ExperimentStatus | None,
    task_id: int | None,
) -> tuple[list[Experiment], int]:
    get_project_by_id(database, project_id)
    filters = [Task.project_id == project_id]
    if status is not None:
        filters.append(Experiment.status == status)
    if task_id is not None:
        filters.append(Experiment.task_id == task_id)
    query = select(Experiment).join(Experiment.task).where(*filters)
    total = database.execute(
        select(func.count())
        .select_from(Experiment)
        .join(Experiment.task)
        .where(*filters)
    ).scalar_one()
    experiments = database.scalars(
        query.order_by(Experiment.id).offset(offset).limit(limit)
    )
    return list(experiments), total


def update_experiment(
    database: Session,
    experiment_id: int,
    changes: ExperimentUpdate,
    *,
    project_id: int | None = None,
) -> Experiment:
    experiment = get_experiment_by_id(database, experiment_id, project_id=project_id)
    if changes:
        for field, value in changes.items():
            setattr(experiment, field, value)
        experiment.updated_at = utc_now()
        commit_or_rollback(database)
    return experiment


def delete_experiment(
    database: Session, experiment_id: int, *, project_id: int | None = None
) -> None:
    experiment = get_experiment_by_id(database, experiment_id, project_id=project_id)
    database.delete(experiment)
    commit_or_rollback(database)
