from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select

from app.auth.models import User
from app.core.repository import BaseRepository
from app.core.security import verify_password


class UserRepository(BaseRepository):
    async def get_by_id(self, user_id) -> User | None:
        """
        Retrieve a user by their unique identifier.
        """
        return await self.db.get(User, user_id)

    async def get_by_email(self, email: str) -> User | None:
        """
        Retrieve a user by their email address.
        """
        result = await self.db.execute(select(User).where(User.email == email))
        return result.scalars().first()

    async def create(self, email: str, username: str, password_hash: str) -> User:
        """
        Create and return a new user with the given details.
        """
        user = User(email=email, username=username, password_hash=password_hash, is_active=False)
        self.db.add(user)
        await self.commit()
        await self.refresh(user)
        return user

    async def update_last_login(self, user: User) -> None:
        """
        Update the last login timestamp for the specified user.
        """
        user.last_login = datetime.now(UTC)
        await self.commit()

    async def activate_user(self, user: User) -> None:
        """
        Activate the specified user account and set confirmation timestamp.
        """
        user.is_active = True
        user.confirmed_at = datetime.now(UTC)
        await self.commit()

    async def authenticate(self, email: str, password: str) -> tuple[User | None, str | None]:
        """
        Authenticate a user by email and password. Returns the user and error message (if any).
        """
        user = await self.get_by_email(email)

        if not user:
            return None, "User not found"
        if not user.is_active:
            return None, "User is inactive"
        if not verify_password(password, user.password_hash):
            return None, "Invalid password"

        await self.update_last_login(user)
        return user, None

    async def get_active_user_by_email(self, email: str) -> User | None:
        """
        Retrieve an active user by their email address.
        """
        result = await self.db.execute(
            select(User).where(User.email == email).where(User.is_active.is_(True))
        )
        return result.scalars().first()

    async def get_active_user_by_id(self, user_id: UUID) -> User | None:
        """
        Retrieve an active user by their unique identifier.
        """
        user = await self.get_by_id(user_id)
        return user if user and user.is_active else None

    async def update_password(self, user: User, new_password_hash: str) -> None:
        """
        Update the password hash of the specified user.
        """
        user.password_hash = new_password_hash
        await self.commit()

    async def get_users_with_filters(
        self,
        username: str | None = None,
        is_active: bool | None = None,
        is_superuser: bool | None = None,
        sort: str | None = None,
    ) -> list[User]:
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

        result = await self.db.execute(query)
        return result.scalars().all()

    async def update_user(
        self,
        user_id: UUID,
        username: str | None = None,
    ) -> User | None:
        """
        Update the user's information if changes are provided.
        """
        user = await self.db.get(User, user_id)
        if not user:
            return None

        changes_made = False
        if username:
            user.username = username
            changes_made = True

        if changes_made:
            await self.commit()
            await self.refresh(user)
        return user

    async def delete_user(self, user_id: UUID) -> bool:
        """
        Delete the user with the specified ID. Returns success status.
        """
        user = await self.db.get(User, user_id)
        if not user:
            return False

        await self.db.delete(user)
        await self.commit()
        return True
