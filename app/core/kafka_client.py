import json
import uuid
from contextvars import ContextVar
from typing import Callable, Optional

from aiokafka import AIOKafkaConsumer, AIOKafkaProducer


class KafkaClient:
    """A class to manage Kafka producer and consumer interactions."""

    def __init__(
        self,
        bootstrap_servers: str,
        consumer_topic: str,
        consumer_group_id: Optional[str] = None,
        auto_offset_reset: str = "earliest",
    ):
        """Initialize Kafka client with producer and consumer."""
        self.bootstrap_servers = bootstrap_servers
        self.consumer_topic = consumer_topic
        self.consumer_group_id = consumer_group_id
        self.auto_offset_reset = auto_offset_reset
        self.producer: Optional[AIOKafkaProducer] = None
        self.consumer: Optional[AIOKafkaConsumer] = None
        self._request_id_context: ContextVar[Optional[str]] = ContextVar(
            "current_request_id", default=None
        )

    async def start(self):
        """Initialize and start Kafka producer and consumer."""
        self.producer = AIOKafkaProducer(
            bootstrap_servers=self.bootstrap_servers,
            value_serializer=lambda v: json.dumps(v).encode("utf-8"),
        )
        self.consumer = AIOKafkaConsumer(
            self.consumer_topic,
            bootstrap_servers=self.bootstrap_servers,
            group_id=self.consumer_group_id,
            auto_offset_reset=self.auto_offset_reset,
            enable_auto_commit=True,
            value_deserializer=lambda v: json.loads(v.decode("utf-8")),
        )
        await self.producer.start()
        await self.consumer.start()

    async def stop(self):
        """Stop Kafka producer and consumer."""
        if self.producer:
            await self.producer.stop()
        if self.consumer:
            await self.consumer.stop()

    async def send_message(self, topic: str, message: dict):
        """Send a JSON-serializable message to the Kafka topic."""
        if not self.producer:
            raise RuntimeError("Kafka producer not initialized")

        request_id = self._request_id_context.get()
        if not request_id:
            request_id = str(uuid.uuid4())

        message_with_id = {
            **message,
            "request_id": request_id,
        }
        await self.producer.send_and_wait(topic, message_with_id)

    async def consume_messages(self, message_handler: Callable):
        """Continuously consume messages from the Kafka topic."""
        if not self.consumer:
            raise RuntimeError("Kafka consumer not initialized")

        async for message in self.consumer:
            try:
                message_data = message.value
                request_id = message_data.get("request_id")
                if not request_id:
                    continue
                token = self._request_id_context.set(request_id)
                await message_handler(message_data)
                self._request_id_context.reset(token)
            except Exception:
                pass
