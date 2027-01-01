from __future__ import annotations

import re
from typing import ClassVar

from pydantic import UUID4, ConfigDict, field_validator
from sqlalchemy.orm.interfaces import LoaderOption

from mealie.schema._mealie import MealieModel
from mealie.schema._mealie.mealie_model import MealieOutModel
from mealie.schema.response.pagination import PaginationBase

HEX_COLOR = re.compile(r"#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})")


class TagGroupIn(MealieModel):
    name: str
    color: str | None = None
    position: int = 0
    required: bool = False
    """A recipe must keep at least one tag from this group."""
    single_choice: bool = False
    """A recipe can have at most one tag from this group."""

    @field_validator("color")
    @classmethod
    def validate_color(cls, v: str | None) -> str | None:
        v = (v or "").strip()
        if not v:
            return None
        if not HEX_COLOR.fullmatch(v):
            raise ValueError("color must be a hex value such as #4CAF50")
        return v


class TagGroupSave(TagGroupIn):
    group_id: UUID4


class TagGroupOut(MealieOutModel):
    id: UUID4
    group_id: UUID4
    name: str
    slug: str
    color: str | None = None
    position: int = 0
    required: bool = False
    """A recipe must keep at least one tag from this group."""
    single_choice: bool = False
    """A recipe can have at most one tag from this group."""

    _searchable_properties: ClassVar[list[str]] = ["name"]
    model_config = ConfigDict(from_attributes=True)


class TagGroupSummary(TagGroupOut):
    """Tag group with its associated tags"""

    tags: list[RecipeTagOut] = []
    model_config = ConfigDict(from_attributes=True)

    @classmethod
    def loader_options(cls) -> list[LoaderOption]:
        from sqlalchemy.orm import selectinload

        from mealie.db.models.recipe.tag_group import TagGroup

        return [selectinload(TagGroup.tags)]


class TagGroupPagination(PaginationBase):
    items: list[TagGroupOut]


# deferred import to avoid circular dependency
from mealie.schema.recipe.recipe_organizers import TagOut as RecipeTagOut  # noqa: E402

TagGroupSummary.model_rebuild()
