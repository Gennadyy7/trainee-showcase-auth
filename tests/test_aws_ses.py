# from unittest.mock import AsyncMock, MagicMock
#
# import pytest
#
# from app.core.aws_ses import send_password_reset_email, send_verification_email
# from app.core.config import settings
#
#
# @pytest.fixture
# def mock_ses_client(mocker):
#     """Fixture to mock the SES client with async context manager support."""
#     mock_client = AsyncMock()
#     mock_session = MagicMock()
#     mock_session.client.return_value.__aenter__ = AsyncMock(return_value=mock_client)
#     mock_session.client.return_value.__aexit__ = AsyncMock(return_value=False)
#     mocker.patch("app.core.aws_ses.aioboto3.Session", return_value=mock_session)
#     return mock_session, mock_client
#
#
# @pytest.mark.asyncio
# async def test_send_verification_email(mock_ses_client):
#     """Test successful email sending via SES with correct parameters."""
#     mock_session, mock_client = mock_ses_client
#     email = "user@example.com"
#     verification_link = "https://example.com/verify/123"
#
#     await send_verification_email(email, verification_link)
#
#     mock_session.client.assert_called_once_with(
#         "ses",
#         endpoint_url=settings.AWS_ENDPOINT_URL,
#         aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
#         aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
#         region_name=settings.AWS_REGION,
#     )
#
#     mock_client.send_email.assert_called_once_with(
#         Source=settings.EMAIL_FROM,
#         Destination={"ToAddresses": [email]},
#         Message={
#             "Subject": {"Data": "Confirm your email"},
#             "Body": {"Text": {"Data": f"Follow the link: {verification_link}"}},
#         },
#     )
#
#
# @pytest.mark.asyncio
# async def test_send_password_reset_email(mock_ses_client):
#     """Test password reset email sends with correct parameters."""
#     mock_session, mock_client = mock_ses_client
#     email = "user@example.com"
#     reset_link = "https://example.com/reset/456"
#
#     await send_password_reset_email(email, reset_link)
#
#     mock_session.client.assert_called_once_with(
#         "ses",
#         endpoint_url=settings.AWS_ENDPOINT_URL,
#         aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
#         aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
#         region_name=settings.AWS_REGION,
#     )
#
#     mock_client.send_email.assert_called_once_with(
#         Source=settings.EMAIL_FROM,
#         Destination={"ToAddresses": [email]},
#         Message={
#             "Subject": {"Data": "Password Reset Request"},
#             "Body": {"Text": {"Data": f"Use this link to reset your password: {reset_link}"}},
#         },
#     )
#
#
# @pytest.mark.asyncio
# async def test_send_password_reset_email_failure(mock_ses_client):
#     """Test error handling when SES send_email fails."""
#     _mock_session, mock_client = mock_ses_client
#     mock_client.send_email.side_effect = Exception("SES Error")
#
#     with pytest.raises(Exception, match="SES Error"):
#         await send_password_reset_email("fail@example.com", "https://example.com/reset/789")
