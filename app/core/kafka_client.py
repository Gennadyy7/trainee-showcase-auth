import uuid
from contextvars import ContextVar
from typing import Callable, Optional

from aiokafka import AIOKafkaConsumer, AIOKafkaProducer

from app.core import kafka_state

current_request_id: ContextVar[Optional[str]] = ContextVar("current_request_id", default=None)


async def get_kafka_producer() -> AIOKafkaProducer:
    """Get the initialized Kafka producer instance."""
    if not kafka_state.producer:
        raise RuntimeError("Kafka producer not initialized")
    return kafka_state.producer


async def get_kafka_consumer() -> AIOKafkaConsumer:
    """Get the initialized Kafka consumer instance."""
    if not kafka_state.consumer:
        raise RuntimeError("Kafka consumer not initialized")
    return kafka_state.consumer


async def send_message(topic: str, message: dict):
    """Send a JSON-serializable message to the specified Kafka topic."""
    request_id = current_request_id.get()
    if not request_id:
        request_id = str(uuid.uuid4())
    message_with_id = {
        **message,
        "request_id": request_id,
    }
    producer = await get_kafka_producer()
    await producer.send_and_wait(topic, message_with_id)


async def consume_messages(message_handler: Callable):
    """Continuously consume messages from a Kafka topic."""
    consumer = await get_kafka_consumer()
    async for message in consumer:
        try:
            message_data = message.value
            request_id = message_data.get("request_id")
            if not request_id:
                continue
            token = current_request_id.set(request_id)
            await message_handler(message_data)
            current_request_id.reset(token)

        except Exception:
            pass
