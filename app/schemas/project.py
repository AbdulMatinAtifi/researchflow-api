"""Schemas for project requests and responses."""

from datetime import date, datetime
from typing import Annotated, Self, TypedDict

from pydantic import (
    BaseModel,
    ConfigDict,
    StringConstraints,
    model_validator,
    with_config,
)

from app.models.project import DESCRIPTION_MAX_LENGTH, TITLE_MAX_LENGTH, ProjectStatus

type ProjectTitle = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=TITLE_MAX_LENGTH),
]
type ProjectDescription = Annotated[
    str, StringConstraints(max_length=DESCRIPTION_MAX_LENGTH)
]


class ProjectCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: ProjectTitle
    description: ProjectDescription | None = None
    status: ProjectStatus = ProjectStatus.PLANNED
    start_date: date
    end_date: date | None = None

    @model_validator(mode="after")
    def validate_date_range(self) -> Self:
        if self.end_date is not None and self.end_date < self.start_date:
            raise ValueError("end_date cannot be earlier than start_date")
        return self


@with_config(ConfigDict(extra="forbid"))
class ProjectUpdate(TypedDict, total=False):
    """Allow omitted fields and restrict null to fields that can be cleared."""

    title: ProjectTitle
    description: ProjectDescription | None
    status: ProjectStatus
    start_date: date
    end_date: date | None


class ProjectResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str | None
    status: ProjectStatus
    start_date: date
    end_date: date | None
    created_at: datetime
    updated_at: datetime


class ProjectListResponse(BaseModel):
    items: list[ProjectResponse]
    total: int
    offset: int
    limit: int
