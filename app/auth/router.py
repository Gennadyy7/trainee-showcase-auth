from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.status import HTTP_201_CREATED, HTTP_401_UNAUTHORIZED

from app.auth import schemas
from app.auth.schemas import (
    EmailRequest,
    PasswordResetConfirm,
    TokenRefreshRequest,
    UserLogin,
)
from app.auth.services import (
    authenticate_user,
    initiate_password_reset,
    register_user,
    resend_verification_email,
    reset_password,
    verify_user_email,
)
from app.core.database import get_db
from app.core.redis_setup import redis_client
from app.core.security import create_access_token, create_refresh_token, decode_token

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/register", status_code=HTTP_201_CREATED)
async def register(
    user_data: schemas.UserCreate,
    db: AsyncSession = Depends(get_db),
    background_tasks: BackgroundTasks = BackgroundTasks(),
):
    """Register a new user and trigger email verification in the background."""
    return await register_user(db, user_data, background_tasks)


@router.get("/verify/{token}")
async def verify_email(token: str, db: AsyncSession = Depends(get_db)):
    """Verify a user's email address using the provided token."""
    return await verify_user_email(db, token)


@router.post("/login")
async def login(
    credentials: UserLogin,
    db: AsyncSession = Depends(get_db),
):
    """
    Authenticate a user and return access and refresh tokens upon successful login.
    """
    user = await authenticate_user(db, credentials.email, credentials.password)
    if not user:
        raise HTTPException(HTTP_401_UNAUTHORIZED, "Invalid credentials")

    access = create_access_token({"sub": str(user.id)})
    refresh = await create_refresh_token({"sub": str(user.id)})

    return {
        "access_token": access,
        "refresh_token": refresh,
        "token_type": "bearer",
    }


@router.post("/refresh")
async def refresh_token(data: TokenRefreshRequest):
    """
    Refresh access and refresh tokens using a valid refresh token.
    """
    try:
        payload = decode_token(data.refresh_token)
        user_id = payload["sub"]

        stored_token = await redis_client.get(f"refresh_token:{user_id}")
        if not stored_token or stored_token != data.refresh_token:
            raise HTTPException(401, "Invalid refresh token")

        await redis_client.delete(f"refresh_token:{user_id}")

        access_token = create_access_token({"sub": user_id})
        refresh_token = await create_refresh_token({"sub": user_id})

        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "bearer",
        }
    except Exception as exc:
        raise HTTPException(401, "Invalid refresh token") from exc


@router.post("/reset-password")
async def request_password_reset(
    data: EmailRequest,
    db: AsyncSession = Depends(get_db),
    background_tasks: BackgroundTasks = BackgroundTasks(),
):
    """Initiate password reset by sending a reset link to the user's email."""
    await initiate_password_reset(data.email, db, background_tasks)
    return {"message": "Reset instructions sent"}


@router.post("/reset-password/confirm")
async def confirm_password_reset(data: PasswordResetConfirm, db: AsyncSession = Depends(get_db)):
    """
    Confirm password reset by validating the reset token and updating the user's password.
    """
    return await reset_password(data.token, data.new_password, db)


@router.post("/resend-verification")
async def resend_verification(
    data: EmailRequest,
    db: AsyncSession = Depends(get_db),
    background_tasks: BackgroundTasks = BackgroundTasks(),
):
    """Resend verification token."""
    await resend_verification_email(data.email, db, background_tasks)
    return {"message": "Verification email resent"}
