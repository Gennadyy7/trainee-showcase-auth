import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi_pagination import add_pagination

from app.core.kafka_consumer import start_kafka_consumer


@asynccontextmanager
async def lifespan(app: FastAPI):  # pylint: disable=unused-argument
    """
    Handle startup and shutdown events using FastAPI's lifespan.
    """
    consumer_task = asyncio.create_task(start_kafka_consumer())
    try:
        yield
    finally:
        consumer_task.cancel()
        try:
            await consumer_task
        except asyncio.CancelledError:
            pass


app = FastAPI(
    title="Auth Service",
    description="An authorization service running over Kafka messages, "
    "providing functionality for registration, authentication, "
    "and retrieving user information.",
    lifespan=lifespan,
)

add_pagination(app)
