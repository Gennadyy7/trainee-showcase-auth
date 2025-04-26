from fastapi import Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.status import HTTP_400_BAD_REQUEST

from app.auth.models import User
from app.auth.schemas import (
    UserIDRequest,
)
from app.core.database import get_db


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
