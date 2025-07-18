from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.message_handlers import kafka_message_handler
from app.auth.schemas import (
    EventType,
    KafkaMessage,
    UserIDRequest,
    UserResponse,
    UserUpdate,
)
from app.core.config import settings
from app.core.kafka_client import KafkaClient
from app.users.dependencies import UserQueryParams
from app.users.services import (
    delete_user_by_id,
    get_user_by_id,
    get_users,
    update_user_by_id,
)


@kafka_message_handler(topic=settings.KAFKA_AUTH_TO_CORE_TOPIC)
async def handle_get_user_request(
    message: KafkaMessage, db: AsyncSession, kafka_client: KafkaClient
):
    """
    Handles the 'GET_USER' request from Kafka, retrieves user data by ID,
    and sends a 'GET_USER_COMPLETED' event back to Kafka with the user information.
    """

    message.payload["id"] = message.payload.pop("user_id", None)
    data = UserIDRequest(**message.payload)

    user_data = await get_user_by_id(data=data, db=db)
    user_response = UserResponse.model_validate(user_data)

    user_event = {
        **user_response.model_dump(mode="json"),
        "event_type": EventType.GET_USER_COMPLETED,
    }
    await kafka_client.send_message(topic=settings.KAFKA_AUTH_TO_CORE_TOPIC, message=user_event)


@kafka_message_handler(topic=settings.KAFKA_AUTH_TO_CORE_TOPIC)
async def handle_get_users_request(
    message: KafkaMessage, db: AsyncSession, kafka_client: KafkaClient
):
    """
    Handles the 'GET_USERS' request from Kafka, retrieves a paginated list of users
    based on query parameters, and sends a 'GET_USERS_COMPLETED' event back to Kafka.
    """
    message_payload = message.payload

    username = message_payload.get("username")
    is_active = message_payload.get("is_active")
    is_superuser = message_payload.get("is_superuser")
    sort = message_payload.get("sort")

    page = message_payload.get("page", 1)
    size = message_payload.get("size", 10)

    params = UserQueryParams(
        username=username,
        is_active=is_active,
        is_superuser=is_superuser,
        sort=sort,
        page=page,
        size=size,
    )

    paginated_users = await get_users(db=db, params=params)

    user_event = {
        "event_type": EventType.GET_USERS_COMPLETED,
        "page": paginated_users.page,
        "size": paginated_users.size,
        "total": paginated_users.total,
        "users": [
            UserResponse.model_validate(user).model_dump(mode="json")
            for user in paginated_users.items
        ],
    }

    await kafka_client.send_message(topic=settings.KAFKA_AUTH_TO_CORE_TOPIC, message=user_event)


@kafka_message_handler(topic=settings.KAFKA_AUTH_TO_CORE_TOPIC)
async def handle_update_user_request(
    message: KafkaMessage, db: AsyncSession, kafka_client: KafkaClient
):
    """
    Handles the 'UPDATE_USER' request from Kafka, updates user data by ID,
    and sends an 'UPDATE_USER_COMPLETED' event back to Kafka with the updated user information.
    """
    message.payload["id"] = message.payload.pop("user_id", None)
    data = UserUpdate(**message.payload)

    user_data = await update_user_by_id(data=data, db=db)
    user_event = {
        **UserResponse.model_validate(user_data).model_dump(mode="json"),
        "event_type": EventType.UPDATE_USER_COMPLETED,
    }
    await kafka_client.send_message(topic=settings.KAFKA_AUTH_TO_CORE_TOPIC, message=user_event)


@kafka_message_handler(topic=settings.KAFKA_AUTH_TO_CORE_TOPIC)
async def handle_delete_user_request(
    message: KafkaMessage, db: AsyncSession, kafka_client: KafkaClient
):
    """
    Handles the 'DELETE_USER' request from Kafka, deletes the user by ID,
    and sends a 'DELETE_USER_COMPLETED' event back to Kafka.
    """
    message.payload["id"] = message.payload.pop("user_id", None)
    request_data = UserIDRequest(**message.payload)

    data = await delete_user_by_id(data=request_data, db=db)
    user_event = {
        **data,
        "event_type": EventType.DELETE_USER_COMPLETED,
    }
    await kafka_client.send_message(topic=settings.KAFKA_AUTH_TO_CORE_TOPIC, message=user_event)
