from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from fastapi import BackgroundTasks, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from starlette import status

from app.auth.models import User
from app.auth.router import (
    login,
    refresh_token,
    request_password_reset,
    resend_verification,
)
from app.auth.schemas import EmailRequest, TokenRefreshRequest, UserLogin
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    get_password_hash,
)


@pytest.fixture
def mock_db_session():
    """Provide a mock SQLAlchemy AsyncSession for database interactions."""
    return AsyncMock(spec=AsyncSession)


@pytest.fixture
def mock_user():
    """Create a mock User instance with predefined ID and active status."""
    return User(id=uuid4(), email="test@example.com", is_active=True)


@pytest.fixture
def mock_background_tasks():
    """Create a mock BackgroundTasks instance for testing async operations."""
    return MagicMock(spec=BackgroundTasks)


@pytest.mark.asyncio
@patch("app.core.security.redis_client")
async def test_login_success(mock_redis, mock_db_session):
    """
    Test successful user login: verify token generation, Redis storage, and response structure.
    """
    mock_user = User(
        id=uuid4(),
        email="test@example.com",
        password_hash=get_password_hash("ValidPass123!"),
        is_active=True,
    )

    mock_result = MagicMock()
    mock_result.scalars.return_value.first.return_value = mock_user
    mock_db_session.execute.return_value = mock_result

    mock_redis.setex = AsyncMock()

    with pytest.MonkeyPatch.context() as mp:
        mock_auth = AsyncMock(return_value=mock_user)
        mp.setattr("app.auth.router.authenticate_user", mock_auth)

        credentials = UserLogin(email="test@example.com", password="ValidPass123!")
        response = await login(credentials, mock_db_session)

    mock_auth.assert_awaited_once_with(mock_db_session, "test@example.com", "ValidPass123!")

    assert "access_token" in response
    assert "refresh_token" in response
    assert response["token_type"] == "bearer"

    access_payload = decode_token(response["access_token"])
    refresh_payload = decode_token(response["refresh_token"])

    assert access_payload["sub"] == str(mock_user.id)
    assert access_payload["token_type"] == "access"
    assert refresh_payload["sub"] == str(mock_user.id)
    assert refresh_payload["token_type"] == "refresh"

    mock_redis.setex.assert_awaited_once()


@pytest.mark.asyncio
async def test_login_invalid_credentials(mock_db_session):
    """Test login with invalid credentials raises 401 error."""
    with pytest.MonkeyPatch.context() as mp:
        mock_auth = AsyncMock(return_value=None)
        mp.setattr("app.auth.router.authenticate_user", mock_auth)

        invalid_credentials = UserLogin(email="wrong@example.com", password="wrongpass")

        with pytest.raises(HTTPException) as exc_info:
            await login(invalid_credentials, mock_db_session)

    mock_auth.assert_awaited_once_with(mock_db_session, "wrong@example.com", "wrongpass")

    assert exc_info.value.status_code == status.HTTP_401_UNAUTHORIZED
    assert exc_info.value.detail == "Invalid credentials"


@pytest.mark.asyncio
async def test_refresh_token_success(monkeypatch):
    """
    Test successful token refresh.
    Mock Redis using MonkeyPatch to avoid connection errors.
    """
    mock_redis = AsyncMock()
    mock_redis.get = AsyncMock(return_value="valid_refresh_token")
    mock_redis.delete = AsyncMock()
    mock_redis.setex = AsyncMock()

    monkeypatch.setattr("app.core.security.redis_client", mock_redis)
    monkeypatch.setattr("app.auth.router.redis_client", mock_redis)

    user_id = str(uuid4())
    valid_refresh_token = await create_refresh_token({"sub": user_id})

    data = TokenRefreshRequest(refresh_token=valid_refresh_token)

    mock_redis.get.return_value = valid_refresh_token

    response = await refresh_token(data)

    assert "access_token" in response
    access_token = response["access_token"]
    payload = decode_token(access_token)

    assert payload["token_type"] == "access"
    assert "exp" in payload
    assert payload["sub"] == user_id

    mock_redis.get.assert_awaited_once_with(f"refresh_token:{user_id}")
    mock_redis.delete.assert_awaited_once_with(f"refresh_token:{user_id}")

    assert mock_redis.setex.await_count == 2


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "invalid_token",
    [
        "invalidtoken",
        create_access_token({"sub": "123"}),
    ],
)
async def test_refresh_token_invalid(invalid_token):
    """Test refresh token failure scenarios"""
    data = TokenRefreshRequest(refresh_token=invalid_token)

    with pytest.raises(HTTPException) as exc_info:
        await refresh_token(data)

    assert exc_info.value.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.asyncio
async def test_resend_verification_success(mock_db_session, mock_background_tasks):
    """Test successful verification email resend"""
    with patch("app.auth.router.resend_verification_email") as mock_resend:
        data = EmailRequest(email="existing@example.com")
        await resend_verification(data, mock_db_session, mock_background_tasks)

        mock_resend.assert_awaited_once_with(
            "existing@example.com", mock_db_session, mock_background_tasks
        )


@pytest.mark.asyncio
async def test_request_password_reset(mock_db_session, mock_background_tasks):
    """Test password reset request"""
    with patch("app.auth.router.initiate_password_reset") as mock_reset:
        data = EmailRequest(email="user@example.com")
        await request_password_reset(data, mock_db_session, mock_background_tasks)

        mock_reset.assert_awaited_once_with(
            "user@example.com", mock_db_session, mock_background_tasks
        )
