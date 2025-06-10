from unittest.mock import AsyncMock, MagicMock

import pytest
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession


@pytest.fixture
async def mock_db():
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
    redis = AsyncMock(spec=Redis)
    redis.get = AsyncMock()
    redis.setex = AsyncMock()
    redis.delete = AsyncMock()
    mocker.patch("app.auth.services.redis_client", redis)
    return redis


@pytest.fixture
def mock_kafka(mocker):
    send_message_mock = AsyncMock()
    consume_messages_mock = AsyncMock()
    mocker.patch("app.auth.message_handlers.send_message", send_message_mock)
    mocker.patch("app.core.kafka_consumer.consume_messages", consume_messages_mock)
    return send_message_mock, consume_messages_mock


@pytest.fixture
def mock_ses(mocker):
    mock_verify = AsyncMock()
    mocker.patch("app.auth.services.send_verification_email", mock_verify)
    return mock_verify
