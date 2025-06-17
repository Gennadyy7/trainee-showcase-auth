from app.auth.message_handlers import (
    handle_authentication_request,
    handle_login_request,
    handle_password_reset_confirm_request,
    handle_password_reset_request,
    handle_refresh_request,
    handle_resend_verification_request,
    handle_user_creation_request,
    handle_verify_email_request,
)
from app.auth.schemas import KafkaMessage
from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.core.kafka_client import consume_messages
from app.users.message_handlers import (
    handle_delete_user_request,
    handle_get_user_request,
    handle_get_users_request,
    handle_update_user_request,
)


async def start_kafka_consumer():
    """
    Start consuming messages from Kafka for both user creation and email verification requests.
    """
    message_handlers = {
        "USER_CREATION_REQUEST": lambda message, db: handle_user_creation_request(
            message=message, db=db
        ),
        "VERIFY_EMAIL_REQUEST": lambda message, db: handle_verify_email_request(
            message=message, db=db
        ),
        "LOGIN_REQUEST": lambda message, db: handle_login_request(message=message, db=db),
        "TOKEN_REFRESH_REQUEST": lambda message, _: handle_refresh_request(message),
        "PASSWORD_RESET_REQUEST": lambda message, db: handle_password_reset_request(
            message=message, db=db
        ),
        "PASSWORD_RESET_CONFIRM_REQUEST": lambda message, db: (
            handle_password_reset_confirm_request(message=message, db=db)
        ),
        "RESEND_VERIFICATION_REQUEST": lambda message, db: handle_resend_verification_request(
            message=message, db=db
        ),
        "AUTHENTICATION_REQUEST": lambda message, db: handle_authentication_request(
            message=message, db=db
        ),
        "GET_USER_REQUEST": lambda message, db: handle_get_user_request(message=message, db=db),
        "GET_USERS_REQUEST": lambda message, db: handle_get_users_request(message=message, db=db),
        "UPDATE_USER_REQUEST": lambda message, db: handle_update_user_request(
            message=message, db=db
        ),
        "DELETE_USER_REQUEST": lambda message, db: handle_delete_user_request(
            message=message, db=db
        ),
    }

    async def message_router(message: dict):
        """
        Route incoming Kafka messages to the appropriate handler based on event type.
        """
        async with AsyncSessionLocal() as db:
            parsed_message = KafkaMessage.parse_raw_message(message.copy())
            handler = message_handlers.get(parsed_message.event_type.upper())
            if handler:
                await handler(parsed_message, db)

    await consume_messages(
        topic=settings.KAFKA_CORE_TO_AUTH_TOPIC,
        message_handler=message_router,
    )
