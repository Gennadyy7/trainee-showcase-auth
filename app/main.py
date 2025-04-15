import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi_pagination import add_pagination

from app.auth.router import router as auth_router
from app.core.database import get_db
from app.core.kafka_consumer import start_kafka_consumer
from app.users.router import router as users_router


@asynccontextmanager
async def lifespan(app: FastAPI):  # pylint: disable=unused-argument
    """
    Handle startup and shutdown events using FastAPI's lifespan.
    """
    async for db in get_db():
        asyncio.create_task(start_kafka_consumer(db))
        yield

        print("Shutting down...")


app = FastAPI(lifespan=lifespan)

app.include_router(auth_router)
app.include_router(users_router)

add_pagination(app)
