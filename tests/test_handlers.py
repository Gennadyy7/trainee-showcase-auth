import uuid
from datetime import UTC, datetime, timedelta, timezone
from unittest import mock
from unittest.mock import MagicMock
from uuid import UUID

import pytest

from app.auth.models import EmailConfirmationToken, PasswordResetToken, User
from app.core.config import settings


@pytest.mark.asyncio
async def test_user_creation_handler(
    mock_db,
    mock_ses,
    run_consumer,
):
    """Tests user creation flow including email verification sending."""
    mock_result = MagicMock()
    mock_result.scalars.return_value.first.return_value = None
    mock_db.execute.return_value = mock_result

    message = {
        "event_type": "USER_CREATION_REQUEST",
        "email": "test@example.com",
        "username": "testuser",
        "password": "12345678",
        "request_id": "test-request-id",
    }

    send_message_mock = await run_consumer(message)

    mock_db.execute.assert_awaited()
    assert mock_db.add.call_count >= 1
    mock_db.commit.assert_awaited()
    mock_db.refresh.assert_awaited()

    assert mock_ses.call_count == 1
    email_arg, link_arg = mock_ses.call_args[0]
    assert email_arg == "test@example.com"
    assert "/verify_email/" in link_arg

    send_message_mock.assert_awaited_once_with(
        topic=settings.KAFKA_AUTH_TO_CORE_TOPIC,
        message={
            "event_type": "USER_CREATED",
            "user_id": mock.ANY,
            "avatar_url": None,
        },
    )


@pytest.mark.asyncio
async def test_verify_email_handler(
    mock_db,
    mock_ses,  # pylint: disable=unused-argument
    run_consumer,
):
    """Tests email verification process with valid confirmation token."""
    user_id = "5808afde-2785-4339-9746-70715f634db1"
    token = "ec19ba0c-abeb-44f0-b2a1-d9d86a01efbf"

    confirmation_token_mock = MagicMock(spec=EmailConfirmationToken)
    confirmation_token_mock.expires_at = datetime.now(timezone.utc) + timedelta(hours=1)
    confirmation_token_mock.user_id = user_id

    user_mock = MagicMock(spec=User)
    user_mock.is_active = False
    user_mock.confirmed_at = None

    mock_result = MagicMock()
    mock_result.scalars.return_value.first.return_value = confirmation_token_mock
    mock_db.execute.return_value = mock_result
    mock_db.get.return_value = user_mock

    message = {
        "event_type": "VERIFY_EMAIL_REQUEST",
        "token": token,
        "request_id": "test-request-id",
    }

    send_message_mock = await run_consumer(message)

    call_args = mock_db.execute.call_args_list[0]
    query = call_args.args[0]
    compiled_query = str(query.compile(compile_kwargs={"literal_binds": True}))
    assert f"email_confirmation_tokens.token = '{token}'" in compiled_query

    assert user_mock.is_active is True
    assert user_mock.confirmed_at is not None
    mock_db.delete.assert_awaited_once_with(confirmation_token_mock)
    mock_db.commit.assert_awaited()

    send_message_mock.assert_awaited_once_with(
        topic=settings.KAFKA_AUTH_TO_CORE_TOPIC,
        message={
            "event_type": "USER_EMAIL_VERIFIED",
            "detail": "The user's mail has been verified successfully.",
        },
    )


@pytest.mark.asyncio
async def test_login_handler(
    mock_db,
    run_consumer,
    mock_auth_services,
    mock_pwd_context,  # pylint: disable=unused-argument
):
    """Tests user login flow including token generation."""
    email = "test@example.com"
    password = "12345678"
    user_id = "5808afde-2785-4339-9746-70715f634db1"

    user_mock = MagicMock(spec=User)
    user_mock.is_active = True
    user_mock.password_hash = "fake_hashed_password"
    user_mock.id = user_id

    mock_result = MagicMock()
    mock_result.scalars.return_value.first.return_value = user_mock
    mock_db.execute.return_value = mock_result

    mock_auth_services.verify_password.return_value = True
    mock_auth_services.create_access_token.return_value = "fake-access-token"
    mock_auth_services.create_refresh_token.return_value = "fake-refresh-token"

    message = {
        "event_type": "LOGIN_REQUEST",
        "email": email,
        "password": password,
        "request_id": "test-request-id",
    }

    send_message_mock = await run_consumer(message)

    call_args = mock_db.execute.call_args_list[0]
    query = call_args.args[0]
    compiled_query = str(query.compile(compile_kwargs={"literal_binds": True}))
    assert f"users.email = '{email}'" in compiled_query

    assert user_mock.last_login is not None
    assert (datetime.now(timezone.utc) - user_mock.last_login).total_seconds() < 1
    mock_db.commit.assert_awaited()

    mock_auth_services.create_access_token.assert_called_once_with({"sub": user_id})
    mock_auth_services.create_refresh_token.assert_awaited_once_with({"sub": user_id})

    send_message_mock.assert_awaited_once_with(
        topic=settings.KAFKA_AUTH_TO_CORE_TOPIC,
        message={
            "event_type": "USER_AUTHORIZATION_SUCCESSFUL",
            "detail": "User authorization was successful.",
            "access_token": "fake-access-token",
            "refresh_token": "fake-refresh-token",
            "token_type": "bearer",
        },
    )


@pytest.mark.asyncio
async def test_refresh_token_handler(
    mock_db,  # pylint: disable=unused-argument
    mock_redis,
    run_consumer,
    mock_auth_services,
):
    """Tests refresh token flow with token validation and new token generation."""
    user_id = "5808afde-2785-4339-9746-70715f634db1"
    old_refresh_token = "old-refresh-token"
    new_access_token = "new-access-token"
    new_refresh_token = "new-refresh-token"
    mock_auth_services.decode_token.return_value = {"sub": user_id}
    mock_redis.get.return_value = old_refresh_token
    mock_auth_services.create_access_token.return_value = new_access_token
    mock_auth_services.create_refresh_token.return_value = new_refresh_token

    message = {
        "event_type": "TOKEN_REFRESH_REQUEST",
        "refresh_token": old_refresh_token,
        "request_id": "test-request-id",
    }

    send_message_mock = await run_consumer(message)

    mock_auth_services.decode_token.assert_called_once_with("old-refresh-token")
    mock_redis.get.assert_awaited_once_with(f"refresh_token:{user_id}")
    mock_redis.delete.assert_awaited_once_with(f"refresh_token:{user_id}")

    send_message_mock.assert_awaited_once_with(
        topic=settings.KAFKA_AUTH_TO_CORE_TOPIC,
        message={
            "event_type": "TOKEN_REFRESH_SUCCESSFUL",
            "detail": "User token refreshing was successful.",
            "access_token": new_access_token,
            "refresh_token": new_refresh_token,
            "token_type": "bearer",
        },
    )


@pytest.mark.asyncio
async def test_password_reset_handler(
    mock_db,
    run_consumer,
    mock_auth_services,
):
    """Tests password reset initiation including reset token generation."""
    email = "test@example.com"
    user_id = "5808afde-2785-4339-9746-70715f634db1"

    user_mock = MagicMock()
    user_mock.is_active = True
    user_mock.id = user_id
    user_mock.email = email

    result_mock = MagicMock()
    result_mock.scalars.return_value.first.return_value = user_mock
    mock_db.execute.return_value = result_mock

    message = {
        "event_type": "PASSWORD_RESET_REQUEST",
        "email": email,
        "request_id": "test-request-id",
    }

    send_message_mock = await run_consumer(message)

    mock_db.execute.assert_awaited_once()
    query = mock_db.execute.call_args_list[0].args[0]
    compiled_query = str(query.compile(compile_kwargs={"literal_binds": True}))
    assert f"users.email = '{email}'" in compiled_query

    mock_db.add.assert_called()
    added_token = mock_db.add.call_args_list[0].args[0]
    assert isinstance(added_token, PasswordResetToken)
    assert UUID(added_token.token)
    assert added_token.user_id == user_id

    mock_db.commit.assert_awaited()

    mock_auth_services.send_password_reset_email.assert_called_once_with(email, mock.ANY)

    send_message_mock.assert_awaited_once_with(
        topic=settings.KAFKA_AUTH_TO_CORE_TOPIC,
        message={
            "event_type": "PASSWORD_RESET_INITIATED",
            "detail": (
                "The token for resetting the user password "
                "has been generated and sent to the mail."
            ),
        },
    )


@pytest.mark.asyncio
async def test_password_reset_confirm_handler(
    mock_db,
    run_consumer,
    mock_auth_services,
):
    """Tests password reset confirmation with token validation."""
    token = "valid-reset-token"
    new_password = "new-secure-password"
    user_id = "5808afde-2785-4339-9746-70715f634db1"

    reset_token_mock = MagicMock(spec=PasswordResetToken)
    reset_token_mock.expires_at = datetime.now(UTC) + timedelta(hours=1)
    reset_token_mock.user_id = user_id

    result_mock = MagicMock()
    result_mock.scalars.return_value.first.return_value = reset_token_mock
    mock_db.execute.return_value = result_mock

    user_mock = MagicMock(spec=User)
    user_mock.id = user_id
    mock_db.get.return_value = user_mock
    mock_auth_services.get_password_hash.return_value = "hashed_new_password"

    message = {
        "event_type": "PASSWORD_RESET_CONFIRM_REQUEST",
        "token": token,
        "new_password": new_password,
        "request_id": "test-request-id",
    }

    send_message_mock = await run_consumer(message)

    mock_db.execute.assert_awaited_once()
    query = mock_db.execute.call_args_list[0].args[0]
    compiled_query = str(query.compile(compile_kwargs={"literal_binds": True}))
    assert f"password_reset_tokens.token = '{token}'" in compiled_query

    mock_db.get.assert_awaited_once_with(User, user_id)
    assert user_mock.password_hash == "hashed_new_password"

    mock_db.delete.assert_awaited_once_with(reset_token_mock)
    mock_db.commit.assert_awaited()

    send_message_mock.assert_awaited_once_with(
        topic=settings.KAFKA_AUTH_TO_CORE_TOPIC,
        message={
            "event_type": "PASSWORD_RESET_COMPLETED",
            "detail": "The user's password has been successfully changed.",
        },
    )


@pytest.mark.asyncio
async def test_resend_verification_handler(
    mock_db, mock_ses, run_consumer, mock_auth_services
):  # pylint: disable=unused-argument
    """Tests resending verification email flow."""
    email = "test@example.com"
    user_id = uuid.UUID("5808afde-2785-4339-9746-70715f634db1")

    user_mock = MagicMock(spec=User)
    user_mock.id = user_id
    user_mock.email = email
    user_mock.is_active = False

    mock_result = MagicMock()
    mock_result.scalars.return_value.first.return_value = user_mock
    mock_db.execute.return_value = mock_result

    message = {
        "event_type": "RESEND_VERIFICATION_REQUEST",
        "email": email,
        "request_id": "test-request-id",
    }

    send_message_mock = await run_consumer(message)

    user_query = mock_db.execute.call_args_list[0].args[0]
    compiled_query = str(user_query.compile(compile_kwargs={"literal_binds": True}))
    assert f"WHERE users.email = '{email}'" in compiled_query

    delete_query = mock_db.execute.call_args_list[1].args[0]
    compiled_query = str(delete_query.compile(compile_kwargs={"literal_binds": True}))
    assert (
        f"WHERE email_confirmation_tokens.user_id = '{str(user_id).replace("-", "")}'"
        in compiled_query
    )

    mock_db.add.assert_called_once()
    added_token = mock_db.add.call_args[0][0]
    assert isinstance(added_token, EmailConfirmationToken)
    assert added_token.user_id == user_id
    assert UUID(added_token.token)

    mock_db.commit.assert_awaited()

    mock_ses.assert_called_once()
    sent_email, sent_link = mock_ses.call_args[0]
    assert sent_email == email
    assert f"{settings.TOKEN_VERIFICATION_PATH}{added_token.token}/" in sent_link

    send_message_mock.assert_awaited_once_with(
        topic=settings.KAFKA_AUTH_TO_CORE_TOPIC,
        message={
            "event_type": "RESEND_VERIFICATION_COMPLETED",
            "detail": "Re-sending the verification email was successful.",
        },
    )


@pytest.mark.asyncio
async def test_authentication_handler(
    mock_db,
    mock_redis,  # pylint: disable=unused-argument
    run_consumer,
    mock_security_services,
):
    """Tests user authentication with access token validation."""
    user_id = "5808afde-2785-4339-9746-70715f634db1"
    token = "valid-access-token"

    user_mock = MagicMock(spec=User)
    user_mock.id = UUID(user_id)
    user_mock.is_superuser = False
    user_mock.is_active = True

    mock_security_services.decode_token.return_value = {"sub": user_id}
    mock_db.get.return_value = user_mock

    message = {
        "event_type": "AUTHENTICATION_REQUEST",
        "token": token,
        "request_id": "test-request-id",
    }

    send_message_mock = await run_consumer(message)

    mock_security_services.decode_token.assert_called_once_with(token)

    mock_db.get.assert_awaited_once_with(User, user_id)

    send_message_mock.assert_awaited_once_with(
        topic=settings.KAFKA_AUTH_TO_CORE_TOPIC,
        message={
            "event_type": "AUTHENTICATION_COMPLETED",
            "user_id": user_id,
            "is_superuser": False,
            "detail": "The user has successfully authenticated.",
        },
    )


@pytest.mark.asyncio
async def test_get_user_handler(mock_db, run_consumer):
    """Tests fetching single user details."""
    user_id = "5808afde-2785-4339-9746-70715f634db1"

    user_mock = MagicMock(spec=User)
    user_mock.id = UUID(user_id)
    user_mock.email = "test@example.com"
    user_mock.username = "testuser"
    user_mock.is_active = True
    user_mock.is_superuser = False
    user_mock.created_at = datetime.now(timezone.utc)
    user_mock.last_login = datetime.now(timezone.utc)

    mock_db.get.return_value = user_mock

    message = {
        "event_type": "GET_USER_REQUEST",
        "user_id": user_id,
        "request_id": "test-request-id",
    }

    send_message_mock = await run_consumer(message)

    mock_db.get.assert_awaited_once_with(User, UUID(user_id))

    send_message_mock.assert_awaited_once_with(
        topic=settings.KAFKA_AUTH_TO_CORE_TOPIC,
        message={
            "event_type": "GET_USER_COMPLETED",
            "id": user_id,
            "email": "test@example.com",
            "username": "testuser",
            "is_active": True,
            "is_superuser": False,
            "created_at": mock.ANY,
            "confirmed_at": mock.ANY,
            "last_login": mock.ANY,
        },
    )


@pytest.mark.asyncio
async def test_get_users_handler(mock_db, run_consumer):
    """Tests fetching paginated list of users."""
    user1 = MagicMock(spec=User)
    user1.id = UUID("5808afde-2785-4339-9746-70715f634db1")
    user1.username = "user1"
    user1.is_active = True
    user1.is_superuser = False
    user1.email = "test1@example.com"

    user2 = MagicMock(spec=User)
    user2.id = UUID("6808afde-2785-4339-9746-70715f634db1")
    user2.username = "user2"
    user2.is_active = True
    user2.is_superuser = True
    user2.email = "test2@example.com"

    mock_result = MagicMock()
    mock_result.scalars.return_value.all.return_value = [user1, user2]
    mock_db.execute.return_value = mock_result

    message = {
        "event_type": "GET_USERS_REQUEST",
        "page": 1,
        "size": 10,
        "request_id": "test-request-id",
    }

    send_message_mock = await run_consumer(message)

    mock_db.execute.assert_awaited_once()

    send_message_mock.assert_awaited_once_with(
        topic=settings.KAFKA_AUTH_TO_CORE_TOPIC,
        message={
            "event_type": "GET_USERS_COMPLETED",
            "page": 1,
            "size": 10,
            "total": 2,
            "users": [
                {
                    "id": "5808afde-2785-4339-9746-70715f634db1",
                    "email": "test1@example.com",
                    "username": "user1",
                    "is_active": True,
                    "is_superuser": False,
                    "created_at": mock.ANY,
                    "confirmed_at": mock.ANY,
                    "last_login": mock.ANY,
                },
                {
                    "id": "6808afde-2785-4339-9746-70715f634db1",
                    "email": "test2@example.com",
                    "username": "user2",
                    "is_active": True,
                    "is_superuser": True,
                    "created_at": mock.ANY,
                    "confirmed_at": mock.ANY,
                    "last_login": mock.ANY,
                },
            ],
        },
    )


@pytest.mark.asyncio
async def test_update_user_handler(mock_db, run_consumer):
    """Tests user profile update functionality."""
    user_id = "5808afde-2785-4339-9746-70715f634db1"
    new_username = "new_username"

    user_mock = MagicMock(spec=User)
    user_mock.id = UUID(user_id)
    user_mock.username = "old_username"
    user_mock.is_active = True
    user_mock.is_superuser = False
    user_mock.email = "test@example.com"

    mock_db.get.return_value = user_mock

    message = {
        "event_type": "UPDATE_USER_REQUEST",
        "user_id": user_id,
        "username": new_username,
        "request_id": "test-request-id",
    }

    send_message_mock = await run_consumer(message)

    mock_db.get.assert_awaited_once_with(User, UUID(user_id))

    assert user_mock.username == new_username
    mock_db.commit.assert_awaited()
    mock_db.refresh.assert_awaited_once_with(user_mock)

    send_message_mock.assert_awaited_once_with(
        topic=settings.KAFKA_AUTH_TO_CORE_TOPIC,
        message={
            "event_type": "UPDATE_USER_COMPLETED",
            "id": user_id,
            "email": "test@example.com",
            "username": new_username,
            "is_active": True,
            "is_superuser": False,
            "created_at": mock.ANY,
            "confirmed_at": mock.ANY,
            "last_login": mock.ANY,
        },
    )


@pytest.mark.asyncio
async def test_delete_user_handler(mock_db, run_consumer):
    """Tests user account deletion flow."""
    user_id = "5808afde-2785-4339-9746-70715f634db1"

    user_mock = MagicMock(spec=User)
    user_mock.id = UUID(user_id)

    mock_db.get.return_value = user_mock

    message = {
        "event_type": "DELETE_USER_REQUEST",
        "user_id": user_id,
        "request_id": "test-request-id",
    }

    send_message_mock = await run_consumer(message)

    mock_db.get.assert_awaited_once_with(User, UUID(user_id))

    mock_db.delete.assert_awaited_once_with(user_mock)
    mock_db.commit.assert_awaited()

    send_message_mock.assert_awaited_once_with(
        topic=settings.KAFKA_AUTH_TO_CORE_TOPIC,
        message={"event_type": "DELETE_USER_COMPLETED", "message": "User deleted"},
    )
