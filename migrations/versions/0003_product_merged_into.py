"""product merged into

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-06
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "products",
        sa.Column(
            "merged_into_id",
            sa.Uuid(),
            nullable=True,
            comment="Set when this product was merged into another one",
        ),
    )
    op.create_foreign_key(
        op.f("fk_products_merged_into_id_products"),
        "products",
        "products",
        ["merged_into_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint(op.f("fk_products_merged_into_id_products"), "products", type_="foreignkey")
    op.drop_column("products", "merged_into_id")
