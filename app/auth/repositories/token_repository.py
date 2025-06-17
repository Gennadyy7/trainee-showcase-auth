import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select

from app.auth.models import EmailConfirmationToken, PasswordResetToken
from app.core.repository import BaseRepository


class TokenRepository(BaseRepository):
    async def create_email_token(self, user_id: str, expire_hours: int) -> str:
        """
        Create and return a new email confirmation token for the given user.
        """
        token = str(uuid.uuid4())
        expires_at = datetime.now(UTC) + timedelta(hours=expire_hours)
        token_obj = EmailConfirmationToken(user_id=user_id, token=token, expires_at=expires_at)
        self.db.add(token_obj)
        await self.commit()
        return token

    async def get_email_token(self, token: str) -> EmailConfirmationToken | None:
        """
        Retrieve an email confirmation token by its value.
        """
        result = await self.db.execute(
            select(EmailConfirmationToken).where(EmailConfirmationToken.token == token)
        )
        return result.scalars().first()

    async def delete_token(self, token: EmailConfirmationToken) -> None:
        """
        Delete the specified email confirmation token.
        """
        await self.db.delete(token)
        await self.commit()

    async def create_password_reset_token(self, user_id: str, expire_hours: int = 24) -> str:
        """
        Create and return a password reset token for the given user.
        """
        token = str(uuid.uuid4())
        reset_token = PasswordResetToken(
            user_id=user_id,
            token=token,
            expires_at=datetime.now(UTC) + timedelta(hours=expire_hours),
        )
        self.db.add(reset_token)
        await self.commit()
        return token

    async def get_password_reset_token(self, token: str) -> PasswordResetToken | None:
        """
        Retrieve a password reset token by its value.
        """
        result = await self.db.execute(
            select(PasswordResetToken).where(PasswordResetToken.token == token).limit(1)
        )
        return result.scalars().first()

    async def delete_password_reset_token(self, token: PasswordResetToken) -> None:
        """
        Delete the specified password reset token.
        """
        await self.db.delete(token)
        await self.commit()

    async def delete_user_confirmation_tokens(self, user_id: str) -> None:
        """
        Delete all email confirmation tokens associated with the given user.
        """
        await self.db.execute(
            delete(EmailConfirmationToken).where(EmailConfirmationToken.user_id == user_id)
        )
        await self.commit()
