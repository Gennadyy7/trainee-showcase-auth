from sqlalchemy.ext.asyncio import AsyncSession


class BaseRepository:
    def __init__(self, db: AsyncSession):
        """
        Initialize the repository with a database session.
        """
        self.db = db

    async def commit(self):
        """
        Commit the current database transaction.
        """
        await self.db.commit()

    async def refresh(self, entity):
        """
        Refresh the state of the given entity from the database.
        """
        await self.db.refresh(entity)
