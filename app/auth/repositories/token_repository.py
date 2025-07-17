import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio.session import AsyncSession

from app.auth.models import EmailConfirmationToken, PasswordResetToken
from app.core.repository import BaseRepository


class TokenRepository(BaseRepository):
    @staticmethod
    async def create_email_token(db: AsyncSession, user_id: str, expire_hours: int) -> str:
        """
        Create and return a new email confirmation token for the given user.
        """
        token = str(uuid.uuid4())
        expires_at = datetime.now(UTC) + timedelta(hours=expire_hours)
        token_obj = EmailConfirmationToken(user_id=user_id, token=token, expires_at=expires_at)
        db.add(token_obj)
        return token

    @staticmethod
    async def get_email_token(db: AsyncSession, token: str) -> EmailConfirmationToken | None:
        """
        Retrieve an email confirmation token by its value.
        """
        result = await db.execute(
            select(EmailConfirmationToken).where(EmailConfirmationToken.token == token)
        )
        return result.scalars().first()

    @staticmethod
    async def delete_token(db: AsyncSession, token: EmailConfirmationToken) -> None:
        """
        Delete the specified email confirmation token.
        """
        await db.delete(token)

    @staticmethod
    async def create_password_reset_token(
        db: AsyncSession, user_id: str, expire_hours: int = 24
    ) -> str:
        """
        Create and return a password reset token for the given user.
        """
        token = str(uuid.uuid4())
        reset_token = PasswordResetToken(
            user_id=user_id,
            token=token,
            expires_at=datetime.now(UTC) + timedelta(hours=expire_hours),
        )
        db.add(reset_token)
        return token

    @staticmethod
    async def get_password_reset_token(db: AsyncSession, token: str) -> PasswordResetToken | None:
        """
        Retrieve a password reset token by its value.
        """
        result = await db.execute(
            select(PasswordResetToken).where(PasswordResetToken.token == token).limit(1)
        )
        return result.scalars().first()

    @staticmethod
    async def delete_password_reset_token(db: AsyncSession, token: PasswordResetToken) -> None:
        """
        Delete the specified password reset token.
        """
        await db.delete(token)

    @staticmethod
    async def delete_user_confirmation_tokens(db: AsyncSession, user_id: str) -> None:
        """
        Delete all email confirmation tokens associated with the given user.
        """
        await db.execute(
            delete(EmailConfirmationToken).where(EmailConfirmationToken.user_id == user_id)
        )
