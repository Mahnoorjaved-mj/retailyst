"""Pricing app tables. Every change needs a migration and an update to docs/database.md.

- price_rules / price_rule_max_prices: the owner's rules (one row per store) and optional
  maximum prices per product.
- pricing_runs: one Pricing analysis. Only the last 3 finished runs per store are kept.
- elasticity: price sensitivity per product, saved per run (deleted with the run).
- price_suggestions: suggested prices and the owner's decision. run_id is NULL-able with
  ON DELETE SET NULL, so accepted and exported suggestions stay when an old run is deleted
  (new and rejected ones of a deleted run are removed by the service first).
- cost_change_alerts: a product's cost went up; the price that keeps the old margin %.

Retailyst never changes prices in the POS: these tables only hold suggestions and decisions.
"""

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from core.backend.database import Base

ROUNDING_MODES = ("none", "end_9", "nearest_5", "nearest_10")
RUN_STATUSES = ("queued", "running", "done", "not_enough_data", "failed")
SUGGESTION_STATUSES = ("new", "accepted", "rejected", "exported")
ELASTICITY_SOURCES = ("own", "category")


def _store_fk() -> Mapped[uuid.UUID]:
    return mapped_column(ForeignKey("stores.id", ondelete="CASCADE"))


def _product_fk() -> Mapped[uuid.UUID]:
    return mapped_column(ForeignKey("products.id", ondelete="CASCADE"))


class PriceRule(Base):
    __tablename__ = "price_rules"
    __table_args__ = (
        CheckConstraint(
            "rounding IN ('none', 'end_9', 'nearest_5', 'nearest_10')", name="rounding"
        ),
        CheckConstraint("min_margin_pct >= 0 AND min_margin_pct < 100", name="min_margin_pct"),
        CheckConstraint("max_change_pct > 0 AND max_change_pct <= 100", name="max_change_pct"),
    )

    store_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"), primary_key=True
    )
    min_margin_pct: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), default=Decimal(10), server_default="10"
    )
    max_change_pct: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), default=Decimal(10), server_default="10"
    )
    rounding: Mapped[str] = mapped_column(String(12), default="none", server_default="none")
    updated_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class PriceRuleMaxPrice(Base):
    __tablename__ = "price_rule_max_prices"
    __table_args__ = (CheckConstraint("max_price > 0", name="max_price"),)

    store_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"), primary_key=True
    )
    product_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"), primary_key=True
    )
    max_price: Mapped[Decimal] = mapped_column(Numeric(12, 2))


class PricingRun(Base):
    __tablename__ = "pricing_runs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('queued', 'running', 'done', 'not_enough_data', 'failed')", name="status"
        ),
        Index("ix_pricing_runs_store_id_started_at", "store_id", "started_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    store_id: Mapped[uuid.UUID] = _store_fk()
    status: Mapped[str] = mapped_column(String(16), default="queued")
    trigger: Mapped[str] = mapped_column(String(10), default="manual", comment="manual or auto")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    products_used: Mapped[int] = mapped_column(Integer, default=0)
    suggestions_made: Mapped[int] = mapped_column(Integer, default=0)
    rule_conflicts: Mapped[int] = mapped_column(
        Integer, default=0, comment="Products skipped because no price meets every rule"
    )
    error: Mapped[str | None] = mapped_column(Text)


class Elasticity(Base):
    __tablename__ = "elasticity"
    __table_args__ = (
        CheckConstraint("source IN ('own', 'category')", name="source"),
        Index("ix_elasticity_run_id_product_id", "run_id", "product_id"),
        Index("ix_elasticity_store_id", "store_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("pricing_runs.id", ondelete="CASCADE"))
    store_id: Mapped[uuid.UUID] = _store_fk()
    product_id: Mapped[uuid.UUID] = _product_fk()
    value: Mapped[float] = mapped_column(Float, comment="Slope of log(qty) on log(price)")
    r2: Mapped[float | None] = mapped_column(Float, comment="NULL for category averages")
    points: Mapped[int] = mapped_column(Integer, comment="Weeks used in the fit")
    source: Mapped[str] = mapped_column(String(10), comment="own or category")


class PriceSuggestion(Base):
    __tablename__ = "price_suggestions"
    __table_args__ = (
        CheckConstraint("status IN ('new', 'accepted', 'rejected', 'exported')", name="status"),
        Index("ix_price_suggestions_store_id_status", "store_id", "status"),
        Index("ix_price_suggestions_run_id", "run_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("pricing_runs.id", ondelete="SET NULL"),
        comment="NULL after the run was deleted (accepted and exported rows are kept)",
    )
    store_id: Mapped[uuid.UUID] = _store_fk()
    product_id: Mapped[uuid.UUID] = _product_fk()
    current_price: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    cost: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    suggested_price: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    elasticity: Mapped[float] = mapped_column(Float)
    elasticity_source: Mapped[str] = mapped_column(String(10))
    reason: Mapped[str] = mapped_column(Text)
    expected_qty_change_pct: Mapped[float] = mapped_column(Float)
    expected_profit_change: Mapped[float] = mapped_column(Float, comment="Per week, net of tax")
    status: Mapped[str] = mapped_column(String(10), default="new", server_default="new")
    decided_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CostChangeAlert(Base):
    __tablename__ = "cost_change_alerts"
    __table_args__ = (
        UniqueConstraint(
            "store_id",
            "product_id",
            "changed_on",
            "new_cost",
            name="uq_cost_change_alerts_product_change",
        ),
        Index("ix_cost_change_alerts_store_id_created_at", "store_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    store_id: Mapped[uuid.UUID] = _store_fk()
    product_id: Mapped[uuid.UUID] = _product_fk()
    old_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    new_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    change_pct: Mapped[float] = mapped_column(Float)
    changed_on: Mapped[date] = mapped_column(Date, comment="valid_from of the new cost")
    current_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    price_to_keep_margin: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolved_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
