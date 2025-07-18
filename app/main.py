import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi_pagination import add_pagination

from app.core.config import settings
from app.core.kafka_client import KafkaClient
from app.core.kafka_consumer import start_kafka_consumer

kafka_client = KafkaClient(
    bootstrap_servers=settings.KAFKA_BOOTSTRAP_SERVERS,
    consumer_topic=settings.KAFKA_CORE_TO_AUTH_TOPIC,
    consumer_group_id=None,
    auto_offset_reset="earliest",
)


@asynccontextmanager
async def lifespan(app: FastAPI):  # pylint: disable=unused-argument
    """
    Handle startup and shutdown events using FastAPI's lifespan.
    """
    await kafka_client.start()
    consumer_task = asyncio.create_task(start_kafka_consumer(kafka_client))
    try:
        yield
    finally:
        consumer_task.cancel()
        await asyncio.gather(
            consumer_task,
            kafka_client.stop(),
            return_exceptions=True,
        )


app = FastAPI(
    title="Auth Service",
    description="An authorization service running over Kafka messages, "
    "providing functionality for registration, authentication, "
    "and retrieving user information.",
    lifespan=lifespan,
)

add_pagination(app)
