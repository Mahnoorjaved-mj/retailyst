"""Assortment tables: analysis runs, association rules and frequent item sets.

Storage is capped for the Neon free plan (ADR 0015): per run at most 5,000 rules and
1,000 item sets, and only the last 3 runs per store and branch are kept.
"""

import uuid
from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from core.backend.database import Base

RUN_STATUSES = ("queued", "running", "done", "not_enough_data", "failed")


class AssocRun(Base):
    __tablename__ = "assoc_runs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('queued', 'running', 'done', 'not_enough_data', 'failed')", name="status"
        ),
        Index("ix_assoc_runs_store_id_started_at", "store_id", "started_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    store_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("stores.id", ondelete="CASCADE"))
    branch_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("branches.id", ondelete="CASCADE"), comment="NULL = all branches"
    )
    period_start: Mapped[date] = mapped_column(Date)
    period_end: Mapped[date] = mapped_column(Date)
    mode: Mapped[str] = mapped_column(String(10), comment="strong, medium, all or expert")
    min_support: Mapped[float] = mapped_column(Float)
    min_confidence: Mapped[float] = mapped_column(Float)
    min_lift: Mapped[float] = mapped_column(Float)
    bills_used: Mapped[int] = mapped_column(Integer, default=0)
    items_used: Mapped[int] = mapped_column(Integer, default=0)
    rules_found: Mapped[int] = mapped_column(Integer, default=0)
    trigger: Mapped[str] = mapped_column(String(10), default="manual", comment="manual or auto")
    status: Mapped[str] = mapped_column(String(16), default="queued")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    seconds: Mapped[float | None] = mapped_column(Float, comment="Mining time")
    error: Mapped[str | None] = mapped_column(Text)


class AssocRule(Base):
    __tablename__ = "assoc_rules"
    __table_args__ = (
        Index("ix_assoc_rules_run_id_lift", "run_id", "lift"),
        Index("ix_assoc_rules_store_id", "store_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("assoc_runs.id", ondelete="CASCADE"))
    store_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("stores.id", ondelete="CASCADE"))
    antecedent: Mapped[list[str]] = mapped_column(ARRAY(String(36)), comment="Product IDs")
    consequent: Mapped[list[str]] = mapped_column(ARRAY(String(36)), comment="Product IDs")
    support: Mapped[float] = mapped_column(Float)
    confidence: Mapped[float] = mapped_column(Float)
    lift: Mapped[float] = mapped_column(Float)
    bills_count: Mapped[int] = mapped_column(Integer)


class AssocItemset(Base):
    __tablename__ = "assoc_itemsets"
    __table_args__ = (Index("ix_assoc_itemsets_run_id", "run_id"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("assoc_runs.id", ondelete="CASCADE"))
    store_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("stores.id", ondelete="CASCADE"))
    product_ids: Mapped[list[str]] = mapped_column(ARRAY(String(36)))
    support: Mapped[float] = mapped_column(Float)
    lift: Mapped[float] = mapped_column(Float, comment="support / product of item supports")
    size: Mapped[int] = mapped_column(Integer)
    bills_count: Mapped[int] = mapped_column(Integer)
