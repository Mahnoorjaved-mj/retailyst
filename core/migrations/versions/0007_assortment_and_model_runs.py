"""assortment tables and model runs

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-06
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSONB = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")
IDS = postgresql.ARRAY(sa.String(length=36))


def _store_fk(table: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        ["store_id"], ["stores.id"], name=op.f(f"fk_{table}_store_id_stores"), ondelete="CASCADE"
    )


def _run_fk(table: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        ["run_id"],
        ["assoc_runs.id"],
        name=op.f(f"fk_{table}_run_id_assoc_runs"),
        ondelete="CASCADE",
    )


def upgrade() -> None:
    op.create_table(
        "model_runs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("app", sa.String(length=30), nullable=False),
        sa.Column("model", sa.String(length=60), nullable=False),
        sa.Column("dataset", sa.String(length=100), nullable=False),
        sa.Column("store_id", sa.Uuid(), nullable=True),
        sa.Column("params", JSONB, nullable=False),
        sa.Column("metrics", JSONB, nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["store_id"],
            ["stores.id"],
            name=op.f("fk_model_runs_store_id_stores"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_model_runs")),
    )
    op.create_index("ix_model_runs_app_created_at", "model_runs", ["app", "created_at"])

    op.create_table(
        "assoc_runs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("store_id", sa.Uuid(), nullable=False),
        sa.Column("branch_id", sa.Uuid(), nullable=True, comment="NULL = all branches"),
        sa.Column("period_start", sa.Date(), nullable=False),
        sa.Column("period_end", sa.Date(), nullable=False),
        sa.Column("mode", sa.String(length=10), nullable=False),
        sa.Column("min_support", sa.Float(), nullable=False),
        sa.Column("min_confidence", sa.Float(), nullable=False),
        sa.Column("min_lift", sa.Float(), nullable=False),
        sa.Column("bills_used", sa.Integer(), nullable=False),
        sa.Column("items_used", sa.Integer(), nullable=False),
        sa.Column("rules_found", sa.Integer(), nullable=False),
        sa.Column("trigger", sa.String(length=10), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("seconds", sa.Float(), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "status IN ('queued', 'running', 'done', 'not_enough_data', 'failed')",
            name=op.f("ck_assoc_runs_status"),
        ),
        sa.ForeignKeyConstraint(
            ["branch_id"],
            ["branches.id"],
            name=op.f("fk_assoc_runs_branch_id_branches"),
            ondelete="CASCADE",
        ),
        _store_fk("assoc_runs"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_assoc_runs")),
    )
    op.create_index("ix_assoc_runs_store_id_started_at", "assoc_runs", ["store_id", "started_at"])

    op.create_table(
        "assoc_rules",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("store_id", sa.Uuid(), nullable=False),
        sa.Column("antecedent", IDS, nullable=False),
        sa.Column("consequent", IDS, nullable=False),
        sa.Column("support", sa.Float(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("lift", sa.Float(), nullable=False),
        sa.Column("bills_count", sa.Integer(), nullable=False),
        _run_fk("assoc_rules"),
        _store_fk("assoc_rules"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_assoc_rules")),
    )
    op.create_index("ix_assoc_rules_run_id_lift", "assoc_rules", ["run_id", "lift"])
    op.create_index("ix_assoc_rules_store_id", "assoc_rules", ["store_id"])

    op.create_table(
        "assoc_itemsets",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("store_id", sa.Uuid(), nullable=False),
        sa.Column("product_ids", IDS, nullable=False),
        sa.Column("support", sa.Float(), nullable=False),
        sa.Column("lift", sa.Float(), nullable=False),
        sa.Column("size", sa.Integer(), nullable=False),
        sa.Column("bills_count", sa.Integer(), nullable=False),
        _run_fk("assoc_itemsets"),
        _store_fk("assoc_itemsets"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_assoc_itemsets")),
    )
    op.create_index("ix_assoc_itemsets_run_id", "assoc_itemsets", ["run_id"])


def downgrade() -> None:
    op.drop_index("ix_assoc_itemsets_run_id", table_name="assoc_itemsets")
    op.drop_table("assoc_itemsets")
    op.drop_index("ix_assoc_rules_store_id", table_name="assoc_rules")
    op.drop_index("ix_assoc_rules_run_id_lift", table_name="assoc_rules")
    op.drop_table("assoc_rules")
    op.drop_index("ix_assoc_runs_store_id_started_at", table_name="assoc_runs")
    op.drop_table("assoc_runs")
    op.drop_index("ix_model_runs_app_created_at", table_name="model_runs")
    op.drop_table("model_runs")
