from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.message_handlers import handle_user_creation_request
from app.core.config import settings
from app.core.kafka_client import consume_messages


async def start_kafka_consumer(db: AsyncSession):
    """
    Start consuming messages from Kafka for user creation requests.
    """
    await consume_messages(
        topic=settings.KAFKA_CORE_TO_AUTH_TOPIC,
        message_handler=lambda message: handle_user_creation_request(message, db),
    )
