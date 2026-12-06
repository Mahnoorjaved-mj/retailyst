"""AI Assistant tables (Phase 5)

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-07
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0010"
down_revision: str | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSONB = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    op.create_table(
        "assistant_messages",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("store_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=True),
        sa.Column(
            "conversation_id", sa.Uuid(), nullable=False, comment="Groups the questions of one chat"
        ),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("answer", sa.Text(), nullable=True),
        sa.Column(
            "tools_used", JSONB, nullable=False, comment="[{name, args, ok, ms, period, branch}]"
        ),
        sa.Column("provider", sa.String(length=20), nullable=True, comment="gemini, groq or fake"),
        sa.Column("model", sa.String(length=80), nullable=True),
        sa.Column("tokens_in", sa.Integer(), nullable=False),
        sa.Column("tokens_out", sa.Integer(), nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=10), nullable=False, comment="ok, error or limit"),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('ok', 'error', 'limit')", name=op.f("ck_assistant_messages_status")
        ),
        sa.ForeignKeyConstraint(
            ["store_id"],
            ["stores.id"],
            name=op.f("fk_assistant_messages_store_id_stores"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_assistant_messages_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_assistant_messages")),
    )
    op.create_index(
        "ix_assistant_messages_store_id_created_at",
        "assistant_messages",
        ["store_id", "created_at"],
    )
    op.create_index(
        "ix_assistant_messages_user_id_conversation_id",
        "assistant_messages",
        ["user_id", "conversation_id"],
    )
    op.create_table(
        "assistant_settings",
        sa.Column("store_id", sa.Uuid(), nullable=False),
        sa.Column("monthly_questions", sa.Integer(), nullable=False, comment="Questions per month"),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["store_id"],
            ["stores.id"],
            name=op.f("fk_assistant_settings_store_id_stores"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("store_id", name=op.f("pk_assistant_settings")),
    )


def downgrade() -> None:
    op.drop_table("assistant_settings")
    op.drop_index("ix_assistant_messages_user_id_conversation_id", table_name="assistant_messages")
    op.drop_index("ix_assistant_messages_store_id_created_at", table_name="assistant_messages")
    op.drop_table("assistant_messages")
