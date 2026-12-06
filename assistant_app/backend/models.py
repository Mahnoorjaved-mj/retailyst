"""AI Assistant app tables. Every change needs a migration and an update to docs/database.md.

assistant_messages: one row per question (the answer, the tools used, provider and timing).
assistant_settings: optional per-store override of the monthly question limit.
"""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from core.backend.database import Base
from core.backend.models import JSONType

MESSAGE_STATUSES = ("ok", "error", "limit")


class AssistantMessage(Base):
    __tablename__ = "assistant_messages"
    __table_args__ = (
        CheckConstraint("status IN ('ok', 'error', 'limit')", name="status"),
        Index("ix_assistant_messages_store_id_created_at", "store_id", "created_at"),
        Index("ix_assistant_messages_user_id_conversation_id", "user_id", "conversation_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    store_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("stores.id", ondelete="CASCADE"))
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    conversation_id: Mapped[uuid.UUID] = mapped_column(comment="Groups the questions of one chat")
    question: Mapped[str] = mapped_column(Text)
    answer: Mapped[str | None] = mapped_column(Text)
    tools_used: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONType, default=list, comment="[{name, args, ok, ms, period, branch}]"
    )
    provider: Mapped[str | None] = mapped_column(String(20), comment="gemini, groq or fake")
    model: Mapped[str | None] = mapped_column(String(80))
    tokens_in: Mapped[int] = mapped_column(Integer, default=0)
    tokens_out: Mapped[int] = mapped_column(Integer, default=0)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(10), default="ok", comment="ok, error or limit")
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AssistantSetting(Base):
    """Per-store settings. No row = the defaults from .env (ASSISTANT_MONTHLY_QUESTIONS)."""

    __tablename__ = "assistant_settings"

    store_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"), primary_key=True
    )
    monthly_questions: Mapped[int] = mapped_column(Integer, comment="Questions per month")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
