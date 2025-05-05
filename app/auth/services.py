import asyncio
import uuid
from datetime import UTC, datetime, timedelta
from typing import Optional

from fastapi import Depends, HTTPException
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.status import HTTP_400_BAD_REQUEST, HTTP_401_UNAUTHORIZED

from app.auth.models import EmailConfirmationToken, PasswordResetToken, User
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
    verify_password,
)


async def register_user(
    user_data: UserCreate,
    db: AsyncSession = Depends(get_db),
) -> User:
    """Register a new user, create an email confirmation token, and send a verification email."""
    print("AUTH: Сообщение обрабатывается:", user_data)
    result = await db.execute(select(User).where(User.email == user_data.email))
    existing_user = result.scalars().first()
    if existing_user:
        raise HTTPException(HTTP_400_BAD_REQUEST, "Email is already registered")

    hashed_password = get_password_hash(user_data.password)

    user = User(
        email=user_data.email,
        username=user_data.username,
        password_hash=hashed_password,
        is_active=False,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)

    token = str(uuid.uuid4())
    expires_at = datetime.now(UTC) + timedelta(hours=settings.EMAIL_TOKEN_EXPIRE_HOURS)

    confirmation_token = EmailConfirmationToken(
        user_id=user.id, token=token, expires_at=expires_at
    )
    db.add(confirmation_token)
    await db.commit()

    verification_link = f"{settings.CORE_SERVICE_URL}{settings.TOKEN_VERIFICATION_PATH}{token}/"
    # background_tasks.add_task(send_verification_email, user.email, verification_link)
    asyncio.create_task(send_verification_email(user.email, verification_link))

    return user


async def verify_user_email(token: str, db: AsyncSession = Depends(get_db)):
    """Verify a user's email using the provided token and activate the user account."""
    result = await db.execute(
        select(EmailConfirmationToken).where(EmailConfirmationToken.token == token)
    )
    confirmation_token = result.scalars().first()

    if not confirmation_token:
        raise HTTPException(HTTP_400_BAD_REQUEST, "Invalid token")

    if confirmation_token.expires_at < datetime.now(UTC):
        raise HTTPException(HTTP_400_BAD_REQUEST, "The token has expired")

    user = await db.get(User, confirmation_token.user_id)
    if not user:
        raise HTTPException(HTTP_400_BAD_REQUEST, "User not found")

    user.is_active = True
    user.confirmed_at = datetime.now(UTC)

    await db.delete(confirmation_token)
    await db.commit()


async def service_login(
    credentials: UserLogin,
    db: AsyncSession = Depends(get_db),
):
    """Authenticate a user and generate access and refresh tokens."""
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


async def authenticate_user(db: AsyncSession, email: str, password: str) -> Optional[User]:
    """Authenticate a user by email and password, returning the user if valid."""
    result = await db.execute(select(User).where(User.email == email))
    user = result.scalars().first()

    if not user:
        raise HTTPException(status_code=HTTP_401_UNAUTHORIZED, detail="User not found")

    if not user.is_active:
        raise HTTPException(
            status_code=HTTP_401_UNAUTHORIZED, detail="User is inactive (verify the user)"
        )

    if user and verify_password(password, user.password_hash):
        user.last_login = datetime.now(UTC)
        await db.commit()
        return user
    return None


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
    email = data.email
    user = await db.execute(select(User).where(User.email == email))
    user = user.scalars().first()
    if user and user.is_active:
        token = str(uuid.uuid4())
        expires_at = datetime.now(UTC) + timedelta(hours=24)

        reset_token = PasswordResetToken(user_id=user.id, token=token, expires_at=expires_at)
        db.add(reset_token)
        await db.commit()

        reset_link = f"{settings.CORE_SERVICE_URL}{settings.PASSWORD_RESET_CONFIRM_PATH}{token}/"
        # background_tasks.add_task(send_password_reset_email, user.email, reset_link)
        asyncio.create_task(send_password_reset_email(user.email, reset_link))
    else:
        raise HTTPException(HTTP_400_BAD_REQUEST, "User not found or inactive")


async def reset_password(data: PasswordResetConfirm, db: AsyncSession = Depends(get_db)):
    """Reset a user's password using a valid password reset token."""
    token, new_password = data.token, data.new_password
    result = await db.execute(select(PasswordResetToken).where(PasswordResetToken.token == token))
    reset_token = result.scalars().first()

    if not reset_token:
        raise HTTPException(HTTP_400_BAD_REQUEST, "Invalid token")

    if reset_token.expires_at < datetime.now(UTC):
        raise HTTPException(HTTP_400_BAD_REQUEST, "Token expired")

    user = await db.get(User, reset_token.user_id)
    if not user:
        raise HTTPException(HTTP_400_BAD_REQUEST, "User not found")

    user.password_hash = get_password_hash(new_password)
    await db.delete(reset_token)
    await db.commit()


async def resend_verification_email(data: EmailRequest, db: AsyncSession = Depends(get_db)):
    """Resend verification token and delete the old token."""
    email = data.email
    user = await db.execute(select(User).where(User.email == email))
    user = user.scalars().first()
    if not user:
        raise HTTPException(HTTP_400_BAD_REQUEST, "User not found")
    if user.is_active:
        raise HTTPException(HTTP_400_BAD_REQUEST, "User already confirmed")

    await db.execute(
        delete(EmailConfirmationToken).where(EmailConfirmationToken.user_id == user.id)
    )

    token = str(uuid.uuid4())
    expires_at = datetime.now(UTC) + timedelta(hours=settings.EMAIL_TOKEN_EXPIRE_HOURS)
    new_token = EmailConfirmationToken(user_id=user.id, token=token, expires_at=expires_at)
    db.add(new_token)
    await db.commit()

    verification_link = f"{settings.CORE_SERVICE_URL}{settings.TOKEN_VERIFICATION_PATH}{token}/"
    # background_tasks.add_task(send_verification_email, user.email, verification_link)
    asyncio.create_task(send_verification_email(user.email, verification_link))
