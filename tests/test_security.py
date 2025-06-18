from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import jwt
import pytest
from freezegun import freeze_time

from app.core.config import settings
from app.core.security import (
    ALGORITHM,
    create_access_token,
    create_refresh_token,
)


@pytest.mark.asyncio
@freeze_time("2025-01-01 12:00:00")
async def test_create_access_token():
    """Tests access token creation with default and custom expiration times."""
    test_data = {"sub": "test-user-id"}

    token = create_access_token(test_data)

    decoded = jwt.decode(token, settings.SECRET_KEY, algorithms=[ALGORITHM])
    assert decoded["sub"] == "test-user-id"
    assert decoded["token_type"] == "access"

    expected_exp = int(datetime.now(UTC).timestamp() + settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60)
    assert decoded["exp"] == expected_exp

    custom_delta = timedelta(hours=2)
    token = create_access_token(test_data, expires_delta=custom_delta)
    decoded = jwt.decode(token, settings.SECRET_KEY, algorithms=[ALGORITHM])
    expected_exp_custom = int(datetime.now(UTC).timestamp()) + int(custom_delta.total_seconds())
    assert decoded["exp"] == expected_exp_custom


@pytest.mark.asyncio
@freeze_time("2025-01-01 12:00:00")
async def test_create_refresh_token(mocker):
    """Tests refresh token creation and Redis storage with expiration handling."""
    mock_redis = AsyncMock()
    mocker.patch("app.core.security.redis_client", mock_redis)

    test_data = {"sub": "test-user-id"}

    token = await create_refresh_token(test_data)

    decoded = jwt.decode(token, settings.SECRET_KEY, algorithms=[ALGORITHM])
    assert decoded["sub"] == "test-user-id"
    assert decoded["token_type"] == "refresh"

    expected_exp = int(datetime.now(UTC).timestamp() + settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400)
    assert decoded["exp"] == expected_exp

    mock_redis.setex.assert_awaited_once_with(
        name="refresh_token:test-user-id",
        time=timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        value=token,
    )

    custom_delta = timedelta(days=7)
    mock_redis.reset_mock()
    token = await create_refresh_token(test_data, expires_delta=custom_delta)

    decoded = jwt.decode(token, settings.SECRET_KEY, algorithms=[ALGORITHM])
    expected_exp_custom = int(datetime.now(UTC).timestamp()) + int(custom_delta.total_seconds())
    assert decoded["exp"] == expected_exp_custom

    mock_redis.setex.assert_awaited_once_with(
        name="refresh_token:test-user-id",
        time=custom_delta,
        value=token,
    )
