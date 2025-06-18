import asyncio
import json
from contextlib import asynccontextmanager

from aiokafka import AIOKafkaConsumer, AIOKafkaProducer
from fastapi import FastAPI
from fastapi_pagination import add_pagination

from app.core import kafka_state
from app.core.config import settings
from app.core.kafka_consumer import start_kafka_consumer


@asynccontextmanager
async def lifespan(app: FastAPI):  # pylint: disable=unused-argument
    """
    Handle startup and shutdown events using FastAPI's lifespan.
    """
    kafka_state.producer = AIOKafkaProducer(
        bootstrap_servers=settings.KAFKA_BOOTSTRAP_SERVERS,
        value_serializer=lambda v: json.dumps(v).encode("utf-8"),
    )
    await kafka_state.producer.start()

    kafka_state.consumer = AIOKafkaConsumer(
        settings.KAFKA_CORE_TO_AUTH_TOPIC,
        bootstrap_servers=settings.KAFKA_BOOTSTRAP_SERVERS,
        group_id=None,
        auto_offset_reset="earliest",
        enable_auto_commit=True,
        value_deserializer=lambda v: json.loads(v.decode("utf-8")),
    )
    await kafka_state.consumer.start()

    consumer_task = asyncio.create_task(start_kafka_consumer())
    try:
        yield
    finally:
        consumer_task.cancel()
        await asyncio.gather(
            consumer_task,
            kafka_state.producer.stop(),
            kafka_state.consumer.stop(),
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
