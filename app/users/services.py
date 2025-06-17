from fastapi import Depends, HTTPException
from fastapi_pagination import Params, paginate
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.status import HTTP_400_BAD_REQUEST

from app.auth.models import User
from app.auth.repositories.user_repository import UserRepository
from app.auth.schemas import (
    UserIDRequest,
    UserUpdate,
)
from app.core.database import get_db
from app.users.dependencies import UserQueryParams


async def get_user_by_id(data: UserIDRequest, db: AsyncSession = Depends(get_db)) -> User:
    """
    Retrieves a user by their ID from the database.
    Raises an HTTP 400 error if the user is not found or is inactive.
    """
    user_repo = UserRepository(db)

    user = await user_repo.get_active_user_by_id(data.id)
    if not user:
        raise HTTPException(HTTP_400_BAD_REQUEST, "User not found or inactive")
    return user


async def get_users(
    db: AsyncSession = Depends(get_db),
    params: UserQueryParams = Depends(),
):
    """
    Retrieves a paginated list of users from the database based on query parameters.
    Supports filtering by username, active status, superuser status, and sorting.
    """
    user_repo = UserRepository(db)

    items = await user_repo.get_users_with_filters(
        username=params.username,
        is_active=params.is_active,
        is_superuser=params.is_superuser,
        sort=params.sort,
    )

    paginated_items = paginate(items, Params(page=params.page, size=params.size))
    return paginated_items


async def update_user_by_id(
    data: UserUpdate,
    db: AsyncSession = Depends(get_db),
) -> User:
    """Update the currently authenticated user's details, such as password or username."""
    user_repo = UserRepository(db)

    user = await user_repo.update_user(user_id=data.id, username=data.username)

    if not user:
        raise HTTPException(HTTP_400_BAD_REQUEST, "User not found")
    return user


async def delete_user_by_id(
    data: UserIDRequest,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Deletes a user by their ID from the database and commits the transaction."""
    user_repo = UserRepository(db)

    success = await user_repo.delete_user(user_id=data.id)
    if not success:
        raise HTTPException(HTTP_400_BAD_REQUEST, "User not found")

    return {"message": "User deleted"}
