from typing import ClassVar, Optional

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

    sort: Optional[str] = Query(
        default="created_at:desc",
        description="Sort format: 'field:direction'",
        examples=["created_at:desc", "username:asc"],
    )

    @field_validator("sort")
    def validate_sort(cls, value: str) -> str:  # pylint: disable=no-self-argument
        """Validate sorting parameters
        ensuring valid fields/directions and format (field:direction)."""
        if value is None:
            return "created_at:desc"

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


class UserQueryParams(SortQueryParams):
    username: Optional[str] = Query(
        default=None,
        description="Filter by username (partial match)",
        examples=["nikolas", "admin"],
    )
    is_active: Optional[bool] = Query(
        default=None,
        description="Filter by active status (true/false)",
        examples=["true", "false", "1", "0"],
    )
    is_superuser: Optional[bool] = Query(
        default=None,
        description="Filter by superuser status (true/false)",
        examples=["true", "false", "1", "0"],
    )
    page: int = Query(
        default=1,
        description="Page number for pagination",
        gt=0,
    )
    size: int = Query(
        default=10,
        description="Number of items per page",
        gt=0,
        le=100,
    )

    @field_validator("is_active", "is_superuser", mode="before")
    def convert_to_bool(cls, value):  # pylint: disable=no-self-argument
        """Convert string values to boolean."""
        if value is None:
            return None
        if isinstance(value, str):
            value = value.lower()
            if value in ("0", "false"):
                return False
            if value in ("1", "true"):
                return True
        return bool(value)
