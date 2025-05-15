# from datetime import datetime
# from unittest.mock import AsyncMock, MagicMock
# from uuid import uuid4
#
# import pytest
# from fastapi.testclient import TestClient
# from sqlalchemy.ext.asyncio import AsyncSession
#
# from app.auth.models import User
# from app.core.database import get_db
# from app.core.security import get_current_user
# from app.main import app
#
# client = TestClient(app)
#
#
# @pytest.fixture
# def mock_db_session():
#     """Provide a mock asynchronous database session for testing."""
#     return AsyncMock(spec=AsyncSession)
#
#
# @pytest.fixture
# def mock_current_user():
#     """Create a mock authenticated user for testing endpoints."""
#     return User(
#         id=uuid4(),
#         username="old_username",
#         password_hash="old_hash",
#         email="user@example.com",
#         is_active=True,
#         created_at=datetime.now(),
#         is_superuser=False,
#     )
#
#
# @pytest.mark.asyncio
# async def test_get_users_with_filters(mock_db_session, mock_current_user):
#     """Test filtering and sorting users via /users/ endpoint."""
#     user1 = User(
#         id=uuid4(),
#         username="alice",
#         email="alice@example.com",
#         is_active=True,
#         is_superuser=False,
#         created_at=datetime.now(),
#     )
#     mock_users = [user1]
#     mock_result = MagicMock()
#     mock_result.scalars.return_value.all.return_value = mock_users
#     mock_db_session.execute.return_value = mock_result
#
#     app.dependency_overrides[get_current_user] = lambda: mock_current_user
#     app.dependency_overrides[get_db] = lambda: mock_db_session
#
#     try:
#         response = client.get(
#             "/users/",
#             params={
#                 "sort": "username:asc",
#                 "username": "a",
#                 "is_active": True,
#                 "is_superuser": False,
#             },
#         )
#
#         assert response.status_code == 200
#         data = response.json()
#         assert len(data["items"]) == 1
#         assert data["items"][0]["username"] == "alice"
#         mock_db_session.execute.assert_called_once()
#     finally:
#         app.dependency_overrides.clear()
#
#
# @pytest.mark.asyncio
# async def test_update_me_password(mock_db_session, mock_current_user):
#     """Test updating user password via /me endpoint."""
#     update_data = {"password": "NewPass123!"}
#     mock_db_session.commit = AsyncMock()
#     mock_db_session.refresh = AsyncMock()
#
#     app.dependency_overrides[get_current_user] = lambda: mock_current_user
#     app.dependency_overrides[get_db] = lambda: mock_db_session
#
#     try:
#         response = client.put("/users/me", json=update_data)
#
#         assert response.status_code == 200
#         data = response.json()
#         assert data["username"] == "old_username"
#         assert data["id"] == str(mock_current_user.id)
#         assert data["created_at"] is not None
#         assert data["is_superuser"] is False
#         mock_db_session.commit.assert_awaited_once()
#         mock_db_session.refresh.assert_awaited_once_with(mock_current_user)
#     finally:
#         app.dependency_overrides.clear()
#
#
# @pytest.mark.asyncio
# async def test_update_me_username(mock_db_session, mock_current_user):
#     """Test updating username via /me endpoint."""
#     update_data = {"username": "new_username"}
#
#     app.dependency_overrides[get_current_user] = lambda: mock_current_user
#     app.dependency_overrides[get_db] = lambda: mock_db_session
#
#     try:
#         response = client.put("/users/me", json=update_data)
#
#         assert response.status_code == 200
#         data = response.json()
#         assert data["username"] == "new_username"
#         assert mock_current_user.username == "new_username"
#         mock_db_session.commit.assert_awaited_once()
#     finally:
#         app.dependency_overrides.clear()
#
#
# @pytest.mark.asyncio
# async def test_update_me_both_fields(mock_db_session, mock_current_user):
#     """Test updating both username and password via /me endpoint."""
#     update_data = {"username": "new_username", "password": "NewPass123!"}
#
#     app.dependency_overrides[get_current_user] = lambda: mock_current_user
#     app.dependency_overrides[get_db] = lambda: mock_db_session
#
#     try:
#         response = client.put("/users/me", json=update_data)
#
#         assert response.status_code == 200
#         data = response.json()
#         assert data["username"] == "new_username"
#         assert mock_current_user.password_hash != "old_hash"
#         mock_db_session.commit.assert_awaited_once()
#     finally:
#         app.dependency_overrides.clear()
#
#
# @pytest.mark.asyncio
# async def test_update_me_no_changes(mock_db_session, mock_current_user):
#     """Test no changes occur when empty data is sent to /me endpoint."""
#     update_data = {}
#
#     app.dependency_overrides[get_current_user] = lambda: mock_current_user
#     app.dependency_overrides[get_db] = lambda: mock_db_session
#
#     try:
#         response = client.put("/users/me", json=update_data)
#
#         assert response.status_code == 200
#         data = response.json()
#         assert data["username"] == "old_username"
#         assert mock_current_user.password_hash == "old_hash"
#         mock_db_session.commit.assert_not_called()
#     finally:
#         app.dependency_overrides.clear()
#
#
# @pytest.mark.asyncio
# async def test_delete_me_success(mock_db_session, mock_current_user):
#     """Test successful user deletion via /me endpoint."""
#     app.dependency_overrides[get_current_user] = lambda: mock_current_user
#     app.dependency_overrides[get_db] = lambda: mock_db_session
#
#     try:
#         response = client.delete("/users/me")
#
#         assert response.status_code == 200
#         data = response.json()
#         assert data["message"] == "User deleted"
#
#         mock_db_session.delete.assert_called_once_with(mock_current_user)
#         mock_db_session.commit.assert_awaited_once()
#     finally:
#         app.dependency_overrides.clear()
#
#
# @pytest.mark.asyncio
# async def test_check_superuser_permission_granted(mock_current_user):
#     """Test superuser permission check returns True when authorized."""
#     mock_current_user.is_superuser = True
#     app.dependency_overrides[get_current_user] = lambda: mock_current_user
#
#     try:
#         response = client.post("/users/check-role-permission", json={"role": "is_superuser"})
#
#         assert response.status_code == 200
#         assert response.json() == {"has_role_permission": True}
#     finally:
#         app.dependency_overrides.clear()
#
#
# @pytest.mark.asyncio
# async def test_check_active_permission_granted(mock_current_user):
#     """Test active user permission check returns True when active."""
#     app.dependency_overrides[get_current_user] = lambda: mock_current_user
#
#     try:
#         response = client.post("/users/check-role-permission", json={"role": "is_active"})
#
#         assert response.status_code == 200
#         assert response.json() == {"has_role_permission": True}
#     finally:
#         app.dependency_overrides.clear()
#
#
# @pytest.mark.asyncio
# async def test_check_invalid_role_validation(mock_current_user):
#     """Test invalid role value triggers validation error."""
#     app.dependency_overrides[get_current_user] = lambda: mock_current_user
#
#     try:
#         response = client.post("/users/check-role-permission", json={"role": "admin"})
#
#         assert response.status_code == 422
#         assert "Input should be 'is_superuser' or 'is_active'" in response.text
#     finally:
#         app.dependency_overrides.clear()
#
#
# @pytest.mark.asyncio
# async def test_check_missing_role_field(mock_current_user):
#     """Test missing role field in request triggers validation error."""
#     app.dependency_overrides[get_current_user] = lambda: mock_current_user
#
#     try:
#         response = client.post("/users/check-role-permission", json={})
#
#         assert response.status_code == 422
#         data = response.json()
#         assert data["detail"][0]["type"] == "missing"
#         assert data["detail"][0]["loc"] == ["body", "role"]
#         assert data["detail"][0]["msg"] == "Field required"
#     finally:
#         app.dependency_overrides.clear()
#
#
# @pytest.mark.asyncio
# async def test_check_role_case_sensitivity(mock_current_user):
#     """Test case-sensitive role validation rejects uppercase input."""
#     mock_current_user.is_superuser = True
#     app.dependency_overrides[get_current_user] = lambda: mock_current_user
#
#     try:
#         response = client.post("/users/check-role-permission", json={"role": "IS_SUPERUSER"})
#
#         assert response.status_code == 422
#         assert "Input should be 'is_superuser' or 'is_active'" in response.text
#     finally:
#         app.dependency_overrides.clear()
#
#
# @pytest.mark.asyncio
# async def test_check_empty_role(mock_current_user):
#     """Test empty role value triggers validation error."""
#     app.dependency_overrides[get_current_user] = lambda: mock_current_user
#
#     try:
#         response = client.post("/users/check-role-permission", json={"role": ""})
#
#         assert response.status_code == 422
#         assert "Input should be 'is_superuser' or 'is_active'" in response.text
#     finally:
#         app.dependency_overrides.clear()
