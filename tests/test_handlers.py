from datetime import UTC, datetime, timedelta, timezone
from unittest import mock
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID

import pytest

from app.auth.models import EmailConfirmationToken, PasswordResetToken, User
from app.core.config import settings
from app.core.kafka_consumer import start_kafka_consumer


@pytest.mark.asyncio
async def test_user_creation_handler(mock_db, mock_ses, mock_kafka):
    send_message_mock, consume_messages_mock = mock_kafka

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

    async def fake_consume(topic, message_handler):
        await message_handler(message)

    consume_messages_mock.side_effect = fake_consume

    await start_kafka_consumer(mock_db)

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
async def test_verify_email_handler(mock_db, mock_ses, mock_kafka):
    send_message_mock, consume_messages_mock = mock_kafka

    user_id = "5808afde-2785-4339-9746-70715f634db1"
    confirmation_token_mock = MagicMock(spec=EmailConfirmationToken)
    confirmation_token_mock.expires_at = datetime.now(timezone.utc) + timedelta(hours=1)
    confirmation_token_mock.user_id = user_id

    mock_result = MagicMock()
    mock_result.scalars.return_value.first.return_value = confirmation_token_mock
    mock_db.execute.return_value = mock_result

    user_mock = MagicMock(spec=User)
    user_mock.is_active = False
    user_mock.confirmed_at = None

    mock_db.get.return_value = user_mock

    token = "ec19ba0c-abeb-44f0-b2a1-d9d86a01efbf"
    message = {
        "event_type": "VERIFY_EMAIL_REQUEST",
        "token": token,
        "request_id": "test-request-id",
    }

    async def fake_consume(topic, message_handler):
        await message_handler(message)

    consume_messages_mock.side_effect = fake_consume

    await start_kafka_consumer(mock_db)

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
async def test_login_handler(mock_db, mock_kafka, mocker):
    send_message_mock, consume_messages_mock = mock_kafka

    email = "test@example.com"
    password = "12345678"
    user_id = "5808afde-2785-4339-9746-70715f634db1"

    message = {
        "event_type": "LOGIN_REQUEST",
        "email": email,
        "password": password,
        "request_id": "test-request-id",
    }

    user_mock = MagicMock(spec=User)
    user_mock.is_active = True
    user_mock.password_hash = "fake_hashed_password"
    user_mock.id = user_id

    mock_result = MagicMock()
    mock_result.scalars.return_value.first.return_value = user_mock
    mock_db.execute.return_value = mock_result

    verify_password_mock = MagicMock()
    verify_password_mock.return_value = True
    mocker.patch("app.auth.services.verify_password", verify_password_mock)

    create_access_token_mock = MagicMock()
    create_access_token_mock.return_value = "fake-access-token"
    mocker.patch("app.auth.services.create_access_token", create_access_token_mock)

    create_refresh_token_mcok = AsyncMock()
    create_refresh_token_mcok.return_value = "fake-refresh-token"
    mocker.patch("app.auth.services.create_refresh_token", create_refresh_token_mcok)

    async def fake_consume(topic, message_handler):
        await message_handler(message)

    consume_messages_mock.side_effect = fake_consume

    await start_kafka_consumer(mock_db)

    call_args = mock_db.execute.call_args_list[0]
    query = call_args.args[0]
    compiled_query = str(query.compile(compile_kwargs={"literal_binds": True}))
    assert f"users.email = '{email}'" in compiled_query

    assert user_mock.last_login is not None
    assert (datetime.now(timezone.utc) - user_mock.last_login).total_seconds() < 1
    mock_db.commit.assert_awaited()

    create_access_token_mock.assert_called_once_with({"sub": user_id})
    create_refresh_token_mcok.assert_awaited_once_with({"sub": user_id})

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
async def test_refresh_token_handler(mock_db, mock_redis, mock_kafka, mocker):
    send_message_mock, consume_messages_mock = mock_kafka

    user_id = "5808afde-2785-4339-9746-70715f634db1"
    old_refresh_token = "old-refresh-token"
    new_access_token = "new-access-token"
    new_refresh_token = "new-refresh-token"

    message = {
        "event_type": "TOKEN_REFRESH_REQUEST",
        "refresh_token": old_refresh_token,
        "request_id": "test-request-id",
    }

    decode_token_mock = mocker.patch(
        "app.auth.services.decode_token", return_value={"sub": user_id}
    )
    mock_redis.get.return_value = old_refresh_token
    create_access_token_mock = mocker.patch(
        "app.auth.services.create_access_token", return_value=new_access_token
    )
    create_refresh_token_mock = mocker.patch(
        "app.auth.services.create_refresh_token", AsyncMock(return_value=new_refresh_token)
    )

    async def fake_consume(topic, message_handler):
        await message_handler(message)

    consume_messages_mock.side_effect = fake_consume

    await start_kafka_consumer(mock_db)

    decode_token_mock.assert_called_once_with(old_refresh_token)
    mock_redis.get.assert_awaited_once_with(f"refresh_token:{user_id}")
    mock_redis.delete.assert_awaited_once_with(f"refresh_token:{user_id}")

    create_access_token_mock.assert_called_once_with({"sub": user_id})
    create_refresh_token_mock.assert_awaited_once_with({"sub": user_id})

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
async def test_password_reset_handler(mock_db, mock_kafka, mocker):
    send_message_mock, consume_messages_mock = mock_kafka

    email = "test@example.com"
    user_id = "5808afde-2785-4339-9746-70715f634db1"

    message = {
        "event_type": "PASSWORD_RESET_REQUEST",
        "email": email,
        "request_id": "test-request-id",
    }

    user_mock = MagicMock()
    user_mock.is_active = True
    user_mock.id = user_id
    user_mock.email = email

    result_mock = MagicMock()
    result_mock.scalars.return_value.first.return_value = user_mock
    mock_db.execute.return_value = result_mock

    send_email_mock = AsyncMock()
    mocker.patch("app.auth.services.send_password_reset_email", send_email_mock)

    async def fake_consume(topic, message_handler):
        await message_handler(message)

    consume_messages_mock.side_effect = fake_consume

    await start_kafka_consumer(mock_db)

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

    assert send_email_mock.call_count == 1
    sent_email, reset_link = send_email_mock.call_args[0]
    assert sent_email == email
    assert "/password_reset/confirm/" in reset_link
    assert UUID(reset_link.split("/")[-2])

    send_message_mock.assert_awaited_once_with(
        topic=settings.KAFKA_AUTH_TO_CORE_TOPIC,
        message={
            "event_type": "PASSWORD_RESET_INITIATED",
            "detail": "The token for resetting the user password has been generated and sent to the mail.",
        },
    )


@pytest.mark.asyncio
async def test_password_reset_confirm_handler(mock_db, mock_kafka, mocker):
    send_message_mock, consume_messages_mock = mock_kafka

    token = "valid-reset-token"
    new_password = "new-secure-password"
    user_id = "5808afde-2785-4339-9746-70715f634db1"

    message = {
        "event_type": "PASSWORD_RESET_CONFIRM_REQUEST",
        "token": token,
        "new_password": new_password,
        "request_id": "test-request-id",
    }

    reset_token_mock = MagicMock(spec=PasswordResetToken)
    reset_token_mock.expires_at = datetime.now(UTC) + timedelta(hours=1)
    reset_token_mock.user_id = user_id

    result_mock = MagicMock()
    result_mock.scalars.return_value.first.return_value = reset_token_mock
    mock_db.execute.return_value = result_mock

    user_mock = MagicMock(spec=User)
    user_mock.id = user_id
    mock_db.get.return_value = user_mock

    get_password_hash_mock = mocker.patch(
        "app.auth.services.get_password_hash", return_value="hashed_new_password"
    )

    async def fake_consume(topic, message_handler):
        await message_handler(message)

    consume_messages_mock.side_effect = fake_consume

    await start_kafka_consumer(mock_db)

    mock_db.execute.assert_awaited_once()
    query = mock_db.execute.call_args_list[0].args[0]
    compiled_query = str(query.compile(compile_kwargs={"literal_binds": True}))
    assert f"password_reset_tokens.token = '{token}'" in compiled_query

    mock_db.get.assert_awaited_once_with(User, user_id)
    get_password_hash_mock.assert_called_once_with(new_password)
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
