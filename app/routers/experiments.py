"""HTTP endpoints for experiment records."""

import json
from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from sqlalchemy.orm import Session
from starlette.responses import JSONResponse

from app.database.session import get_db
from app.models import Experiment, ExperimentStatus
from app.schemas.experiment import (
    ExperimentCreate,
    ExperimentListResponse,
    ExperimentResponse,
    ExperimentUpdate,
)
from app.services import experiment_service


class ExperimentRoute(APIRoute):
    def get_route_handler(self) -> Callable[[Request], Awaitable[Response]]:
        handler = super().get_route_handler()

        async def handle(request: Request) -> Response:
            try:
                return await handler(request)
            except RequestValidationError as exc:
                # The JSON parser accepts NaN and Infinity, but a JSON response cannot
                # echo them as numbers in validation error input.
                detail = json.loads(
                    json.dumps(jsonable_encoder(exc.errors())), parse_constant=str
                )
                return JSONResponse(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    content={"detail": detail},
                )

        return handle


router = APIRouter(tags=["Experiments"], route_class=ExperimentRoute)
Database = Annotated[Session, Depends(get_db)]
COLLECTION = "/projects/{project_id}/experiments"
ITEM = "/experiments/{experiment_id}"


@router.post(COLLECTION, response_model=ExperimentResponse, status_code=201)
def create_experiment(
    project_id: int, payload: ExperimentCreate, database: Database
) -> Experiment:
    return experiment_service.create_experiment(database, project_id, payload)


@router.get(COLLECTION, response_model=ExperimentListResponse)
def list_experiments(
    project_id: int,
    database: Database,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    status: ExperimentStatus | None = None,
    task_id: Annotated[int | None, Query(gt=0)] = None,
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
def get_experiment(experiment_id: int, database: Database) -> Experiment:
    return experiment_service.get_experiment_by_id(database, experiment_id)


@router.patch(ITEM, response_model=ExperimentResponse)
def update_experiment(
    experiment_id: int, payload: ExperimentUpdate, database: Database
) -> Experiment:
    return experiment_service.update_experiment(database, experiment_id, payload)


@router.delete(ITEM, status_code=status.HTTP_204_NO_CONTENT)
def delete_experiment(experiment_id: int, database: Database) -> Response:
    experiment_service.delete_experiment(database, experiment_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
