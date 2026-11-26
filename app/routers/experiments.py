"""HTTP endpoints for experiment records."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.api import (
    CONFLICT,
    MAX_DATABASE_INTEGER,
    NOT_FOUND,
    PageOffset,
    ResourceID,
)
from app.database.session import get_db
from app.models import Experiment, ExperimentStatus
from app.schemas.experiment import (
    ExperimentCreate,
    ExperimentListResponse,
    ExperimentResponse,
    ExperimentUpdate,
)
from app.services import experiment_service

router = APIRouter(tags=["Experiments"], responses=NOT_FOUND)
Database = Annotated[Session, Depends(get_db)]
COLLECTION = "/projects/{project_id}/experiments"
ITEM = f"{COLLECTION}/{{experiment_id}}"
# Deprecated unscoped aliases kept for v1.0.x clients. Removal requires a new
# major API version.
LEGACY_ITEM = "/experiments/{experiment_id}"


@router.post(
    COLLECTION, response_model=ExperimentResponse, status_code=201, responses=CONFLICT
)
def create_experiment(
    project_id: ResourceID, payload: ExperimentCreate, database: Database
) -> Experiment:
    return experiment_service.create_experiment(database, project_id, payload)


@router.get(COLLECTION, response_model=ExperimentListResponse)
def list_experiments(
    project_id: ResourceID,
    database: Database,
    offset: PageOffset = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    status: ExperimentStatus | None = None,
    task_id: Annotated[int | None, Query(gt=0, le=MAX_DATABASE_INTEGER)] = None,
) -> ExperimentListResponse:
    experiments, total = experiment_service.get_experiments(
        database, project_id, offset=offset, limit=limit, status=status, task_id=task_id
    )
    return ExperimentListResponse(
        items=[ExperimentResponse.model_validate(item) for item in experiments],
        total=total,
        offset=offset,
        limit=limit,
    )


@router.get(ITEM, response_model=ExperimentResponse)
def get_experiment(
    project_id: ResourceID, experiment_id: ResourceID, database: Database
) -> Experiment:
    return experiment_service.get_experiment_by_id(
        database, experiment_id, project_id=project_id
    )


@router.patch(ITEM, response_model=ExperimentResponse, responses=CONFLICT)
def update_experiment(
    project_id: ResourceID,
    experiment_id: ResourceID,
    payload: ExperimentUpdate,
    database: Database,
) -> Experiment:
    return experiment_service.update_experiment(
        database, experiment_id, payload, project_id=project_id
    )


@router.delete(ITEM, status_code=status.HTTP_204_NO_CONTENT, responses=CONFLICT)
def delete_experiment(
    project_id: ResourceID, experiment_id: ResourceID, database: Database
) -> Response:
    experiment_service.delete_experiment(database, experiment_id, project_id=project_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    LEGACY_ITEM,
    response_model=ExperimentResponse,
    deprecated=True,
    operation_id="get_experiment_api_v1_experiments__experiment_id__get",
)
def get_experiment_legacy(experiment_id: ResourceID, database: Database) -> Experiment:
    return experiment_service.get_experiment_by_id(database, experiment_id)


@router.patch(
    LEGACY_ITEM,
    response_model=ExperimentResponse,
    responses=CONFLICT,
    deprecated=True,
    operation_id="update_experiment_api_v1_experiments__experiment_id__patch",
)
def update_experiment_legacy(
    experiment_id: ResourceID, payload: ExperimentUpdate, database: Database
) -> Experiment:
    return experiment_service.update_experiment(database, experiment_id, payload)


@router.delete(
    LEGACY_ITEM,
    status_code=status.HTTP_204_NO_CONTENT,
    responses=CONFLICT,
    deprecated=True,
    operation_id="delete_experiment_api_v1_experiments__experiment_id__delete",
)
def delete_experiment_legacy(experiment_id: ResourceID, database: Database) -> Response:
    experiment_service.delete_experiment(database, experiment_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
