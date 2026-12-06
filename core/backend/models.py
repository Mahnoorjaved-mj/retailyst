"""Core platform tables: stores, branches, users, access, invites and audit log.

Data Hub tables are in core/backend/datahub/models.py.
Every change here needs an Alembic migration and an update to docs/database.md.
"""

import uuid
from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import (
    JSON,
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from core.backend.database import Base
from core.backend.features import AppKey

__all__ = ["AppKey"]  # re-exported for older imports


class Role(StrEnum):
    SUPER_ADMIN = "super_admin"
    STORE_ADMIN = "store_admin"
    STAFF = "staff"


DATE_FORMATS = ("DD/MM/YYYY", "MM/DD/YYYY", "YYYY-MM-DD", "DD-MM-YYYY", "DD.MM.YYYY")
TAX_MODES = ("inclusive", "exclusive")
WEEK_DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")

JSONType = JSON().with_variant(JSONB(), "postgresql")


def _in_list(column: str, values) -> str:
    return f"{column} IN ({', '.join(repr(str(v)) for v in values)})"


class Store(Base):
    __tablename__ = "stores"
    __table_args__ = (
        CheckConstraint("status IN ('active', 'suspended')", name="status"),
        CheckConstraint(_in_list("date_format", DATE_FORMATS), name="date_format"),
        CheckConstraint(_in_list("tax_mode", TAX_MODES), name="tax_mode"),
        CheckConstraint(_in_list("week_start", WEEK_DAYS), name="week_start"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(200))
    country: Mapped[str] = mapped_column(String(2), comment="ISO 3166-1 alpha-2, e.g. PK")
    currency: Mapped[str] = mapped_column(String(3), comment="ISO 4217, e.g. PKR")
    timezone: Mapped[str] = mapped_column(String(64), default="Asia/Karachi")
    date_format: Mapped[str] = mapped_column(
        String(20), default="DD/MM/YYYY", server_default="DD/MM/YYYY"
    )
    tax_mode: Mapped[str] = mapped_column(
        String(10), default="inclusive", server_default="inclusive"
    )
    week_start: Mapped[str] = mapped_column(String(9), default="monday", server_default="monday")
    status: Mapped[str] = mapped_column(String(20), default="active")
    suspended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    branches: Mapped[list["Branch"]] = relationship(back_populates="store")


class Branch(Base):
    __tablename__ = "branches"
    __table_args__ = (UniqueConstraint("store_id", "code", name="uq_branches_store_id_code"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    store_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"), index=True
    )
    code: Mapped[str] = mapped_column(String(50))
    name: Mapped[str] = mapped_column(String(200))

    store: Mapped[Store] = relationship(back_populates="branches")


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(_in_list("role", Role), name="role"),
        # Only the super admin has no store; every other user belongs to one store.
        CheckConstraint("(role = 'super_admin') = (store_id IS NULL)", name="store_matches_role"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    store_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"), index=True
    )
    email: Mapped[str] = mapped_column(String(320), unique=True, comment="Stored in lower case")
    full_name: Mapped[str] = mapped_column(String(200))
    password_hash: Mapped[str | None] = mapped_column(
        String(255), comment="NULL until the user accepts the invite"
    )
    role: Mapped[str] = mapped_column(String(20))
    is_active: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    store: Mapped[Store | None] = relationship()


class StoreApp(Base):
    """Which child apps are switched on for a store. No row = default from features.py."""

    __tablename__ = "store_apps"
    __table_args__ = (CheckConstraint(_in_list("app_key", AppKey), name="app_key"),)

    store_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"), primary_key=True
    )
    app_key: Mapped[str] = mapped_column(String(30), primary_key=True)
    enabled: Mapped[bool] = mapped_column(default=False)


class StoreFeature(Base):
    """Which features are switched on for a store. No row = default from features.py."""

    __tablename__ = "store_features"

    store_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"), primary_key=True
    )
    feature_key: Mapped[str] = mapped_column(String(60), primary_key=True)
    enabled: Mapped[bool] = mapped_column(default=False)


class UserAppAccess(Base):
    """Apps a staff user may open. Store admins can open every app of their store."""

    __tablename__ = "user_app_access"
    __table_args__ = (CheckConstraint(_in_list("app_key", AppKey), name="app_key"),)

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    app_key: Mapped[str] = mapped_column(String(30), primary_key=True)


class UserBranchAccess(Base):
    """Branches a staff user may see. Store admins see every branch of their store."""

    __tablename__ = "user_branch_access"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    branch_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("branches.id", ondelete="CASCADE"), primary_key=True
    )


class UserPermission(Base):
    """Extra rights of a staff user. Store admins have all of them."""

    __tablename__ = "user_permissions"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    can_upload: Mapped[bool] = mapped_column(default=False)
    can_use_whatsapp: Mapped[bool] = mapped_column(default=False)
    can_approve: Mapped[bool] = mapped_column(default=False)


class Invite(Base):
    """One-time link for a new user (kind 'invite') or a password reset ('password_reset')."""

    __tablename__ = "invites"
    __table_args__ = (CheckConstraint("kind IN ('invite', 'password_reset')", name="kind"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[str] = mapped_column(String(20), default="invite", server_default="invite")
    token_hash: Mapped[str] = mapped_column(
        String(64), unique=True, comment="SHA-256 of the token; the token itself is never stored"
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class RefreshToken(Base):
    """One refresh token. Each use gives a new token in the same family (ADR 0018).

    Using a token that was already used revokes the whole family (it may have been stolen).
    """

    __tablename__ = "refresh_tokens"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    family_id: Mapped[uuid.UUID] = mapped_column(index=True, comment="Same for one login")
    token_hash: Mapped[str] = mapped_column(
        String(64), unique=True, comment="SHA-256 of the token; the token itself is never stored"
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    user_agent: Mapped[str | None] = mapped_column(String(300))
    ip: Mapped[str | None] = mapped_column(String(45))


class LoginAttempt(Base):
    """One login try, for the rate limit. Rows older than one day are deleted."""

    __tablename__ = "login_attempts"
    __table_args__ = (
        Index("ix_login_attempts_email_created_at", "email", "created_at"),
        Index("ix_login_attempts_ip_created_at", "ip", "created_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(320), comment="As typed, in lower case")
    ip: Mapped[str] = mapped_column(String(45))
    success: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class WebhookKey(Base):
    """A key a store's POS uses to send sales. The secret is derived, never stored (ADR 0013)."""

    __tablename__ = "webhook_keys"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    store_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"), index=True
    )
    key_id: Mapped[str] = mapped_column(String(40), unique=True, comment="Public, e.g. whk_...")
    label: Mapped[str] = mapped_column(String(100))
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class WebhookEvent(Base):
    """One request from a POS. Saved first, loaded in the background (ADR 0013)."""

    __tablename__ = "webhook_events"
    __table_args__ = (
        CheckConstraint(
            "status IN ('queued', 'processing', 'done', 'rejected', 'failed', 'test')",
            name="status",
        ),
        Index("ix_webhook_events_store_id_received_at", "store_id", "received_at"),
        Index("ix_webhook_events_status", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    store_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("stores.id", ondelete="CASCADE"))
    key_id: Mapped[str] = mapped_column(String(40))
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    payload: Mapped[dict[str, Any]] = mapped_column(JSONType, comment="The request body as sent")
    bills_count: Mapped[int] = mapped_column(default=0)
    is_test: Mapped[bool] = mapped_column(default=False)
    status: Mapped[str] = mapped_column(String(12), default="queued")
    attempts: Mapped[int] = mapped_column(default=0)
    accepted: Mapped[int] = mapped_column(default=0)
    duplicates: Mapped[int] = mapped_column(default=0)
    rejected: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONType, default=list, comment="Bills that failed the checks, with reasons"
    )
    error: Mapped[str | None] = mapped_column(Text, comment="Unexpected error; can be retried")
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class StoreAppState(Base):
    """Per store and app: are the app's results out of date? (ADR 0014)"""

    __tablename__ = "store_app_state"

    store_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"), primary_key=True
    )
    app_key: Mapped[str] = mapped_column(String(30), primary_key=True)
    stale: Mapped[bool] = mapped_column(default=True)
    stale_since: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    stale_reason: Mapped[str | None] = mapped_column(String(30), comment="upload or webhook")
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ModelRun(Base):
    """One evaluation or training result of a model, for any app (shown in reports)."""

    __tablename__ = "model_runs"
    __table_args__ = (Index("ix_model_runs_app_created_at", "app", "created_at"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    app: Mapped[str] = mapped_column(String(30), comment="assortment, stock, pricing, assistant")
    model: Mapped[str] = mapped_column(String(60), comment="e.g. fpgrowth, apriori, popular")
    dataset: Mapped[str] = mapped_column(String(100))
    store_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("stores.id", ondelete="SET NULL"), comment="NULL for public datasets"
    )
    params: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict)
    metrics: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AuditLog(Base):
    __tablename__ = "audit_log"
    __table_args__ = (Index("ix_audit_log_store_id_created_at", "store_id", "created_at"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    store_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("stores.id", ondelete="SET NULL"))
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    action: Mapped[str] = mapped_column(String(100), comment="e.g. auth.login")
    details: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
