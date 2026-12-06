"""platform and data hub

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-06
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "column_mappings",
        sa.Column("store_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.String(length=10), nullable=False),
        sa.Column(
            "mapping",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "kind IN ('sales', 'products', 'stock')", name=op.f("ck_column_mappings_kind")
        ),
        sa.ForeignKeyConstraint(
            ["store_id"],
            ["stores.id"],
            name=op.f("fk_column_mappings_store_id_stores"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("store_id", "kind", name=op.f("pk_column_mappings")),
    )
    op.create_table(
        "store_features",
        sa.Column("store_id", sa.Uuid(), nullable=False),
        sa.Column("feature_key", sa.String(length=60), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(
            ["store_id"],
            ["stores.id"],
            name=op.f("fk_store_features_store_id_stores"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("store_id", "feature_key", name=op.f("pk_store_features")),
    )
    op.create_table(
        "invites",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.String(length=20), server_default="invite", nullable=False),
        sa.Column(
            "token_hash",
            sa.String(length=64),
            nullable=False,
            comment="SHA-256 of the token; the token itself is never stored",
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("kind IN ('invite', 'password_reset')", name=op.f("ck_invites_kind")),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_invites_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_invites")),
        sa.UniqueConstraint("token_hash", name=op.f("uq_invites_token_hash")),
    )
    op.create_index(op.f("ix_invites_user_id"), "invites", ["user_id"], unique=False)
    op.create_table(
        "uploads",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("store_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=True),
        sa.Column("file_name", sa.String(length=255), nullable=False),
        sa.Column("kind", sa.String(length=10), nullable=False),
        sa.Column("status", sa.String(length=12), nullable=False),
        sa.Column("rows_total", sa.Integer(), nullable=False),
        sa.Column("rows_ok", sa.Integer(), nullable=False),
        sa.Column("rows_bad", sa.Integer(), nullable=False),
        sa.Column(
            "rows_skipped",
            sa.Integer(),
            nullable=False,
            comment="Rows already loaded before (for example a bill that exists)",
        ),
        sa.Column("message", sa.Text(), nullable=True),
        sa.Column(
            "mapping",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("kind IN ('sales', 'products', 'stock')", name=op.f("ck_uploads_kind")),
        sa.CheckConstraint(
            "status IN ('pending', 'processing', 'done', 'failed')", name=op.f("ck_uploads_status")
        ),
        sa.ForeignKeyConstraint(
            ["store_id"], ["stores.id"], name=op.f("fk_uploads_store_id_stores"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_uploads_user_id_users"), ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_uploads")),
    )
    op.create_index(
        "ix_uploads_store_id_created_at", "uploads", ["store_id", "created_at"], unique=False
    )
    op.create_table(
        "user_app_access",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("app_key", sa.String(length=30), nullable=False),
        sa.CheckConstraint(
            "app_key IN ('assortment', 'stock', 'pricing', 'assistant')",
            name=op.f("ck_user_app_access_app_key"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_user_app_access_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("user_id", "app_key", name=op.f("pk_user_app_access")),
    )
    op.create_table(
        "user_branch_access",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("branch_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["branch_id"],
            ["branches.id"],
            name=op.f("fk_user_branch_access_branch_id_branches"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_user_branch_access_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("user_id", "branch_id", name=op.f("pk_user_branch_access")),
    )
    op.create_table(
        "user_permissions",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("can_upload", sa.Boolean(), nullable=False),
        sa.Column("can_use_whatsapp", sa.Boolean(), nullable=False),
        sa.Column("can_approve", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_user_permissions_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("user_id", name=op.f("pk_user_permissions")),
    )
    op.create_table(
        "bills",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("store_id", sa.Uuid(), nullable=False),
        sa.Column("branch_id", sa.Uuid(), nullable=False),
        sa.Column("bill_no", sa.String(length=100), nullable=False),
        sa.Column("sold_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("total", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("source", sa.String(length=10), nullable=False),
        sa.Column("upload_id", sa.Uuid(), nullable=True),
        sa.Column("is_refund", sa.Boolean(), nullable=False),
        sa.CheckConstraint("source IN ('upload', 'webhook')", name=op.f("ck_bills_source")),
        sa.ForeignKeyConstraint(
            ["branch_id"],
            ["branches.id"],
            name=op.f("fk_bills_branch_id_branches"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["store_id"], ["stores.id"], name=op.f("fk_bills_store_id_stores"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["upload_id"],
            ["uploads.id"],
            name=op.f("fk_bills_upload_id_uploads"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_bills")),
        sa.UniqueConstraint(
            "store_id", "branch_id", "bill_no", name="uq_bills_store_branch_bill_no"
        ),
    )
    op.create_index("ix_bills_store_id_sold_at", "bills", ["store_id", "sold_at"], unique=False)
    op.create_index("ix_bills_upload_id", "bills", ["upload_id"], unique=False)
    op.create_table(
        "products",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("store_id", sa.Uuid(), nullable=False),
        sa.Column("sku", sa.String(length=100), nullable=True),
        sa.Column("name", sa.String(length=300), nullable=False),
        sa.Column(
            "name_key",
            sa.String(length=300),
            nullable=False,
            comment="Cleaned name used to find the same product again",
        ),
        sa.Column("category", sa.String(length=150), nullable=True),
        sa.Column("unit", sa.String(length=30), nullable=True),
        sa.Column("cost_price", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("upload_id", sa.Uuid(), nullable=True, comment="Upload that created it"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["store_id"],
            ["stores.id"],
            name=op.f("fk_products_store_id_stores"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["upload_id"],
            ["uploads.id"],
            name=op.f("fk_products_upload_id_uploads"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_products")),
    )
    op.create_index(
        "ix_products_store_id_name_key", "products", ["store_id", "name_key"], unique=False
    )
    op.create_index(
        "uq_products_store_id_sku",
        "products",
        ["store_id", "sku"],
        unique=True,
        postgresql_where=sa.text("sku IS NOT NULL"),
    )
    op.create_table(
        "upload_errors",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("upload_id", sa.Uuid(), nullable=False),
        sa.Column("store_id", sa.Uuid(), nullable=False),
        sa.Column(
            "row_number",
            sa.Integer(),
            nullable=False,
            comment="Row in the file; the header is row 1",
        ),
        sa.Column("column", sa.String(length=100), nullable=True),
        sa.Column("reason", sa.String(length=300), nullable=False),
        sa.Column(
            "raw",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["store_id"],
            ["stores.id"],
            name=op.f("fk_upload_errors_store_id_stores"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["upload_id"],
            ["uploads.id"],
            name=op.f("fk_upload_errors_upload_id_uploads"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_upload_errors")),
    )
    op.create_index("ix_upload_errors_upload_id", "upload_errors", ["upload_id"], unique=False)
    op.create_table(
        "bill_lines",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("store_id", sa.Uuid(), nullable=False),
        sa.Column("bill_id", sa.BigInteger(), nullable=False),
        sa.Column("product_id", sa.Uuid(), nullable=False),
        sa.Column("qty", sa.Numeric(precision=12, scale=3), nullable=False),
        sa.Column("unit_price", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("discount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.ForeignKeyConstraint(
            ["bill_id"], ["bills.id"], name=op.f("fk_bill_lines_bill_id_bills"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["product_id"], ["products.id"], name=op.f("fk_bill_lines_product_id_products")
        ),
        sa.ForeignKeyConstraint(
            ["store_id"],
            ["stores.id"],
            name=op.f("fk_bill_lines_store_id_stores"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_bill_lines")),
    )
    op.create_index("ix_bill_lines_bill_id", "bill_lines", ["bill_id"], unique=False)
    op.create_index(
        "ix_bill_lines_store_id_product_id", "bill_lines", ["store_id", "product_id"], unique=False
    )
    op.create_table(
        "cost_history",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("store_id", sa.Uuid(), nullable=False),
        sa.Column("product_id", sa.Uuid(), nullable=False),
        sa.Column("cost", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("valid_from", sa.Date(), nullable=False),
        sa.Column("upload_id", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(
            ["product_id"],
            ["products.id"],
            name=op.f("fk_cost_history_product_id_products"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["store_id"],
            ["stores.id"],
            name=op.f("fk_cost_history_store_id_stores"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["upload_id"],
            ["uploads.id"],
            name=op.f("fk_cost_history_upload_id_uploads"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_cost_history")),
    )
    op.create_index("ix_cost_history_product_id", "cost_history", ["product_id"], unique=False)
    op.create_index(
        "ix_cost_history_store_id_valid_from",
        "cost_history",
        ["store_id", "valid_from"],
        unique=False,
    )
    op.create_table(
        "product_match_suggestions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("store_id", sa.Uuid(), nullable=False),
        sa.Column("product_a", sa.Uuid(), nullable=False),
        sa.Column("product_b", sa.Uuid(), nullable=False),
        sa.Column("score", sa.Double(), nullable=False),
        sa.Column("status", sa.String(length=10), nullable=False),
        sa.Column("decided_by", sa.Uuid(), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('new', 'merged', 'rejected')",
            name=op.f("ck_product_match_suggestions_status"),
        ),
        sa.ForeignKeyConstraint(
            ["decided_by"],
            ["users.id"],
            name=op.f("fk_product_match_suggestions_decided_by_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["product_a"],
            ["products.id"],
            name=op.f("fk_product_match_suggestions_product_a_products"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["product_b"],
            ["products.id"],
            name=op.f("fk_product_match_suggestions_product_b_products"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["store_id"],
            ["stores.id"],
            name=op.f("fk_product_match_suggestions_store_id_stores"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_product_match_suggestions")),
        sa.UniqueConstraint("product_a", "product_b", name="uq_product_match_pair"),
    )
    op.create_index(
        "ix_product_match_suggestions_store_id_status",
        "product_match_suggestions",
        ["store_id", "status"],
        unique=False,
    )
    op.create_table(
        "stock_levels",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("store_id", sa.Uuid(), nullable=False),
        sa.Column("branch_id", sa.Uuid(), nullable=False),
        sa.Column("product_id", sa.Uuid(), nullable=False),
        sa.Column("qty", sa.Numeric(precision=12, scale=3), nullable=False),
        sa.Column("as_of", sa.Date(), nullable=False),
        sa.Column("upload_id", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(
            ["branch_id"],
            ["branches.id"],
            name=op.f("fk_stock_levels_branch_id_branches"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["product_id"], ["products.id"], name=op.f("fk_stock_levels_product_id_products")
        ),
        sa.ForeignKeyConstraint(
            ["store_id"],
            ["stores.id"],
            name=op.f("fk_stock_levels_store_id_stores"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["upload_id"],
            ["uploads.id"],
            name=op.f("fk_stock_levels_upload_id_uploads"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_stock_levels")),
        sa.UniqueConstraint(
            "store_id", "branch_id", "product_id", "as_of", name="uq_stock_levels_row"
        ),
    )
    op.create_index(
        "ix_stock_levels_store_id_as_of", "stock_levels", ["store_id", "as_of"], unique=False
    )
    op.create_index("ix_stock_levels_upload_id", "stock_levels", ["upload_id"], unique=False)
    op.add_column(
        "stores",
        sa.Column("date_format", sa.String(length=20), server_default="DD/MM/YYYY", nullable=False),
    )
    op.add_column(
        "stores",
        sa.Column("tax_mode", sa.String(length=10), server_default="inclusive", nullable=False),
    )
    op.add_column(
        "stores",
        sa.Column("week_start", sa.String(length=9), server_default="monday", nullable=False),
    )
    op.add_column("stores", sa.Column("suspended_at", sa.DateTime(timezone=True), nullable=True))
    op.create_check_constraint(
        op.f("ck_stores_date_format"),
        "stores",
        "date_format IN ('DD/MM/YYYY', 'MM/DD/YYYY', 'YYYY-MM-DD', 'DD-MM-YYYY', 'DD.MM.YYYY')",
    )
    op.create_check_constraint(
        op.f("ck_stores_tax_mode"), "stores", "tax_mode IN ('inclusive', 'exclusive')"
    )
    op.create_check_constraint(
        op.f("ck_stores_week_start"),
        "stores",
        "week_start IN ('monday', 'tuesday', 'wednesday', 'thursday', 'friday', "
        "'saturday', 'sunday')",
    )
    op.alter_column(
        "users",
        "password_hash",
        existing_type=sa.VARCHAR(length=255),
        nullable=True,
        comment="NULL until the user accepts the invite",
    )


def downgrade() -> None:
    op.alter_column(
        "users",
        "password_hash",
        existing_type=sa.VARCHAR(length=255),
        nullable=False,
        comment=None,
        existing_comment="NULL until the user accepts the invite",
    )
    op.drop_constraint(op.f("ck_stores_week_start"), "stores", type_="check")
    op.drop_constraint(op.f("ck_stores_tax_mode"), "stores", type_="check")
    op.drop_constraint(op.f("ck_stores_date_format"), "stores", type_="check")
    op.drop_column("stores", "suspended_at")
    op.drop_column("stores", "week_start")
    op.drop_column("stores", "tax_mode")
    op.drop_column("stores", "date_format")
    op.drop_index("ix_stock_levels_upload_id", table_name="stock_levels")
    op.drop_index("ix_stock_levels_store_id_as_of", table_name="stock_levels")
    op.drop_table("stock_levels")
    op.drop_index(
        "ix_product_match_suggestions_store_id_status", table_name="product_match_suggestions"
    )
    op.drop_table("product_match_suggestions")
    op.drop_index("ix_cost_history_store_id_valid_from", table_name="cost_history")
    op.drop_index("ix_cost_history_product_id", table_name="cost_history")
    op.drop_table("cost_history")
    op.drop_index("ix_bill_lines_store_id_product_id", table_name="bill_lines")
    op.drop_index("ix_bill_lines_bill_id", table_name="bill_lines")
    op.drop_table("bill_lines")
    op.drop_index("ix_upload_errors_upload_id", table_name="upload_errors")
    op.drop_table("upload_errors")
    op.drop_index(
        "uq_products_store_id_sku",
        table_name="products",
        postgresql_where=sa.text("sku IS NOT NULL"),
    )
    op.drop_index("ix_products_store_id_name_key", table_name="products")
    op.drop_table("products")
    op.drop_index("ix_bills_upload_id", table_name="bills")
    op.drop_index("ix_bills_store_id_sold_at", table_name="bills")
    op.drop_table("bills")
    op.drop_table("user_permissions")
    op.drop_table("user_branch_access")
    op.drop_table("user_app_access")
    op.drop_index("ix_uploads_store_id_created_at", table_name="uploads")
    op.drop_table("uploads")
    op.drop_index(op.f("ix_invites_user_id"), table_name="invites")
    op.drop_table("invites")
    op.drop_table("store_features")
    op.drop_table("column_mappings")
