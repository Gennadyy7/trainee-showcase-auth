from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.status import HTTP_400_BAD_REQUEST

from app.auth.message_handlers import kafka_message_handler
from app.auth.schemas import (
    UserIDRequest,
    UserResponse,
    UserUpdate,
)
from app.core.config import settings
from app.core.kafka_client import send_message
from app.users.dependencies import UserQueryParams
from app.users.services import (
    delete_user_by_id,
    get_user_by_id,
    get_users,
    update_user_by_id,
)


@kafka_message_handler(topic=settings.KAFKA_AUTH_TO_CORE_TOPIC)
async def handle_get_user_request(message: dict, db: AsyncSession):
    """
    Handles the 'GET_USER' request from Kafka, retrieves user data by ID,
    and sends a 'GET_USER_COMPLETED' event back to Kafka with the user information.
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


@kafka_message_handler(topic=settings.KAFKA_AUTH_TO_CORE_TOPIC)
async def handle_get_users_request(message: dict, db: AsyncSession):
    """
    Handles the 'GET_USERS' request from Kafka, retrieves a paginated list of users
    based on query parameters, and sends a 'GET_USERS_COMPLETED' event back to Kafka.
    """
    print("AUTH: Получено сообщение для получения пользователей:", message)
    username = message.get("username")
    is_active = message.get("is_active")
    is_superuser = message.get("is_superuser")
    sort = message.get("sort")

    page = message.get("page", 1)
    size = message.get("size", 10)

    try:
        params = UserQueryParams(
            username=username,
            is_active=is_active,
            is_superuser=is_superuser,
            sort=sort,
            page=page,
            size=size,
        )
    except ValueError as e:
        raise HTTPException(
            status_code=HTTP_400_BAD_REQUEST, detail=f"Invalid parameter: {e}"
        ) from e

    paginated_users = await get_users(db=db, params=params)

    user_event = {
        "event_type": "GET_USERS_COMPLETED",
        "page": paginated_users.page,
        "size": paginated_users.size,
        "total": paginated_users.total,
        "users": [
            UserResponse.model_validate(user).model_dump(mode="json")
            for user in paginated_users.items
        ],
    }

    await send_message(topic=settings.KAFKA_AUTH_TO_CORE_TOPIC, message=user_event)
    print("AUTH: Сообщение отправлено:", user_event)


@kafka_message_handler(topic=settings.KAFKA_AUTH_TO_CORE_TOPIC)
async def handle_update_user_request(message: dict, db: AsyncSession):
    """
    Handles the 'UPDATE_USER' request from Kafka, updates user data by ID,
    and sends an 'UPDATE_USER_COMPLETED' event back to Kafka with the updated user information.
    """
    print("AUTH: Сообщение получено для обновления пользователя:", message)
    data = UserUpdate(
        id=message.get("user_id"),
        username=message.get("username"),
    )
    user_data = await update_user_by_id(data=data, db=db)
    user_event = {
        **UserResponse.model_validate(user_data).model_dump(mode="json"),
        "event_type": "UPDATE_USER_COMPLETED",
    }
    await send_message(topic=settings.KAFKA_AUTH_TO_CORE_TOPIC, message=user_event)
    print("AUTH: Сообщение отправлено после обновления пользователя:", user_event)


@kafka_message_handler(topic=settings.KAFKA_AUTH_TO_CORE_TOPIC)
async def handle_delete_user_request(message: dict, db: AsyncSession):
    """
    Handles the 'DELETE_USER' request from Kafka, deletes the user by ID,
    and sends a 'DELETE_USER_COMPLETED' event back to Kafka.
    """
    print("AUTH: Сообщение получено для удаление пользователя:", message)
    data = UserIDRequest(
        id=message.get("user_id"),
    )
    data = await delete_user_by_id(data=data, db=db)
    user_event = {
        **data,
        "event_type": "DELETE_USER_COMPLETED",
    }
    await send_message(topic=settings.KAFKA_AUTH_TO_CORE_TOPIC, message=user_event)
    print("AUTH: Сообщение отправлено после удаления пользователя:", user_event)
