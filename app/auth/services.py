import asyncio
from datetime import UTC, datetime

from fastapi import Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.status import HTTP_400_BAD_REQUEST, HTTP_401_UNAUTHORIZED

from app.auth.models import User
from app.auth.repositories.token_repository import TokenRepository
from app.auth.repositories.user_repository import UserRepository
from app.auth.schemas import (
    EmailRequest,
    PasswordResetConfirm,
    TokenRefreshRequest,
    UserCreate,
    UserLogin,
)
from app.core.aws_ses import send_password_reset_email, send_verification_email
from app.core.config import settings
from app.core.database import get_db
from app.core.redis_setup import redis_client
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    get_password_hash,
)


async def register_user(
    user_data: UserCreate,
    db: AsyncSession = Depends(get_db),
) -> User:
    """Register a new user, create an email confirmation token, and send a verification email."""
    user_repo = UserRepository(db)
    token_repo = TokenRepository(db)

    if await user_repo.get_by_email(user_data.email):
        raise HTTPException(HTTP_400_BAD_REQUEST, "Email is already registered")

    user = await user_repo.create(
        email=user_data.email,
        username=user_data.username,
        password_hash=get_password_hash(user_data.password),
    )

    token = await token_repo.create_email_token(
        user_id=user.id, expire_hours=settings.EMAIL_TOKEN_EXPIRE_HOURS
    )

    verification_link = f"{settings.CORE_SERVICE_URL}{settings.TOKEN_VERIFICATION_PATH}{token}/"
    asyncio.create_task(send_verification_email(user.email, verification_link))

    return user


async def verify_user_email(token: str, db: AsyncSession = Depends(get_db)):
    """Verify a user's email using the provided token and activate the user account."""
    token_repo = TokenRepository(db)
    user_repo = UserRepository(db)

    confirmation_token = await token_repo.get_email_token(token)
    if not confirmation_token:
        raise HTTPException(HTTP_400_BAD_REQUEST, "Invalid token")

    if confirmation_token.expires_at < datetime.now(UTC):
        raise HTTPException(HTTP_400_BAD_REQUEST, "The token has expired")

    user = await user_repo.get_by_id(confirmation_token.user_id)
    if not user:
        raise HTTPException(HTTP_400_BAD_REQUEST, "User not found")

    await user_repo.activate_user(user)
    await token_repo.delete_token(confirmation_token)


async def service_login(
    credentials: UserLogin,
    db: AsyncSession = Depends(get_db),
):
    """Authenticate a user and generate access and refresh tokens."""
    user_repo = UserRepository(db)
    user, error = await user_repo.authenticate(
        email=credentials.email, password=credentials.password
    )

    if error or not user:
        raise HTTPException(HTTP_401_UNAUTHORIZED, detail=error)

    return {
        "access_token": create_access_token({"sub": str(user.id)}),
        "refresh_token": await create_refresh_token({"sub": str(user.id)}),
        "token_type": "bearer",
    }


# async def authenticate_user(db: AsyncSession, email: str, password: str) -> Optional[User]:
#     """Authenticate a user by email and password, returning the user if valid."""
#     result = await db.execute(select(User).where(User.email == email))
#     user = result.scalars().first()
#
#     if not user:
#         raise HTTPException(status_code=HTTP_401_UNAUTHORIZED, detail="User not found")
#
#     if not user.is_active:
#         raise HTTPException(
#             status_code=HTTP_401_UNAUTHORIZED, detail="User is inactive (verify the user)"
#         )
#
#     if user and verify_password(password, user.password_hash):
#         user.last_login = datetime.now(UTC)
#         await db.commit()
#         return user
#     return None


async def service_refresh_token(data: TokenRefreshRequest):
    """Refresh access and refresh tokens using a valid refresh token."""
    try:
        payload = decode_token(data.refresh_token)
        user_id = payload["sub"]

        stored_token = await redis_client.get(f"refresh_token:{user_id}")
        if not stored_token or stored_token != data.refresh_token:
            raise HTTPException(HTTP_401_UNAUTHORIZED, "Invalid refresh token")

        await redis_client.delete(f"refresh_token:{user_id}")

        access_token = create_access_token({"sub": user_id})
        refresh_token = await create_refresh_token({"sub": user_id})

        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "bearer",
        }
    except Exception as exc:
        raise HTTPException(HTTP_401_UNAUTHORIZED, "Invalid refresh token") from exc


async def initiate_password_reset(
    data: EmailRequest,
    db: AsyncSession = Depends(get_db),
):
    """Initiate a password reset process by generating a token and sending a reset email."""
    token_repo = TokenRepository(db)
    user_repo = UserRepository(db)

    user = await user_repo.get_active_user_by_email(data.email)
    if not user:
        raise HTTPException(HTTP_400_BAD_REQUEST, "User not found or inactive")

    token = await token_repo.create_password_reset_token(user.id)
    reset_link = f"{settings.CORE_SERVICE_URL}{settings.PASSWORD_RESET_CONFIRM_PATH}{token}/"

    asyncio.create_task(send_password_reset_email(user.email, reset_link))


async def reset_password(data: PasswordResetConfirm, db: AsyncSession = Depends(get_db)):
    """Reset a user's password using a valid password reset token."""
    token_repo = TokenRepository(db)
    user_repo = UserRepository(db)

    reset_token = await token_repo.get_password_reset_token(data.token)
    if not reset_token:
        raise HTTPException(HTTP_400_BAD_REQUEST, "Invalid token")

    if reset_token.expires_at < datetime.now(UTC):
        raise HTTPException(HTTP_400_BAD_REQUEST, "Token expired")

    user = await user_repo.get_by_id(reset_token.user_id)
    if not user:
        raise HTTPException(HTTP_400_BAD_REQUEST, "User not found")

    await user_repo.update_password(user, get_password_hash(data.new_password))
    await token_repo.delete_password_reset_token(reset_token)


async def resend_verification_email(data: EmailRequest, db: AsyncSession = Depends(get_db)):
    """Resend verification token and delete the old token."""
    token_repo = TokenRepository(db)
    user_repo = UserRepository(db)

    user = await user_repo.get_by_email(data.email)
    if not user:
        raise HTTPException(HTTP_400_BAD_REQUEST, "User not found")
    if user.is_active:
        raise HTTPException(HTTP_400_BAD_REQUEST, "User already confirmed")

    await token_repo.delete_user_confirmation_tokens(user.id)
    token = await token_repo.create_email_token(
        user_id=user.id, expire_hours=settings.EMAIL_TOKEN_EXPIRE_HOURS
    )

    verification_link = f"{settings.CORE_SERVICE_URL}{settings.TOKEN_VERIFICATION_PATH}{token}/"
    asyncio.create_task(send_verification_email(user.email, verification_link))
