"""Schemas for experiment requests and responses."""

import json
from datetime import datetime
from typing import Annotated, TypedDict

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    JsonValue,
    StringConstraints,
    with_config,
)

from app.core.api import MAX_DATABASE_INTEGER
from app.models.experiment import (
    METHOD_MAX_LENGTH,
    NAME_MAX_LENGTH,
    NOTES_MAX_LENGTH,
    ExperimentStatus,
)

MAX_JSON_BYTES = 64 * 1024
MAX_JSON_DEPTH = 32


def require_serializable(value: dict[str, JsonValue]) -> dict[str, JsonValue]:
    containers = [(value, 1)]
    while containers:
        container, depth = containers.pop()
        if depth > MAX_JSON_DEPTH:
            raise ValueError(f"JSON nesting exceeds {MAX_JSON_DEPTH} levels")
        children = container.values() if isinstance(container, dict) else container
        containers.extend(
            (child, depth + 1) for child in children if isinstance(child, (dict, list))
        )

    try:
        encoded_size = len(
            json.dumps(
                value, ensure_ascii=False, allow_nan=False, separators=(",", ":")
            ).encode("utf-8")
        )
    except (TypeError, ValueError, OverflowError, RecursionError) as exc:
        raise ValueError("Use JSON values with finite numbers") from exc
    if encoded_size > MAX_JSON_BYTES:
        raise ValueError(f"JSON exceeds {MAX_JSON_BYTES} serialized bytes")
    return value


type ExperimentName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=NAME_MAX_LENGTH),
]
type ResearchMethod = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=METHOD_MAX_LENGTH
    ),
]
type ExperimentNotes = Annotated[str, StringConstraints(max_length=NOTES_MAX_LENGTH)]
type JSONObject = Annotated[
    dict[Annotated[str, Field(strict=True)], JsonValue],
    Field(strict=True),
    AfterValidator(require_serializable),
]


class ExperimentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    task_id: Annotated[int, Field(gt=0, le=MAX_DATABASE_INTEGER)]
    name: ExperimentName
    research_method: ResearchMethod
    status: Annotated[ExperimentStatus, Field(strict=False)] = ExperimentStatus.PLANNED
    parameters: JSONObject = Field(default_factory=dict)
    metrics: JSONObject = Field(default_factory=dict)
    notes: ExperimentNotes | None = None


@with_config(ConfigDict(extra="forbid", strict=True))
class ExperimentUpdate(TypedDict, total=False):
    name: ExperimentName
    research_method: ResearchMethod
    status: Annotated[ExperimentStatus, Field(strict=False)]
    parameters: JSONObject
    metrics: JSONObject
    notes: ExperimentNotes | None


class ExperimentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    task_id: int
    name: str
    research_method: str
    status: ExperimentStatus
    parameters: dict[str, JsonValue]
    metrics: dict[str, JsonValue]
    notes: str | None
    created_at: datetime
    updated_at: datetime


class ExperimentListResponse(BaseModel):
    items: list[ExperimentResponse]
    total: int
    offset: int
    limit: int
