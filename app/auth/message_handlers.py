from functools import wraps

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.schemas import (
    AuthenticationRequest,
    EmailRequest,
    EventType,
    KafkaMessage,
    PasswordResetConfirm,
    TokenRefreshRequest,
    UserCreate,
    UserLogin,
)
from app.auth.services import (
    initiate_password_reset,
    register_user,
    resend_verification_email,
    reset_password,
    service_login,
    service_refresh_token,
    verify_user_email,
)
from app.core.config import settings
from app.core.kafka_client import KafkaClient
from app.core.security import get_current_user


def kafka_message_handler(topic: str, catch_exceptions: bool = True):
    """
    Decorator to handle exceptions and send error messages to Kafka.
    """

    def decorator(func):
        @wraps(func)
        async def wrapper(*args, kafka_client: KafkaClient, **kwargs):
            try:
                return await func(*args, kafka_client=kafka_client, **kwargs)
            except Exception as e:
                message = kwargs.get("message", args[0] if args else {})
                if hasattr(message, "dict"):
                    message_dict = message.dict()
                else:
                    message_dict = message or {}
                error_message = {
                    "event_type": f"{message_dict.get('event_type', '').upper()}_ERROR",
                    "error": (
                        str(e.detail)  # pylint: disable=no-member
                        if isinstance(e, HTTPException)
                        else str(e)
                    ),
                }
                await kafka_client.send_message(topic=topic, message=error_message)
                if not catch_exceptions:
                    raise

        return wrapper

    return decorator


@kafka_message_handler(topic=settings.KAFKA_AUTH_TO_CORE_TOPIC)
async def handle_user_creation_request(
    message: KafkaMessage, db: AsyncSession, kafka_client: KafkaClient
):
    """
    Handle the creation of a new user based on the incoming Kafka message.
    """
    user_data = UserCreate(**message.payload)
    user = await register_user(user_data=user_data, db=db)
    user_event = {
        "event_type": EventType.USER_CREATED,
        "user_id": str(user.id),
        "avatar_url": user_data.avatar_url,
        "email": user_data.email,
    }
    await kafka_client.send_message(topic=settings.KAFKA_AUTH_TO_CORE_TOPIC, message=user_event)


@kafka_message_handler(topic=settings.KAFKA_AUTH_TO_CORE_TOPIC)
async def handle_verify_email_request(
    message: KafkaMessage, db: AsyncSession, kafka_client: KafkaClient
):
    """
    Handle the verification of an email token based on the incoming Kafka message.
    """
    token = AuthenticationRequest(**message.payload).token
    await verify_user_email(token=token, db=db)
    event = {
        "event_type": EventType.USER_EMAIL_VERIFIED,
        "detail": "The user's mail has been verified successfully.",
    }
    await kafka_client.send_message(topic=settings.KAFKA_AUTH_TO_CORE_TOPIC, message=event)


@kafka_message_handler(topic=settings.KAFKA_AUTH_TO_CORE_TOPIC)
async def handle_login_request(message: KafkaMessage, db: AsyncSession, kafka_client: KafkaClient):
    """
    Handle user login based on the incoming Kafka message.
    """
    credentials = UserLogin(**message.payload)
    tokens_data = await service_login(credentials=credentials, db=db)
    event = {
        "event_type": EventType.USER_AUTHORIZATION_SUCCESSFUL,
        "detail": "User authorization was successful.",
        **tokens_data,
    }
    await kafka_client.send_message(topic=settings.KAFKA_AUTH_TO_CORE_TOPIC, message=event)


@kafka_message_handler(topic=settings.KAFKA_AUTH_TO_CORE_TOPIC)
async def handle_refresh_request(
    message: KafkaMessage, _: AsyncSession, kafka_client: KafkaClient
):
    """
    Handle token refresh based on the incoming Kafka message.
    """
    data = TokenRefreshRequest(**message.payload)
    tokens_data = await service_refresh_token(data=data)
    event = {
        "event_type": EventType.TOKEN_REFRESH_SUCCESSFUL,
        "detail": "User token refreshing was successful.",
        **tokens_data,
    }
    await kafka_client.send_message(topic=settings.KAFKA_AUTH_TO_CORE_TOPIC, message=event)


@kafka_message_handler(topic=settings.KAFKA_AUTH_TO_CORE_TOPIC)
async def handle_password_reset_request(
    message: KafkaMessage, db: AsyncSession, kafka_client: KafkaClient
):
    """Handle password reset request from Kafka message."""
    data = EmailRequest(**message.payload)
    await initiate_password_reset(data=data, db=db)
    event = {
        "event_type": EventType.PASSWORD_RESET_INITIATED,
        "detail": (
            "The token for resetting the user password has been generated and sent to the mail."
        ),
    }
    await kafka_client.send_message(topic=settings.KAFKA_AUTH_TO_CORE_TOPIC, message=event)


@kafka_message_handler(topic=settings.KAFKA_AUTH_TO_CORE_TOPIC)
async def handle_password_reset_confirm_request(
    message: KafkaMessage, db: AsyncSession, kafka_client: KafkaClient
):
    """
    Handle password reset confirmation based on the incoming Kafka message.
    """
    data = PasswordResetConfirm(**message.payload)
    await reset_password(data=data, db=db)
    event = {
        "event_type": EventType.PASSWORD_RESET_COMPLETED,
        "detail": "The user's password has been successfully changed.",
    }
    await kafka_client.send_message(topic=settings.KAFKA_AUTH_TO_CORE_TOPIC, message=event)


@kafka_message_handler(topic=settings.KAFKA_AUTH_TO_CORE_TOPIC)
async def handle_resend_verification_request(
    message: KafkaMessage, db: AsyncSession, kafka_client: KafkaClient
):
    """
    Handle resending verification email based on the incoming Kafka message.
    """
    data = EmailRequest(**message.payload)
    await resend_verification_email(data=data, db=db)
    event = {
        "event_type": EventType.RESEND_VERIFICATION_COMPLETED,
        "detail": "Re-sending the verification email was successful.",
    }
    await kafka_client.send_message(topic=settings.KAFKA_AUTH_TO_CORE_TOPIC, message=event)


@kafka_message_handler(topic=settings.KAFKA_AUTH_TO_CORE_TOPIC)
async def handle_authentication_request(
    message: KafkaMessage, db: AsyncSession, kafka_client: KafkaClient
):
    """
    Handle user authentication based on the incoming Kafka message.
    """
    data = AuthenticationRequest(**message.payload)
    user = await get_current_user(data=data, db=db)
    event = {
        "event_type": EventType.AUTHENTICATION_COMPLETED,
        "user_id": str(user.id),
        "is_superuser": user.is_superuser,
        "detail": "The user has successfully authenticated.",
    }
    await kafka_client.send_message(topic=settings.KAFKA_AUTH_TO_CORE_TOPIC, message=event)
