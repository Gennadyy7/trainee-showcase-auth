from typing import ClassVar

from fastapi import HTTPException, Query
from pydantic import BaseModel, field_validator


class SortQueryParams(BaseModel):
    ALLOWED_SORT_FIELDS: ClassVar[set[str]] = {
        "created_at",
        "username",
        "is_active",
        "is_superuser",
    }
    ALLOWED_DIRECTIONS: ClassVar[set[str]] = {"asc", "desc"}

    sort: str = Query(
        default="created_at:desc",
        description="Sort format: 'field:direction'",
        examples=["created_at:desc", "username:asc"],
    )

    @field_validator("sort")
    def validate_sort(cls, value: str) -> str:  # pylint: disable=no-self-argument
        """Validate sorting parameters
        ensuring valid fields/directions and format (field:direction)."""
        try:
            field, direction = value.split(":")
        except ValueError as exc:
            raise HTTPException(400, "Invalid sort format. Use 'field:direction'") from exc

        if field not in cls.ALLOWED_SORT_FIELDS:
            allowed = ", ".join(cls.ALLOWED_SORT_FIELDS)
            raise HTTPException(400, f"Invalid sort field. Allowed: {allowed}")

        if direction not in cls.ALLOWED_DIRECTIONS:
            allowed = ", ".join(cls.ALLOWED_DIRECTIONS)
            raise HTTPException(400, f"Invalid sort direction. Allowed: {allowed}")

        return value
