from fastapi import Depends, HTTPException
from fastapi_pagination import Params, paginate
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.status import HTTP_400_BAD_REQUEST

from app.auth.models import User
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
    user_id = data.id
    print("AUTH: Обрабатывается get_user_by_id для такого id:", user_id)
    user = await db.get(User, user_id)
    if not user:
        raise HTTPException(HTTP_400_BAD_REQUEST, "User not found")
    if not user.is_active:
        raise HTTPException(HTTP_400_BAD_REQUEST, "User is inactive")
    return user


async def get_users(
    db: AsyncSession = Depends(get_db),
    params: UserQueryParams = Depends(),
):
    """
    Retrieves a paginated list of users from the database based on query parameters.
    Supports filtering by username, active status, superuser status, and sorting.
    """
    query = select(User)

    if params.username:
        query = query.where(User.username.ilike(f"%{params.username}%"))
    if params.is_active is not None:
        query = query.where(User.is_active == params.is_active)
    if params.is_superuser is not None:
        query = query.where(User.is_superuser == params.is_superuser)

    if params.sort:
        sort_field, sort_order = params.sort.split(":")
        order_by = getattr(User, sort_field)
        if sort_order == "asc":
            query = query.order_by(order_by.asc())
        else:
            query = query.order_by(order_by.desc())

    result = await db.execute(query)
    items = result.scalars().all()

    paginated_items = paginate(items, Params(page=params.page, size=params.size))
    return paginated_items


async def update_user_by_id(
    data: UserUpdate,
    db: AsyncSession = Depends(get_db),
):
    """Update the currently authenticated user's details, such as password or username."""
    user_id = data.id
    print("AUTH: Обрабатывается update_user_by_id для такого id:", user_id)
    user = await db.get(User, user_id)
    changes_made = False
    if data.username:
        user.username = data.username
        changes_made = True
    if changes_made:
        await db.commit()
        await db.refresh(user)
    return user


async def delete_user_by_id(
    data: UserIDRequest,
    db: AsyncSession = Depends(get_db),
):
    """Deletes a user by their ID from the database and commits the transaction."""
    user_id = data.id
    print("AUTH: Обрабатывается delete_user_by_id для такого id:", user_id)
    user = await db.get(User, user_id)
    await db.delete(user)
    await db.commit()
    return {"message": "User deleted"}
