from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.message_handlers import kafka_message_handler
from app.auth.schemas import (
    UserIDRequest,
    UserResponse,
)
from app.core.config import settings
from app.core.kafka_client import send_message
from app.users.services import get_user_by_id


@kafka_message_handler(topic=settings.KAFKA_AUTH_TO_CORE_TOPIC)
async def handle_get_me_request(message: dict, db: AsyncSession):
    """
    Handles the 'GET_ME' request from Kafka, retrieves user data by ID,
    and sends a 'GET_ME_COMPLETED' event back to Kafka with the user information.
    """
    print("AUTH: Сообщение получено:", message)

    data = UserIDRequest(id=message.get("user_id"))

    user_data = await get_user_by_id(data=data, db=db)
    user_response = UserResponse.model_validate(user_data)

    user_event = {
        **user_response.model_dump(mode="json"),
        "event_type": "GET_USER_COMPLETED",
    }
    await send_message(topic=settings.KAFKA_AUTH_TO_CORE_TOPIC, message=user_event)
    print("AUTH: Сообщение отправлено:", user_event)
