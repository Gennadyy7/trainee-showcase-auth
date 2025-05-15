# import uuid
# from datetime import UTC, datetime, timedelta
# from unittest.mock import AsyncMock, MagicMock
#
# import pytest
# from sqlalchemy import delete, select
# from sqlalchemy.ext.asyncio import AsyncSession
#
# from app.auth.models import EmailConfirmationToken, PasswordResetToken, User
# from app.auth.schemas import UserCreate
# from app.auth.services import (
#     authenticate_user,
#     initiate_password_reset,
#     register_user,
#     resend_verification_email,
#     reset_password,
#     verify_user_email,
# )
# from app.core.aws_ses import send_password_reset_email, send_verification_email
# from app.core.config import settings
# from app.core.security import get_password_hash, verify_password
#
#
# @pytest.fixture
# def mock_db_session():
#     """Provides a pre-configured mock of SQLAlchemy AsyncSession for testing."""
#     mock = AsyncMock(spec=AsyncSession)
#     mock.execute = AsyncMock()
#     mock.execute.return_value.scalars = MagicMock()
#     mock.execute.return_value.scalars.return_value.first = AsyncMock(return_value=None)
#     mock.commit = AsyncMock()
#     mock.refresh = AsyncMock()
#     return mock
#
#
# @pytest.mark.asyncio
# async def test_register_user_creates_user_and_token(mock_db_session):
#     """Test user registration creates a user and
#     confirmation token, and sends verification email."""
#     user_data = UserCreate(email="test@example.com", username="testuser", password="Test1234")
#     background_tasks = MagicMock()
#
#     mock_result = MagicMock()
#     mock_result.scalars.return_value.first.return_value = None
#     mock_db_session.execute.return_value = mock_result
#
#     result = await register_user(mock_db_session, user_data, background_tasks)
#
#     assert mock_db_session.add.call_count == 2
#
#     assert mock_db_session.commit.await_count == 2
#
#     mock_db_session.refresh.assert_awaited_once()
#
#     assert isinstance(result, User)
#     assert result.email == user_data.email
#     assert result.username == user_data.username
#     assert not result.is_active
#
#
# @pytest.mark.asyncio
# async def test_verify_user_email_success(mock_db_session):
#     """Test successful email verification activates user and removes confirmation token."""
#     user = User(id=uuid.uuid4(), email="test@example.com", is_active=False, confirmed_at=None)
#     token = "valid_token"
#     confirmation_token = EmailConfirmationToken(
#         user_id=user.id, token=token, expires_at=datetime.now(UTC) + timedelta(hours=1)
#     )
#
#     mock_result = MagicMock()
#     mock_result.scalars.return_value.first.return_value = confirmation_token
#     mock_db_session.execute = AsyncMock(return_value=mock_result)
#     mock_db_session.get = AsyncMock(return_value=user)
#
#     await verify_user_email(mock_db_session, token)
#
#     assert user.is_active is True
#     assert user.confirmed_at is not None
#     mock_db_session.delete.assert_called_once_with(confirmation_token)
#     mock_db_session.commit.assert_awaited()
#
#
# @pytest.mark.asyncio
# async def test_authenticate_user_success(mock_db_session):
#     """Test successful user authentication with valid credentials updates last_login."""
#     user = User(
#         id=uuid.uuid4(),
#         email="test@example.com",
#         password_hash=get_password_hash("Test1234"),
#         is_active=True,
#     )
#     mock_result = MagicMock()
#     mock_result.scalars.return_value.first.return_value = user
#     mock_db_session.execute.return_value = mock_result
#
#     result = await authenticate_user(mock_db_session, "test@example.com", "Test1234")
#
#     assert result == user
#     assert result.last_login is not None
#     mock_db_session.commit.assert_awaited_once()
#
#
# @pytest.mark.asyncio
# async def test_initiate_password_reset_success(mock_db_session):
#     """Test password reset initiation generates token and sends reset email for active user."""
#     email = "user@example.com"
#     user = User(id=uuid.uuid4(), email=email, is_active=True)
#     mock_result = MagicMock()
#     mock_result.scalars.return_value.first.return_value = user
#     mock_db_session.execute.return_value = mock_result
#     background_tasks = MagicMock()
#
#     await initiate_password_reset(email, mock_db_session, background_tasks)
#
#     mock_db_session.add.assert_called_once()
#     added_token = mock_db_session.add.call_args[0][0]
#     assert isinstance(added_token, PasswordResetToken)
#     assert added_token.user_id == user.id
#     assert added_token.expires_at > datetime.now(UTC)
#
#     reset_link = (
#         f"{settings.AUTH_SERVICE_URL}/auth/reset-password/confirm?token={added_token.token}"
#     )
#     background_tasks.add_task.assert_called_once_with(
#         send_password_reset_email, email, reset_link
#     )
#
#     mock_db_session.commit.assert_awaited_once()
#
#
# @pytest.mark.asyncio
# async def test_reset_password_success(mock_db_session):
#     """Test valid password reset updates password hash and removes reset token."""
#     user = User(id=uuid.uuid4(), password_hash="old_hash")
#     token = "valid_token"
#     expires_at = datetime.now(UTC) + timedelta(hours=1)
#     reset_token = PasswordResetToken(user_id=user.id, token=token, expires_at=expires_at)
#
#     mock_result = MagicMock()
#     mock_result.scalars.return_value.first.return_value = reset_token
#     mock_db_session.execute.return_value = mock_result
#     mock_db_session.get.return_value = user
#
#     new_password = "NewPass123!"
#
#     result = await reset_password(token, new_password, mock_db_session)
#
#     assert result.password_hash != "old_hash"
#     assert verify_password(new_password, result.password_hash)
#
#     mock_db_session.delete.assert_called_once_with(reset_token)
#     mock_db_session.commit.assert_awaited_once()
#
#
# @pytest.mark.asyncio
# async def test_resend_verification_email_success(mock_db_session):
#     """Test resending verification email
#     deletes old tokens and creates new confirmation token."""
#     user = User(id=uuid.uuid4(), email="test@example.com", is_active=False)
#
#     mock_select_result = MagicMock()
#     mock_select_result.scalars.return_value.first.return_value = user
#
#     mock_delete_result = MagicMock()
#
#     mock_db_session.execute.side_effect = [mock_select_result, mock_delete_result]
#
#     background_tasks = MagicMock()
#
#     await resend_verification_email(user.email, mock_db_session, background_tasks)
#
#     calls = mock_db_session.execute.call_args_list
#     assert len(calls) == 2
#
#     actual_select = calls[0].args[0]
#     expected_select = select(User).where(User.email == user.email)
#     assert str(actual_select) == str(expected_select)
#
#     actual_delete = calls[1].args[0]
#     expected_delete = delete(EmailConfirmationToken).where(
#         EmailConfirmationToken.user_id == user.id
#     )
#     assert str(actual_delete) == str(expected_delete)
#
#     added_token = mock_db_session.add.call_args[0][0]
#     assert isinstance(added_token, EmailConfirmationToken)
#     assert added_token.user_id == user.id
#     assert added_token.expires_at > datetime.now(UTC)
#
#     verification_link = f"{settings.AUTH_SERVICE_URL}/auth/verify/{added_token.token}"
#     background_tasks.add_task.assert_called_once_with(
#         send_verification_email, user.email, verification_link
#     )
#
#     mock_db_session.commit.assert_awaited_once()
