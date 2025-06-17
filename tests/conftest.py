from unittest.mock import AsyncMock, MagicMock

import pytest
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.kafka_consumer import start_kafka_consumer


@pytest.fixture
async def mock_db():
    """Provides a mock async database session with mocked SQLAlchemy methods."""
    session = AsyncMock(spec=AsyncSession)

    session.execute = AsyncMock()
    session.get = AsyncMock()
    session.add = MagicMock()
    session.delete = AsyncMock()
    session.commit = AsyncMock()
    session.refresh = AsyncMock()

    return session


@pytest.fixture
def mock_redis(mocker):
    """Provides a mock async Redis client with mocked methods and patches the redis_client."""
    redis = AsyncMock(spec=Redis)
    redis.get = AsyncMock()
    redis.setex = AsyncMock()
    redis.delete = AsyncMock()
    mocker.patch("app.auth.services.redis_client", redis)
    return redis


@pytest.fixture
def mock_kafka(mocker):
    """Provides a mock Kafka client with async
    send/consume methods and patches message handlers."""
    kafka_mock = MagicMock()
    kafka_mock.send_message = AsyncMock()
    kafka_mock.consume_messages = AsyncMock()
    mocker.patch("app.auth.message_handlers.send_message", kafka_mock.send_message)
    mocker.patch("app.users.message_handlers.send_message", kafka_mock.send_message)
    mocker.patch("app.core.kafka_consumer.consume_messages", kafka_mock.consume_messages)
    return kafka_mock


@pytest.fixture
def mock_ses(mocker):
    """Provides a mock for email verification service with patched send_verification_email."""
    mock_verify = AsyncMock()
    mocker.patch("app.auth.services.send_verification_email", mock_verify)
    return mock_verify


@pytest.fixture
def mock_auth_services(mocker):
    """Provides mock authentication services with patched password/token related functions."""
    services = MagicMock()
    # services.verify_password = mocker.patch("app.auth.services.verify_password")
    services.create_access_token = mocker.patch("app.auth.services.create_access_token")
    services.create_refresh_token = mocker.patch(
        "app.auth.services.create_refresh_token", AsyncMock()
    )
    services.get_password_hash = mocker.patch("app.auth.services.get_password_hash")
    services.decode_token = mocker.patch("app.auth.services.decode_token")
    services.send_password_reset_email = mocker.patch(
        "app.auth.services.send_password_reset_email", AsyncMock()
    )
    return services


class AsyncContextManagerMock:
    """Helper class to mock async context managers."""

    def __init__(self, mock_obj):
        self.mock_obj = mock_obj

    async def __aenter__(self):
        return self.mock_obj

    async def __aexit__(self, *args, **kwargs):
        pass


@pytest.fixture
def mock_async_session_local(mocker, mock_db):
    """Fixture to mock AsyncSessionLocal with context manager support."""
    mock_session_local = MagicMock()
    mock_session_local.return_value = AsyncContextManagerMock(mock_db)
    mocker.patch("app.core.kafka_consumer.AsyncSessionLocal", mock_session_local)
    return mock_session_local


@pytest.fixture
async def run_consumer(mock_async_session_local, mock_kafka):  # pylint: disable=unused-argument
    """Fixture to simulate running Kafka consumer with message handling for testing."""

    async def _run_consumer(message):
        async def fake_consume(topic, message_handler):  # pylint: disable=unused-argument
            await message_handler(message)

        mock_kafka.consume_messages.side_effect = fake_consume
        await start_kafka_consumer()
        return mock_kafka.send_message

    return _run_consumer


@pytest.fixture
def mock_security_services(mocker):
    """Provides mock security services with patched token decoding function."""
    services = MagicMock()
    services.decode_token = mocker.patch("app.core.security.decode_token")
    return services


@pytest.fixture
def mock_pwd_context(mocker):
    """
    Mocks the password context to control password verification behavior during tests.
    """
    pwd_context_mock = MagicMock()
    pwd_context_mock.verify.return_value = True
    mocker.patch("app.core.security.pwd_context", pwd_context_mock)
