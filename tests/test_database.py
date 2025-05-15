# from unittest.mock import AsyncMock, MagicMock
#
# import pytest
# from sqlalchemy.ext.asyncio import AsyncSession
#
# from app.core.database import get_db
#
#
# @pytest.fixture
# def mock_sessionmaker(mocker):
#     """Create mock database session for testing context management."""
#     mock_session = AsyncMock(spec=AsyncSession)
#     mock_async_exit = AsyncMock()
#     mock_async_exit.return_value = False
#
#     mock_ctx_manager = MagicMock()
#     mock_ctx_manager.__aenter__ = AsyncMock(return_value=mock_session)
#     mock_ctx_manager.__aexit__ = mock_async_exit
#
#     mock_sessionmaker = mocker.patch("app.core.database.AsyncSessionLocal")
#     mock_sessionmaker.return_value = mock_ctx_manager
#     return mock_session, mock_async_exit
#
#
# @pytest.mark.asyncio
# async def test_get_db_yields_session_and_closes(mock_sessionmaker):
#     """Test that get_db yields a session and closes it properly."""
#     mock_session, mock_async_exit = mock_sessionmaker
#     db_gen = get_db()
#
#     session = await db_gen.__anext__()
#     assert session == mock_session, "Should yield the mock session"
#
#     with pytest.raises(StopAsyncIteration):
#         await db_gen.__anext__()
#
#     mock_async_exit.assert_awaited_once()
