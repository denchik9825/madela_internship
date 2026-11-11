import uuid
import datetime

from app.database.db import Base
from sqlalchemy import UUID, String, Text, Integer, BigInteger, DateTime, func
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import JSONB


class Notification(Base):
    __tablename__ = "notification"
    id: Mapped[uuid.UUID]=mapped_column(UUID(as_uuid=True),primary_key=True, default=uuid.uuid4)
    dedupe_key: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    event_type: Mapped[str] = mapped_column(String(255), nullable=False)
    chat_id: Mapped[str] = mapped_column(String(64), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    order_id: Mapped[int|None] = mapped_column(Integer, nullable=True)
    user_id: Mapped[uuid.UUID|None] = mapped_column(UUID(as_uuid=True),nullable=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending", server_default="pending")
    telegram_message_id: Mapped[int|None] = mapped_column(BigInteger, nullable=True)
    sent_at: Mapped[datetime.datetime|None] = mapped_column(DateTime(timezone=True), nullable=True)
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True),server_default=func.now(), nullable=False)