import uuid

from sqlalchemy import TIMESTAMP, UUID, Boolean, Column, String, func

from .base import Base


class User(Base):
    __tablename__ = "users"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String(255), unique=True, nullable=False)
    username = Column(String(150), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())
    is_active = Column(Boolean, default=True)
    is_superuser = Column(Boolean, default=False)
    confirmed_at = Column(TIMESTAMP(timezone=True), nullable=True)
    last_login = Column(TIMESTAMP(timezone=True), nullable=True)
