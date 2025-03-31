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
    """Authenticate a user and return access and refresh tokens."""
    user = await authenticate_user(db, credentials.email, credentials.password)
    if not user:
        raise HTTPException(HTTP_401_UNAUTHORIZED, "Invalid credentials")

    return {
        "access_token": create_access_token({"sub": str(user.id)}),
        "refresh_token": create_refresh_token({"sub": str(user.id)}),
        "token_type": "bearer",
    }


@router.post("/refresh")
async def refresh_token(data: TokenRefreshRequest):
    """Generate a new access token using a valid refresh token."""
    try:
        payload = decode_token(data.refresh_token)
        if payload["token_type"] != "refresh":
            raise HTTPException(400, "Invalid token type")
        user_id = payload["sub"]
        return {
            "access_token": create_access_token({"sub": user_id}),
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
    """Reset user's password using a valid reset token."""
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
