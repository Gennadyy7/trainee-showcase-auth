from dotenv import load_dotenv
from pydantic_settings import BaseSettings

load_dotenv()


class Settings(BaseSettings):
    model_config = {
        "extra": "ignore",
        "env_file": ".env",
        "env_file_encoding": "utf-8",
    }

    DB_HOST: str
    DB_PORT: int
    DB_USER: str
    DB_PASSWORD: str
    DB_NAME: str

    REDIS_HOST: str
    REDIS_PORT: str
    REDIS_DB: str

    ACCESS_TOKEN_EXPIRE_MINUTES: int
    REFRESH_TOKEN_EXPIRE_DAYS: int

    CORE_SERVICE_URL: str
    TOKEN_VERIFICATION_PATH: str
    PASSWORD_RESET_CONFIRM_PATH: str

    @property
    def DATABASE_URL(self) -> str:
        """Generate the database connection URL for SQLAlchemy."""
        return (
            f"postgresql+asyncpg://"
            f"{self.DB_USER}:{self.DB_PASSWORD}@"
            f"{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"
        )

    AWS_ACCESS_KEY_ID: str = "test"
    AWS_SECRET_ACCESS_KEY: str = "test"
    AWS_REGION: str = "us-east-1"
    AWS_ENDPOINT_URL: str = "http://localstack:4566"
    EMAIL_FROM: str = "no-reply@yourdomain.com"
    KAFKA_BOOTSTRAP_SERVERS: str = "kafka:29092"

    # Kafka topics
    KAFKA_AUTH_TO_CORE_TOPIC: str = "auth-core"
    KAFKA_CORE_TO_AUTH_TOPIC: str = "core-auth"

    SECRET_KEY: str  # JWT
    EMAIL_TOKEN_EXPIRE_HOURS: int = 24

    REDIS_URL: str = "redis://redis:6379/0"


settings = Settings()
