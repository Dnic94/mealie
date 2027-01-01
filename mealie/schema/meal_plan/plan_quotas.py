import datetime
from enum import StrEnum
from typing import Annotated, Self

import sqlalchemy as sa
from pydantic import UUID4, ConfigDict, Field, StringConstraints, ValidationInfo, field_validator, model_validator

from mealie.core.root_logger import get_logger
from mealie.db.models.recipe import RecipeModel
from mealie.schema._mealie import MealieModel
from mealie.schema._mealie.mealie_model import MealieOutModel
from mealie.schema.response.pagination import PaginationBase
from mealie.services.query_filter.builder import QueryFilterBuilder, QueryFilterJSON

from .plan_rules import PlanRulesType

logger = get_logger()


class PlanQuotaCreate(MealieModel):
    """How many entries per week should have a recipe that matches the query filter, e.g. at least 2 with fish"""

    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
    entry_type: PlanRulesType = PlanRulesType.unset
    """Only entries of this type count towards the quota. All entries count when `unset`"""
    query_filter_string: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
    min_count: Annotated[int | None, Field(ge=1, le=1000)] = None
    max_count: Annotated[int | None, Field(ge=0, le=1000)] = None

    @field_validator("query_filter_string")
    def validate_query_filter_string(cls, value: str) -> str:
        # The query filter builder does additional validations while building the
        # database query, so we make sure constructing the query is successful
        try:
            QueryFilterBuilder(value).filter_query(sa.select(RecipeModel), RecipeModel)
        except Exception as e:
            raise ValueError("Invalid query filter string") from e

        return value

    @model_validator(mode="after")
    def validate_counts(self) -> Self:
        if self.min_count is None and self.max_count is None:
            raise ValueError("`min_count` or `max_count` must be provided")
        if self.min_count is not None and self.max_count is not None and self.min_count > self.max_count:
            raise ValueError("`min_count` must not be greater than `max_count`")

        return self


class PlanQuotaSave(PlanQuotaCreate):
    group_id: UUID4
    household_id: UUID4


class PlanQuotaOut(PlanQuotaSave, MealieOutModel):
    id: UUID4
    query_filter: Annotated[QueryFilterJSON, Field(validate_default=True)] = None  # type: ignore

    model_config = ConfigDict(from_attributes=True)

    @field_validator("query_filter_string")
    def validate_query_filter_string(cls, value: str) -> str:
        # Skip validation since we are not updating the query filter string
        return value

    @field_validator("query_filter", mode="before")
    def validate_query_filter(cls, _, info: ValidationInfo) -> QueryFilterJSON:
        query_filter_string: str = info.data.get("query_filter_string") or ""
        try:
            return QueryFilterBuilder(query_filter_string).as_json_model()
        except Exception:
            logger.exception(f"Invalid query filter string: {query_filter_string}")
            return QueryFilterJSON()


class PlanQuotaPagination(PaginationBase):
    items: list[PlanQuotaOut]


class PlanQuotaState(StrEnum):
    below = "below"
    met = "met"
    above = "above"


class PlanQuotaStatusOut(MealieOutModel):
    """How far a quota is filled in one week"""

    quota_id: UUID4
    name: str
    min_count: int | None = None
    max_count: int | None = None
    count: int
    state: PlanQuotaState


class PlanQuotaWeekOut(MealieOutModel):
    start_date: datetime.date
    end_date: datetime.date
    quotas: list[PlanQuotaStatusOut]
