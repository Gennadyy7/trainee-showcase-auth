import contextvars
import json
import uuid
from contextlib import asynccontextmanager
from typing import Any, Callable, Optional

from aiokafka import AIOKafkaConsumer, AIOKafkaProducer

from app.core.config import settings

current_request_id = contextvars.ContextVar("current_request_id", default=None)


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
    request_id = current_request_id.get()
    if not request_id:
        request_id = str(uuid.uuid4())
    message_with_id = {
        **message,
        "request_id": request_id,
    }
    async with get_kafka_producer() as producer:
        await producer.send_and_wait(topic, message_with_id)


async def consume_messages(topic: str, message_handler: Callable):
    """Continuously consume messages from a Kafka topic."""
    async with get_kafka_consumer(topic) as consumer:
        async for message in consumer:
            try:
                message_data = message.value
                request_id = message_data.get("request_id")
                if not request_id:
                    print("Skipping message without request_id:", message_data)
                    continue
                token = current_request_id.set(request_id)
                await message_handler(message_data)
                current_request_id.reset(token)

            except Exception as e:
                print(f"Error processing message: {e}")
