"""Pricing app tables (Phase 5)

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-07
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _store_fk(table: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        ["store_id"], ["stores.id"], name=op.f(f"fk_{table}_store_id_stores"), ondelete="CASCADE"
    )


def _product_fk(table: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        ["product_id"],
        ["products.id"],
        name=op.f(f"fk_{table}_product_id_products"),
        ondelete="CASCADE",
    )


def _user_fk(table: str, column: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        [column], ["users.id"], name=op.f(f"fk_{table}_{column}_users"), ondelete="SET NULL"
    )


def _now() -> sa.TextClause:
    return sa.text("now()")


def upgrade() -> None:
    op.create_table(
        "price_rules",
        sa.Column("store_id", sa.Uuid(), nullable=False),
        sa.Column("min_margin_pct", sa.Numeric(5, 2), server_default="10", nullable=False),
        sa.Column("max_change_pct", sa.Numeric(5, 2), server_default="10", nullable=False),
        sa.Column("rounding", sa.String(length=12), server_default="none", nullable=False),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=_now(), nullable=False),
        sa.CheckConstraint(
            "rounding IN ('none', 'end_9', 'nearest_5', 'nearest_10')",
            name=op.f("ck_price_rules_rounding"),
        ),
        sa.CheckConstraint(
            "min_margin_pct >= 0 AND min_margin_pct < 100",
            name=op.f("ck_price_rules_min_margin_pct"),
        ),
        sa.CheckConstraint(
            "max_change_pct > 0 AND max_change_pct <= 100",
            name=op.f("ck_price_rules_max_change_pct"),
        ),
        _store_fk("price_rules"),
        _user_fk("price_rules", "updated_by"),
        sa.PrimaryKeyConstraint("store_id", name=op.f("pk_price_rules")),
    )

    op.create_table(
        "price_rule_max_prices",
        sa.Column("store_id", sa.Uuid(), nullable=False),
        sa.Column("product_id", sa.Uuid(), nullable=False),
        sa.Column("max_price", sa.Numeric(12, 2), nullable=False),
        sa.CheckConstraint("max_price > 0", name=op.f("ck_price_rule_max_prices_max_price")),
        _store_fk("price_rule_max_prices"),
        _product_fk("price_rule_max_prices"),
        sa.PrimaryKeyConstraint("store_id", "product_id", name=op.f("pk_price_rule_max_prices")),
    )

    op.create_table(
        "pricing_runs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("store_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("trigger", sa.String(length=10), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=_now(), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("products_used", sa.Integer(), nullable=False),
        sa.Column("suggestions_made", sa.Integer(), nullable=False),
        sa.Column(
            "rule_conflicts",
            sa.Integer(),
            nullable=False,
            comment="Products skipped because no price meets every rule",
        ),
        sa.Column("error", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "status IN ('queued', 'running', 'done', 'not_enough_data', 'failed')",
            name=op.f("ck_pricing_runs_status"),
        ),
        _store_fk("pricing_runs"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_pricing_runs")),
    )
    op.create_index(
        "ix_pricing_runs_store_id_started_at", "pricing_runs", ["store_id", "started_at"]
    )

    op.create_table(
        "elasticity",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("store_id", sa.Uuid(), nullable=False),
        sa.Column("product_id", sa.Uuid(), nullable=False),
        sa.Column("value", sa.Float(), nullable=False, comment="Slope of log(qty) on log(price)"),
        sa.Column("r2", sa.Float(), nullable=True, comment="NULL for category averages"),
        sa.Column("points", sa.Integer(), nullable=False, comment="Weeks used in the fit"),
        sa.Column("source", sa.String(length=10), nullable=False, comment="own or category"),
        sa.CheckConstraint("source IN ('own', 'category')", name=op.f("ck_elasticity_source")),
        sa.ForeignKeyConstraint(
            ["run_id"],
            ["pricing_runs.id"],
            name=op.f("fk_elasticity_run_id_pricing_runs"),
            ondelete="CASCADE",
        ),
        _store_fk("elasticity"),
        _product_fk("elasticity"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_elasticity")),
    )
    op.create_index("ix_elasticity_run_id_product_id", "elasticity", ["run_id", "product_id"])
    op.create_index("ix_elasticity_store_id", "elasticity", ["store_id"])

    op.create_table(
        "price_suggestions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "run_id",
            sa.Uuid(),
            nullable=True,
            comment="NULL after the run was deleted (accepted and exported rows are kept)",
        ),
        sa.Column("store_id", sa.Uuid(), nullable=False),
        sa.Column("product_id", sa.Uuid(), nullable=False),
        sa.Column("current_price", sa.Numeric(12, 2), nullable=False),
        sa.Column("cost", sa.Numeric(12, 2), nullable=False),
        sa.Column("suggested_price", sa.Numeric(12, 2), nullable=False),
        sa.Column("elasticity", sa.Float(), nullable=False),
        sa.Column("elasticity_source", sa.String(length=10), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("expected_qty_change_pct", sa.Float(), nullable=False),
        sa.Column(
            "expected_profit_change", sa.Float(), nullable=False, comment="Per week, net of tax"
        ),
        sa.Column("status", sa.String(length=10), server_default="new", nullable=False),
        sa.Column("decided_by", sa.Uuid(), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=_now(), nullable=False),
        sa.CheckConstraint(
            "status IN ('new', 'accepted', 'rejected', 'exported')",
            name=op.f("ck_price_suggestions_status"),
        ),
        sa.ForeignKeyConstraint(
            ["run_id"],
            ["pricing_runs.id"],
            name=op.f("fk_price_suggestions_run_id_pricing_runs"),
            ondelete="SET NULL",
        ),
        _store_fk("price_suggestions"),
        _product_fk("price_suggestions"),
        _user_fk("price_suggestions", "decided_by"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_price_suggestions")),
    )
    op.create_index(
        "ix_price_suggestions_store_id_status", "price_suggestions", ["store_id", "status"]
    )
    op.create_index("ix_price_suggestions_run_id", "price_suggestions", ["run_id"])

    op.create_table(
        "cost_change_alerts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("store_id", sa.Uuid(), nullable=False),
        sa.Column("product_id", sa.Uuid(), nullable=False),
        sa.Column("old_cost", sa.Numeric(12, 2), nullable=False),
        sa.Column("new_cost", sa.Numeric(12, 2), nullable=False),
        sa.Column("change_pct", sa.Float(), nullable=False),
        sa.Column("changed_on", sa.Date(), nullable=False, comment="valid_from of the new cost"),
        sa.Column("current_price", sa.Numeric(12, 2), nullable=True),
        sa.Column("price_to_keep_margin", sa.Numeric(12, 2), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=_now(), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_by", sa.Uuid(), nullable=True),
        _store_fk("cost_change_alerts"),
        _product_fk("cost_change_alerts"),
        _user_fk("cost_change_alerts", "resolved_by"),
        sa.UniqueConstraint(
            "store_id",
            "product_id",
            "changed_on",
            "new_cost",
            name="uq_cost_change_alerts_product_change",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_cost_change_alerts")),
    )
    op.create_index(
        "ix_cost_change_alerts_store_id_created_at",
        "cost_change_alerts",
        ["store_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_cost_change_alerts_store_id_created_at", table_name="cost_change_alerts")
    op.drop_table("cost_change_alerts")
    op.drop_index("ix_price_suggestions_run_id", table_name="price_suggestions")
    op.drop_index("ix_price_suggestions_store_id_status", table_name="price_suggestions")
    op.drop_table("price_suggestions")
    op.drop_index("ix_elasticity_store_id", table_name="elasticity")
    op.drop_index("ix_elasticity_run_id_product_id", table_name="elasticity")
    op.drop_table("elasticity")
    op.drop_index("ix_pricing_runs_store_id_started_at", table_name="pricing_runs")
    op.drop_table("pricing_runs")
    op.drop_table("price_rule_max_prices")
    op.drop_table("price_rules")
