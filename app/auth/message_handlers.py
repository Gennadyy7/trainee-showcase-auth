from functools import wraps

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.schemas import (
    AuthenticationRequest,
    EmailRequest,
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
from app.core.kafka_client import send_message
from app.core.security import get_current_user


def kafka_message_handler(topic: str):
    """
    Decorator to handle exceptions and send error messages to Kafka.
    """

    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            try:
                await func(*args, **kwargs)
            except HTTPException as exc:
                message = kwargs.get("message", args[0] if args else {})
                error_message = {
                    "event_type": f"{message.get('event_type', '').upper()}_ERROR",
                    "error": exc.detail,
                }
                print(f"Ошибка обработки сообщения: {exc.detail}")
                await send_message(topic=topic, message=error_message)
            except Exception as e:
                message = kwargs.get("message", args[0] if args else {})
                error_message = {
                    "event_type": f"{message.get('event_type', '').upper()}_ERROR",
                    "error": str(e),
                }
                print(f"Неожиданная ошибка: {str(e)}")
                await send_message(topic=topic, message=error_message)

        return wrapper

    return decorator


@kafka_message_handler(topic=settings.KAFKA_AUTH_TO_CORE_TOPIC)
async def handle_user_creation_request(message: dict, db: AsyncSession):
    """
    Handle the creation of a new user based on the incoming Kafka message.
    """
    print("AUTH: Сообщение получено:", message)

    user_data = UserCreate(
        email=message.get("email"),
        username=message.get("username"),
        password=message.get("password"),
        avatar_url=message.get("avatar_url"),
    )

    user = await register_user(user_data=user_data, db=db)

    user_event = {
        "event_type": "USER_CREATED",
        "user_id": str(user.id),
        "avatar_url": user_data.avatar_url,
    }
    await send_message(topic=settings.KAFKA_AUTH_TO_CORE_TOPIC, message=user_event)
    print("AUTH: Сообщение отправлено:", user_event)


@kafka_message_handler(topic=settings.KAFKA_AUTH_TO_CORE_TOPIC)
async def handle_verify_email_request(message: dict, db: AsyncSession):
    """
    Handle the verification of an email token based on the incoming Kafka message.
    """
    print("AUTH: Получено сообщение для подтверждения токена:", message)

    token = message.get("token")
    if not token:
        raise HTTPException(status_code=400, detail="Missing token in message")

    await verify_user_email(token=token, db=db)

    event = {
        "event_type": "USER_EMAIL_VERIFIED",
        "detail": "The user's mail has been verified successfully.",
    }
    await send_message(topic=settings.KAFKA_AUTH_TO_CORE_TOPIC, message=event)


@kafka_message_handler(topic=settings.KAFKA_AUTH_TO_CORE_TOPIC)
async def handle_login_request(message: dict, db: AsyncSession):
    """
    Handle user login based on the incoming Kafka message.
    """
    print("AUTH: Получено сообщение для авторизации:", message)

    credentials = UserLogin(
        email=message.get("email"),
        password=message.get("password"),
    )

    tokens_data = await service_login(credentials=credentials, db=db)

    event = {
        "event_type": "USER_AUTHORIZATION_SUCCESSFUL",
        "detail": "User authorization was successful.",
        **tokens_data,
    }
    await send_message(topic=settings.KAFKA_AUTH_TO_CORE_TOPIC, message=event)


@kafka_message_handler(topic=settings.KAFKA_AUTH_TO_CORE_TOPIC)
async def handle_refresh_request(message: dict):
    """
    Handle token refresh based on the incoming Kafka message.
    """
    print("AUTH: Получено сообщение для обновление токенов:", message)

    data = TokenRefreshRequest(refresh_token=message.get("refresh_token"))

    tokens_data = await service_refresh_token(data=data)

    event = {
        "event_type": "TOKEN_REFRESH_SUCCESSFUL",
        "detail": "User token refreshing was successful.",
        **tokens_data,
    }
    await send_message(topic=settings.KAFKA_AUTH_TO_CORE_TOPIC, message=event)


@kafka_message_handler(topic=settings.KAFKA_AUTH_TO_CORE_TOPIC)
async def handle_password_reset_request(message: dict, db: AsyncSession):
    """Handle password reset request from Kafka message."""
    print("AUTH: Получено сообщение для сброса пароля:", message)
    data = EmailRequest(email=message.get("email"))
    await initiate_password_reset(data=data, db=db)
    event = {
        "event_type": "PASSWORD_RESET_INITIATED",
        "detail": (
            "The token for resetting the user password has been generated and sent to the mail."
        ),
    }
    await send_message(topic=settings.KAFKA_AUTH_TO_CORE_TOPIC, message=event)


@kafka_message_handler(topic=settings.KAFKA_AUTH_TO_CORE_TOPIC)
async def handle_password_reset_confirm_request(message: dict, db: AsyncSession):
    """
    Handle password reset confirmation based on the incoming Kafka message.
    """
    print("AUTH: Получено сообщение для подтверждения сброса пароля:", message)
    data = PasswordResetConfirm(
        token=message.get("token"),
        new_password=message.get("new_password"),
    )
    await reset_password(data=data, db=db)
    event = {
        "event_type": "PASSWORD_RESET_COMPLETED",
        "detail": ("The user's password has been successfully changed."),
    }
    await send_message(topic=settings.KAFKA_AUTH_TO_CORE_TOPIC, message=event)


@kafka_message_handler(topic=settings.KAFKA_AUTH_TO_CORE_TOPIC)
async def handle_resend_verification_request(message: dict, db: AsyncSession):
    """
    Handle resending verification email based on the incoming Kafka message.
    """
    print("AUTH: Получено сообщение для повторной отправки письма верификации:", message)
    data = EmailRequest(email=message.get("email"))
    await resend_verification_email(data=data, db=db)
    event = {
        "event_type": "RESEND_VERIFICATION_COMPLETED",
        "detail": ("Re-sending the verification email was successful."),
    }
    await send_message(topic=settings.KAFKA_AUTH_TO_CORE_TOPIC, message=event)


@kafka_message_handler(topic=settings.KAFKA_AUTH_TO_CORE_TOPIC)
async def handle_authentication_request(message: dict, db: AsyncSession):
    """
    Handle user authentication based on the incoming Kafka message.
    """
    print("AUTH: Получено сообщение для аутентификации:", message)
    data = AuthenticationRequest(token=message.get("token"))
    user = await get_current_user(data=data, db=db)
    event = {
        "event_type": "AUTHENTICATION_COMPLETED",
        "user_id": str(user.id),
        "is_superuser": user.is_superuser,
        "detail": ("The user has successfully authenticated."),
    }
    await send_message(topic=settings.KAFKA_AUTH_TO_CORE_TOPIC, message=event)
