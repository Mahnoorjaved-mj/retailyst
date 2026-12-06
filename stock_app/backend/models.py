"""Stock tables: order settings, forecast runs, forecasts, reorder items and alerts.

Every change needs a migration and an update to docs/database.md.

Storage is kept small for the Neon free plan (ADR 0016): only the latest finished run's
forecasts and reorder items are kept per store (30 days ahead), plus the last 3 runs.
"""

import datetime as dt
import uuid
from decimal import Decimal
from typing import Any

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
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from core.backend.database import Base
from core.backend.models import JSONType

RUN_STATUSES = ("queued", "running", "done", "not_enough_data", "failed")
SETTING_LEVELS = ("store", "category", "product")
ALERT_KINDS = ("stock_out_soon", "dead_stock")


def _store_fk() -> Mapped[uuid.UUID]:
    return mapped_column(ForeignKey("stores.id", ondelete="CASCADE"))


def _branch_fk() -> Mapped[uuid.UUID]:
    return mapped_column(ForeignKey("branches.id", ondelete="CASCADE"))


def _product_fk() -> Mapped[uuid.UUID]:
    return mapped_column(ForeignKey("products.id", ondelete="CASCADE"))


class OrderSetting(Base):
    """Delivery time and safety stock. The most specific row wins: product > category > store."""

    __tablename__ = "order_settings"
    __table_args__ = (
        CheckConstraint("level IN ('store', 'category', 'product')", name="level"),
        CheckConstraint("delivery_days >= 0 AND delivery_days <= 365", name="delivery_days"),
        Index("ix_order_settings_store_id", "store_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    store_id: Mapped[uuid.UUID] = _store_fk()
    level: Mapped[str] = mapped_column(String(10), comment="store, category or product")
    category: Mapped[str | None] = mapped_column(String(150))
    product_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE")
    )
    delivery_days: Mapped[int] = mapped_column(Integer)
    safety_days: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    safety_qty: Mapped[Decimal | None] = mapped_column(Numeric(12, 3))
    updated_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    updated_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class ForecastRun(Base):
    __tablename__ = "forecast_runs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('queued', 'running', 'done', 'not_enough_data', 'failed')", name="status"
        ),
        Index("ix_forecast_runs_store_id_started_at", "store_id", "started_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    store_id: Mapped[uuid.UUID] = _store_fk()
    model: Mapped[str] = mapped_column(String(30), default="auto", comment="auto = best per item")
    horizon_days: Mapped[int] = mapped_column(Integer, default=30)
    status: Mapped[str] = mapped_column(String(16), default="queued")
    trigger: Mapped[str] = mapped_column(String(10), default="manual", comment="manual or auto")
    started_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    finished_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    metrics: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict)
    error: Mapped[str | None] = mapped_column(Text)


class Forecast(Base):
    """Daily forecast per product and branch (latest run only)."""

    __tablename__ = "forecasts"
    __table_args__ = (
        CheckConstraint("confidence IN ('normal', 'low')", name="confidence"),
        Index("ix_forecasts_store_id_product_id_date", "store_id", "product_id", "date"),
        Index("ix_forecasts_run_id", "run_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("forecast_runs.id", ondelete="CASCADE"))
    store_id: Mapped[uuid.UUID] = _store_fk()
    branch_id: Mapped[uuid.UUID] = _branch_fk()
    product_id: Mapped[uuid.UUID] = _product_fk()
    date: Mapped[dt.date] = mapped_column(Date)
    value: Mapped[float] = mapped_column(Float)
    low: Mapped[float] = mapped_column(Float)
    high: Mapped[float] = mapped_column(Float)
    model: Mapped[str] = mapped_column(String(20), comment="naive, ets or lightgbm")
    wape: Mapped[float | None] = mapped_column(Float, comment="Backtest WAPE of the chosen model")
    confidence: Mapped[str] = mapped_column(String(10), default="normal")


class ReorderItem(Base):
    """One row per product and branch with a stock count (latest run only)."""

    __tablename__ = "reorder_items"
    __table_args__ = (
        Index("ix_reorder_items_store_id_branch_id", "store_id", "branch_id"),
        Index("ix_reorder_items_run_id", "run_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("forecast_runs.id", ondelete="CASCADE"))
    store_id: Mapped[uuid.UUID] = _store_fk()
    branch_id: Mapped[uuid.UUID] = _branch_fk()
    product_id: Mapped[uuid.UUID] = _product_fk()
    stock_on_hand: Mapped[float] = mapped_column(Float)
    daily_forecast: Mapped[float] = mapped_column(Float, comment="Average daily forecast")
    delivery_days: Mapped[int] = mapped_column(Integer)
    forecast_during_delivery: Mapped[float] = mapped_column(Float)
    safety_stock: Mapped[float] = mapped_column(Float)
    reorder_qty: Mapped[int] = mapped_column(Integer)
    days_of_cover: Mapped[float | None] = mapped_column(Float, comment="NULL = no sales expected")
    reason: Mapped[str] = mapped_column(Text)


class StockAlert(Base):
    __tablename__ = "stock_alerts"
    __table_args__ = (
        CheckConstraint("kind IN ('stock_out_soon', 'dead_stock')", name="kind"),
        Index("ix_stock_alerts_store_id_created_at", "store_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    store_id: Mapped[uuid.UUID] = _store_fk()
    branch_id: Mapped[uuid.UUID] = _branch_fk()
    product_id: Mapped[uuid.UUID] = _product_fk()
    kind: Mapped[str] = mapped_column(String(20))
    details: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict)
    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    resolved_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
