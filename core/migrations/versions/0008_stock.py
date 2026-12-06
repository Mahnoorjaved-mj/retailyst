"""Stock app tables (Phase 4)

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-07
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSONB = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def _fk(table: str, column: str, target: str, ondelete: str = "CASCADE"):
    return sa.ForeignKeyConstraint(
        [column], [f"{target}.id"], name=op.f(f"fk_{table}_{column}_{target}"), ondelete=ondelete
    )


def _owner_fks(table: str) -> list[sa.ForeignKeyConstraint]:
    """store_id, branch_id and product_id foreign keys (all cascade)."""
    return [
        _fk(table, "store_id", "stores"),
        _fk(table, "branch_id", "branches"),
        _fk(table, "product_id", "products"),
    ]


def upgrade() -> None:
    op.create_table(
        "order_settings",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("store_id", sa.Uuid(), nullable=False),
        sa.Column(
            "level", sa.String(length=10), nullable=False, comment="store, category or product"
        ),
        sa.Column("category", sa.String(length=150), nullable=True),
        sa.Column("product_id", sa.Uuid(), nullable=True),
        sa.Column("delivery_days", sa.Integer(), nullable=False),
        sa.Column("safety_days", sa.Numeric(precision=8, scale=2), nullable=True),
        sa.Column("safety_qty", sa.Numeric(precision=12, scale=3), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "level IN ('store', 'category', 'product')", name=op.f("ck_order_settings_level")
        ),
        sa.CheckConstraint(
            "delivery_days >= 0 AND delivery_days <= 365",
            name=op.f("ck_order_settings_delivery_days"),
        ),
        _fk("order_settings", "store_id", "stores"),
        _fk("order_settings", "product_id", "products"),
        _fk("order_settings", "updated_by", "users", "SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_order_settings")),
    )
    op.create_index("ix_order_settings_store_id", "order_settings", ["store_id"])

    op.create_table(
        "forecast_runs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("store_id", sa.Uuid(), nullable=False),
        sa.Column("model", sa.String(length=30), nullable=False, comment="auto = best per item"),
        sa.Column("horizon_days", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("trigger", sa.String(length=10), nullable=False, comment="manual or auto"),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("metrics", JSONB, nullable=False),
        sa.Column("error", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "status IN ('queued', 'running', 'done', 'not_enough_data', 'failed')",
            name=op.f("ck_forecast_runs_status"),
        ),
        _fk("forecast_runs", "store_id", "stores"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_forecast_runs")),
    )
    op.create_index(
        "ix_forecast_runs_store_id_started_at", "forecast_runs", ["store_id", "started_at"]
    )

    op.create_table(
        "forecasts",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("store_id", sa.Uuid(), nullable=False),
        sa.Column("branch_id", sa.Uuid(), nullable=False),
        sa.Column("product_id", sa.Uuid(), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("value", sa.Float(), nullable=False),
        sa.Column("low", sa.Float(), nullable=False),
        sa.Column("high", sa.Float(), nullable=False),
        sa.Column("model", sa.String(length=20), nullable=False, comment="naive, ets or lightgbm"),
        sa.Column("wape", sa.Float(), nullable=True, comment="Backtest WAPE of the chosen model"),
        sa.Column("confidence", sa.String(length=10), nullable=False),
        sa.CheckConstraint("confidence IN ('normal', 'low')", name=op.f("ck_forecasts_confidence")),
        _fk("forecasts", "run_id", "forecast_runs"),
        *_owner_fks("forecasts"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_forecasts")),
    )
    op.create_index(
        "ix_forecasts_store_id_product_id_date", "forecasts", ["store_id", "product_id", "date"]
    )
    op.create_index("ix_forecasts_run_id", "forecasts", ["run_id"])

    op.create_table(
        "reorder_items",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("store_id", sa.Uuid(), nullable=False),
        sa.Column("branch_id", sa.Uuid(), nullable=False),
        sa.Column("product_id", sa.Uuid(), nullable=False),
        sa.Column("stock_on_hand", sa.Float(), nullable=False),
        sa.Column("daily_forecast", sa.Float(), nullable=False, comment="Average daily forecast"),
        sa.Column("delivery_days", sa.Integer(), nullable=False),
        sa.Column("forecast_during_delivery", sa.Float(), nullable=False),
        sa.Column("safety_stock", sa.Float(), nullable=False),
        sa.Column("reorder_qty", sa.Integer(), nullable=False),
        sa.Column("days_of_cover", sa.Float(), nullable=True, comment="NULL = no sales expected"),
        sa.Column("reason", sa.Text(), nullable=False),
        _fk("reorder_items", "run_id", "forecast_runs"),
        *_owner_fks("reorder_items"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_reorder_items")),
    )
    op.create_index(
        "ix_reorder_items_store_id_branch_id", "reorder_items", ["store_id", "branch_id"]
    )
    op.create_index("ix_reorder_items_run_id", "reorder_items", ["run_id"])

    op.create_table(
        "stock_alerts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("store_id", sa.Uuid(), nullable=False),
        sa.Column("branch_id", sa.Uuid(), nullable=False),
        sa.Column("product_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("details", JSONB, nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "kind IN ('stock_out_soon', 'dead_stock')", name=op.f("ck_stock_alerts_kind")
        ),
        *_owner_fks("stock_alerts"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_stock_alerts")),
    )
    op.create_index(
        "ix_stock_alerts_store_id_created_at", "stock_alerts", ["store_id", "created_at"]
    )


def downgrade() -> None:
    op.drop_index("ix_stock_alerts_store_id_created_at", table_name="stock_alerts")
    op.drop_table("stock_alerts")
    op.drop_index("ix_reorder_items_run_id", table_name="reorder_items")
    op.drop_index("ix_reorder_items_store_id_branch_id", table_name="reorder_items")
    op.drop_table("reorder_items")
    op.drop_index("ix_forecasts_run_id", table_name="forecasts")
    op.drop_index("ix_forecasts_store_id_product_id_date", table_name="forecasts")
    op.drop_table("forecasts")
    op.drop_index("ix_forecast_runs_store_id_started_at", table_name="forecast_runs")
    op.drop_table("forecast_runs")
    op.drop_index("ix_order_settings_store_id", table_name="order_settings")
    op.drop_table("order_settings")
