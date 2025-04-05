from fastapi import APIRouter, Depends
from fastapi_pagination import Page, paginate
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import User
from app.auth.schemas import RolePermissionRequest, UserResponse, UserUpdate
from app.core.database import get_db
from app.core.redis_setup import redis_client
from app.core.security import get_current_user, get_password_hash
from app.users.dependencies import SortQueryParams

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("/", response_model=Page[UserResponse])
async def get_users(
    _: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    params: SortQueryParams = Depends(),
    username: str | None = None,
    is_active: bool | None = None,
    is_superuser: bool | None = None,
):
    """Retrieve a paginated list of users with optional filtering and sorting."""
    query = select(User)

    if username:
        query = query.where(User.username.ilike(f"%{username}%"))
    if is_active is not None:
        query = query.where(User.is_active == is_active)
    if is_superuser is not None:
        query = query.where(User.is_superuser == is_superuser)

    sort_field, sort_order = params.sort.split(":")
    order_by = getattr(User, sort_field)
    if sort_order == "asc":
        query = query.order_by(order_by.asc())
    else:
        query = query.order_by(order_by.desc())

    result = await db.execute(query)
    return paginate(result.scalars().all())


@router.get("/me", response_model=UserResponse)
async def get_me(current_user: User = Depends(get_current_user)):
    """Retrieve the currently authenticated user's details."""
    return current_user


@router.put("/me", response_model=UserResponse)
async def update_me(
    update_data: UserUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Update the currently authenticated user's details, such as password or username."""
    changes_made = False
    if update_data.password:
        current_user.password_hash = get_password_hash(update_data.password)
        changes_made = True
    if update_data.username:
        current_user.username = update_data.username
        changes_made = True
    if changes_made:
        await db.commit()
        await db.refresh(current_user)
    return current_user


@router.delete("/me")
async def delete_me(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Delete the currently authenticated user's account."""
    await db.delete(current_user)
    await db.commit()
    return {"message": "User deleted"}


@router.post("/check-role-permission")
async def check_user_role(
    data: RolePermissionRequest,
    current_user: User = Depends(get_current_user),
):
    """Check if the user has permission as superuser or active."""
    match data.role:
        case "is_superuser":
            result = current_user.is_superuser
        case "is_active":
            result = current_user.is_active
        case _:
            result = False
    return {"has_role_permission": result}


@router.post("/logout")
async def logout(current_user: User = Depends(get_current_user)):
    """
    Log out the user by deleting their refresh token from Redis.
    """
    await redis_client.delete(f"refresh_token:{current_user.id}")
    return {"message": "Successfully logged out"}
