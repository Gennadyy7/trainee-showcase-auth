import json
from contextlib import asynccontextmanager
from typing import Any, Callable, Optional

from aiokafka import AIOKafkaConsumer, AIOKafkaProducer

from app.core.config import settings


@asynccontextmanager
async def get_kafka_producer():
    """Async context manager for creating and managing a Kafka producer instance."""
    producer = AIOKafkaProducer(
        bootstrap_servers=settings.KAFKA_BOOTSTRAP_SERVERS,
        value_serializer=lambda v: json.dumps(v).encode("utf-8"),
    )
    try:
        await producer.start()
        yield producer
    finally:
        await producer.stop()


@asynccontextmanager
async def get_kafka_consumer(
    topic: str,
    group_id: Optional[str] = None,
    value_deserializer: Callable[[bytes], Any] = lambda v: json.loads(v.decode("utf-8")),
):
    """Async context manager for creating and managing a Kafka consumer instance."""
    consumer = AIOKafkaConsumer(
        topic,
        bootstrap_servers=settings.KAFKA_BOOTSTRAP_SERVERS,
        group_id=group_id,
        auto_offset_reset="earliest",
        enable_auto_commit=True,
        value_deserializer=value_deserializer,
    )
    try:
        await consumer.start()
        yield consumer
    finally:
        await consumer.stop()


async def send_message(topic: str, message: dict):
    """Send a JSON-serializable message to the specified Kafka topic."""
    async with get_kafka_producer() as producer:
        await producer.send_and_wait(topic, message)


async def consume_messages(topic: str, message_handler: Callable):
    """Continuously consume messages from a Kafka topic."""
    async with get_kafka_consumer(topic) as consumer:
        async for message in consumer:
            await message_handler(message.value)
