from datetime import UTC, datetime
from typing import Sequence
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio.session import AsyncSession

from app.auth.models import User
from app.core.security import verify_password


class UserRepository:
    @staticmethod
    async def get_by_id(db: AsyncSession, user_id) -> User | None:
        """
        Retrieve a user by their unique identifier.
        """
        return await db.get(User, user_id)

    @staticmethod
    async def get_by_email(db: AsyncSession, email: str) -> User | None:
        """
        Retrieve a user by their email address.
        """
        result = await db.execute(select(User).where(User.email == email))
        return result.scalars().first()

    @staticmethod
    async def create(db: AsyncSession, email: str, username: str, password_hash: str) -> User:
        """
        Create and return a new user with the given details.
        """
        user = User(email=email, username=username, password_hash=password_hash, is_active=False)
        db.add(user)
        try:
            await db.flush()
        except IntegrityError as e:
            if "uq_users_username" in str(e):
                raise ValueError("Username already exists") from e
            if "uq_users_email" in str(e):
                raise ValueError("Email already exists") from e
            raise
        await db.refresh(user)
        return user

    @staticmethod
    async def update_last_login(_db: AsyncSession, user: User) -> None:
        """
        Update the last login timestamp for the specified user.
        """
        user.last_login = datetime.now(UTC)

    @staticmethod
    async def activate_user(_db: AsyncSession, user: User) -> None:
        """
        Activate the specified user account and set confirmation timestamp.
        """
        user.is_active = True
        user.confirmed_at = datetime.now(UTC)

    @staticmethod
    async def authenticate(
        db: AsyncSession, email: str, password: str
    ) -> tuple[User | None, str | None]:
        """
        Authenticate a user by email and password. Returns the user and error message (if any).
        """
        user = await UserRepository.get_by_email(db, email)

        if not user:
            return None, "User not found"
        if not user.is_active:
            return None, "User is inactive"
        if not verify_password(password, user.password_hash):
            return None, "Invalid password"

        await UserRepository.update_last_login(db, user)
        return user, None

    @staticmethod
    async def get_active_user_by_email(db: AsyncSession, email: str) -> User | None:
        """
        Retrieve an active user by their email address.
        """
        result = await db.execute(
            select(User).where(User.email == email).where(User.is_active.is_(True))
        )
        return result.scalars().first()

    @staticmethod
    async def get_active_user_by_id(db: AsyncSession, user_id: UUID) -> User | None:
        """
        Retrieve an active user by their unique identifier.
        """
        user = await UserRepository.get_by_id(db, user_id)
        return user if user and user.is_active else None

    @staticmethod
    async def update_password(_db: AsyncSession, user: User, new_password_hash: str) -> None:
        """
        Update the password hash of the specified user.
        """
        user.password_hash = new_password_hash

    @staticmethod
    async def get_users_with_filters(
        db: AsyncSession,
        username: str | None = None,
        is_active: bool | None = None,
        is_superuser: bool | None = None,
        sort: str | None = None,
    ) -> Sequence[User]:
        """
        Retrieve users based on optional filters and sorting criteria.
        """
        query = select(User)

        if username:
            query = query.where(User.username.ilike(f"%{username}%"))
        if is_active is not None:
            query = query.where(User.is_active == is_active)
        if is_superuser is not None:
            query = query.where(User.is_superuser == is_superuser)

        if sort:
            sort_field, sort_order = sort.split(":")
            order_by = getattr(User, sort_field)
            if sort_order == "asc":
                query = query.order_by(order_by.asc())
            else:
                query = query.order_by(order_by.desc())

        result = await db.execute(query)
        return result.scalars().all()

    @staticmethod
    async def update_user(
        db: AsyncSession,
        user_id: UUID,
        username: str | None = None,
    ) -> type[User] | None:
        """
        Update the user's information if changes are provided.
        """
        user = await db.get(User, user_id)
        if not user:
            return None

        if username:
            user.username = username

        return user

    @staticmethod
    async def delete_user(db: AsyncSession, user_id: UUID) -> bool:
        """
        Delete the user with the specified ID. Returns success status.
        """
        user = await db.get(User, user_id)
        if not user:
            return False

        await db.delete(user)
        return True
