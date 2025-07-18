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
from app.core.database import AsyncSessionLocal
from app.core.kafka_client import KafkaClient
from app.users.message_handlers import (
    handle_delete_user_request,
    handle_get_user_request,
    handle_get_users_request,
    handle_update_user_request,
)


class KafkaMessageRouter:
    _HANDLERS = {
        "USER_CREATION_REQUEST": handle_user_creation_request,
        "VERIFY_EMAIL_REQUEST": handle_verify_email_request,
        "LOGIN_REQUEST": handle_login_request,
        "TOKEN_REFRESH_REQUEST": handle_refresh_request,
        "PASSWORD_RESET_REQUEST": handle_password_reset_request,
        "PASSWORD_RESET_CONFIRM_REQUEST": handle_password_reset_confirm_request,
        "RESEND_VERIFICATION_REQUEST": handle_resend_verification_request,
        "AUTHENTICATION_REQUEST": handle_authentication_request,
        "GET_USER_REQUEST": handle_get_user_request,
        "GET_USERS_REQUEST": handle_get_users_request,
        "UPDATE_USER_REQUEST": handle_update_user_request,
        "DELETE_USER_REQUEST": handle_delete_user_request,
    }

    def __init__(self, kafka_client: KafkaClient):
        """Initialize KafkaMessageRouter with Kafka client."""
        self.kafka_client = kafka_client

    async def message_router(self, message: dict):
        """
        Route incoming Kafka messages to the appropriate handler based on event type.
        """
        async with AsyncSessionLocal() as db:
            parsed_message = KafkaMessage.parse_raw_message(message.copy())
            handler = self._HANDLERS.get(parsed_message.event_type.upper())
            if handler:
                await handler(parsed_message, db, kafka_client=self.kafka_client)


async def start_kafka_consumer(kafka_client: KafkaClient):
    """
    Start consuming messages from Kafka for both user creation and email verification requests.
    """
    router = KafkaMessageRouter(kafka_client)
    await kafka_client.consume_messages(message_handler=router.message_router)
