from typing import Optional

from aiokafka import AIOKafkaConsumer, AIOKafkaProducer

producer: Optional[AIOKafkaProducer] = None
consumer: Optional[AIOKafkaConsumer] = None
