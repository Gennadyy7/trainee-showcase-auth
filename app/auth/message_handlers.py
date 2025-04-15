from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.schemas import UserCreate
from app.auth.services import register_user
from app.core.config import settings
from app.core.kafka_client import send_message


async def handle_user_creation_request(message: dict, db: AsyncSession):
    """
    Handle the creation of a new user based on the incoming Kafka message.
    """
    print("AUTH: Сообщение получено:", message)
    event_type = message.get("event_type")
    if event_type != "USER_CREATION_REQUEST":
        raise ValueError("Invalid event type")

    try:
        user_data = UserCreate(
            email=message.get("email"),
            username=message.get("username"),
            password=message.get("password"),
            avatar_url=message.get("avatar_url"),
        )

        await register_user(user_data=user_data, db=db)
    except HTTPException as exc:
        print(f"Ошибка при регистрации пользователя: {exc.detail}")
        error_message = {
            "event_type": "USER_CREATION_ERROR",
            "error": exc.detail,
            "email": message.get("email"),
        }
        await send_message(topic=settings.KAFKA_AUTH_TO_CORE_TOPIC, message=error_message)
