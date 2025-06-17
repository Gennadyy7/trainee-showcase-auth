from datetime import datetime
from enum import Enum
from typing import Annotated, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints


class UserCreate(BaseModel):
    email: EmailStr
    username: Annotated[str, StringConstraints(min_length=3, max_length=150)]
    password: Annotated[str, StringConstraints(min_length=8, max_length=150)]
    avatar_url: Optional[str] = None


class UserLogin(BaseModel):
    email: str
    password: str


class UserResponse(BaseModel):
    id: UUID
    email: EmailStr
    username: str
    created_at: datetime
    is_active: bool
    is_superuser: bool
    confirmed_at: Optional[datetime] = None
    last_login: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class UserUpdate(BaseModel):
    id: UUID
    username: Optional[Annotated[str, StringConstraints(min_length=3, max_length=150)]] = None


class EmailRequest(BaseModel):
    email: EmailStr


class PasswordResetConfirm(BaseModel):
    token: str
    new_password: Annotated[str, StringConstraints(min_length=8)]


class TokenRefreshRequest(BaseModel):
    refresh_token: str


class ValidRoles(str, Enum):
    SUPERUSER = "is_superuser"
    ACTIVE = "is_active"


class KafkaMessage(BaseModel):
    event_type: str
    request_id: str
    payload: dict = Field(default_factory=dict)

    @classmethod
    def parse_raw_message(cls, raw: dict):
        """A constructor that allows you to get a
        prepackaged schema instance for messages
        from kafka from the raw message dictionary."""
        event_type = raw.pop("event_type")
        request_id = raw.pop("request_id")
        return cls(event_type=event_type, request_id=request_id, payload=raw)


class AuthenticationRequest(BaseModel):
    token: str


class UserIDRequest(BaseModel):
    id: UUID
