# from datetime import UTC, datetime, timedelta
# from unittest.mock import AsyncMock, patch
#
# import jwt
# import pytest
# from fastapi import HTTPException
# from sqlalchemy.ext.asyncio import AsyncSession
#
# from app.auth.models import User
# from app.core.config import settings
# from app.core.security import (
#     ALGORITHM,
#     SECRET_KEY,
#     create_access_token,
#     create_refresh_token,
#     decode_token,
#     get_current_user,
# )
#
#
# @pytest.fixture
# def mock_db_session():
#     """Provides a mock database session for testing."""
#     mock = AsyncMock(spec=AsyncSession)
#     mock.get.return_value = None
#     return mock
#
#
# @pytest.fixture
# def valid_token_payload():
#     """Provide valid token payload with future expiration."""
#     return {
#         "sub": "testuser",
#         "exp": datetime.now(UTC) + timedelta(minutes=5),
#         "token_type": "access",
#     }
#
#
# @pytest.fixture
# def expired_token_payload():
#     """Provide expired token payload for testing invalid scenarios."""
#     return {
#         "sub": "testuser",
#         "exp": datetime.now(UTC) - timedelta(minutes=5),
#         "token_type": "access",
#     }
#
#
# @pytest.mark.asyncio
# async def test_get_current_user_valid_token(mock_db_session):
#     """Test successful retrieval of active user with valid token."""
#     user = User(id="user_id", is_active=True)
#     mock_db_session.get.return_value = user
#
#     with patch("app.core.security.decode_token", return_value={"sub": "user_id"}):
#         result = await get_current_user(token="valid_token", db=mock_db_session)
#
#     assert result == user
#     mock_db_session.get.assert_called_once_with(User, "user_id")
#
#
# @pytest.mark.parametrize(
#     "http_exception",
#     [
#         HTTPException(status_code=401, detail="Token expired"),
#         HTTPException(status_code=401, detail="Invalid token"),
#     ],
# )
# @pytest.mark.asyncio
# async def test_get_current_user_token_errors(mock_db_session, http_exception):
#     """Test token validation errors (expired/invalid)."""
#     with patch("app.core.security.decode_token", side_effect=http_exception):
#         with pytest.raises(HTTPException) as exc_info:
#             await get_current_user(token="invalid_token", db=mock_db_session)
#
#     assert exc_info.value.status_code == http_exception.status_code
#     assert exc_info.value.detail == http_exception.detail
#
#
# @pytest.mark.asyncio
# async def test_get_current_user_user_not_found(mock_db_session):
#     """Test user not found in database after valid token decoding."""
#     mock_db_session.get.return_value = None
#     with patch("app.core.security.decode_token", return_value={"sub": "unknown_user"}):
#         with pytest.raises(HTTPException) as exc_info:
#             await get_current_user(token="valid_token", db=mock_db_session)
#     assert exc_info.value.status_code == 401
#     assert exc_info.value.detail == "User not found"
#
#
# @pytest.mark.asyncio
# async def test_get_current_user_inactive_user(mock_db_session):
#     """Test user is inactive despite valid token."""
#     inactive_user = User(id="user_id", is_active=False)
#     mock_db_session.get.return_value = inactive_user
#     with patch("app.core.security.decode_token", return_value={"sub": "user_id"}):
#         with pytest.raises(HTTPException) as exc_info:
#             await get_current_user(token="valid_token", db=mock_db_session)
#     assert exc_info.value.status_code == 403
#     assert exc_info.value.detail == "User is inactive"
#
#
# @pytest.mark.asyncio
# async def test_get_current_user_missing_sub_claim(mock_db_session):
#     """Test token missing 'sub' claim raises invalid token error."""
#     with patch("app.core.security.decode_token", return_value={}):
#         with pytest.raises(HTTPException) as exc_info:
#             await get_current_user(token="no_sub_token", db=mock_db_session)
#     assert exc_info.value.status_code == 401
#     assert exc_info.value.detail == "Invalid token"
#
#
# @pytest.mark.parametrize(
#     "expires_delta, expected_minutes",
#     [
#         (None, 30),
#         (timedelta(minutes=15), 15),
#         (timedelta(days=1), 1440),
#     ],
# )
# def test_create_access_token_expiry(
#     expires_delta, expected_minutes
# ):  # pylint: disable=unused-argument
#     """Test access token expiration time based on input parameters."""
#     data = {"sub": "testuser"}
#     token = create_access_token(data, expires_delta)
#     decoded = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
#
#     assert decoded["sub"] == "testuser"
#     assert decoded["token_type"] == "access"
#
#     if expires_delta:
#         expected_expiry = datetime.now(UTC) + expires_delta
#     else:
#         expected_expiry = datetime.now(UTC) + timedelta(minutes=30)
#
#     actual_expiry = datetime.fromtimestamp(decoded["exp"], tz=UTC)
#     assert abs((actual_expiry - expected_expiry).total_seconds()) < 1
#
#
# def test_create_access_token_payload_integrity():
#     """Test that additional data is preserved in the token payload."""
#     custom_data = {"sub": "123", "role": "admin", "metadata": {"key": "value"}}
#     token = create_access_token(custom_data)
#     decoded = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
#
#     assert decoded["sub"] == "123"
#     assert decoded["role"] == "admin"
#     assert decoded["metadata"] == {"key": "value"}
#     assert decoded["token_type"] == "access"
#
#
# @pytest.mark.parametrize(
#     "expires_delta, expected_days",
#     [
#         (None, 7),
#         (timedelta(days=1), 1),
#         (timedelta(hours=12), 0.5),
#     ],
# )
# @patch("app.core.security.redis_client")
# @pytest.mark.asyncio
# async def test_create_refresh_token_expiry(
#     mock_redis, expires_delta, expected_days
# ):  # pylint: disable=unused-argument
#     """
#     Test refresh token creation and expiry time validation for different expiration durations.
#     """
#     mock_redis.setex = AsyncMock()
#
#     data = {"sub": "testuser"}
#     token = await create_refresh_token(data, expires_delta)
#     decoded = jwt.decode(token, settings.SECRET_KEY, algorithms=[ALGORITHM])
#
#     assert decoded["sub"] == "testuser"
#     assert decoded["token_type"] == "refresh"
#
#     now = datetime.now(UTC)
#     expected_expiry = now + (expires_delta or timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS))
#     actual_expiry = datetime.fromtimestamp(decoded["exp"], tz=UTC)
#
#     assert abs((actual_expiry - expected_expiry).total_seconds()) <= 1
#
#     mock_redis.setex.assert_called_once()
#
#
# @pytest.mark.parametrize(
#     "token_fixture, expected_status, expected_detail",
#     [
#         ("valid_token_payload", 200, None),
#         ("expired_token_payload", 401, "Token expired"),
#         ("invalid_secret_token", 401, "Invalid token"),
#         ("invalid_algorithm_token", 401, "Invalid token"),
#         ("malformed_token", 401, "Invalid token"),
#     ],
# )
# def test_decode_token_scenarios(token_fixture, expected_status, expected_detail, request):
#     """Test various token decoding scenarios including valid, expired, and invalid tokens."""
#     token = None
#     if token_fixture == "valid_token_payload":
#         token = create_access_token(request.getfixturevalue(token_fixture))
#     elif token_fixture == "expired_token_payload":
#         payload = request.getfixturevalue(token_fixture)
#         token = jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)
#     elif token_fixture == "invalid_secret_token":
#         valid_payload = request.getfixturevalue("valid_token_payload")
#         token = jwt.encode(valid_payload, "wrong_secret", algorithm=ALGORITHM)
#     elif token_fixture == "invalid_algorithm_token":
#         valid_payload = request.getfixturevalue("valid_token_payload")
#         token = jwt.encode(valid_payload, SECRET_KEY, algorithm="HS512")
#     elif token_fixture == "malformed_token":
#         token = "invalid.token.string"
#
#     if expected_status == 200:
#         decoded = decode_token(token)
#         assert decoded["sub"] == "testuser"
#         assert decoded["token_type"] == "access"
#     else:
#         with pytest.raises(HTTPException) as exc_info:
#             decode_token(token)
#         assert exc_info.value.status_code == expected_status
#         assert exc_info.value.detail == expected_detail
