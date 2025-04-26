from datetime import datetime
from enum import Enum
from typing import Annotated, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, StringConstraints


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
    username: Optional[Annotated[str, StringConstraints(min_length=3, max_length=150)]] = None
    password: Optional[Annotated[str, StringConstraints(min_length=8)]] = None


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


class RolePermissionRequest(BaseModel):
    role: ValidRoles


class AuthenticationRequest(BaseModel):
    token: str


class UserIDRequest(BaseModel):
    id: UUID
