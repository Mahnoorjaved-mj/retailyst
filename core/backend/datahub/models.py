"""Data Hub tables: uploads, products, sales (bills and lines), stock and costs.

Every table has store_id so each query can be limited to one store.
High-volume tables use BIGINT keys to save space on the Neon free plan (ADR 0009).
"""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from core.backend.database import Base
from core.backend.models import JSONType

UPLOAD_KINDS = ("sales", "products", "stock")
UPLOAD_STATUSES = ("pending", "processing", "done", "failed")


def _store_fk() -> Mapped[uuid.UUID]:
    return mapped_column(ForeignKey("stores.id", ondelete="CASCADE"))


class Upload(Base):
    __tablename__ = "uploads"
    __table_args__ = (
        CheckConstraint("kind IN ('sales', 'products', 'stock')", name="kind"),
        CheckConstraint("status IN ('pending', 'processing', 'done', 'failed')", name="status"),
        Index("ix_uploads_store_id_created_at", "store_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    store_id: Mapped[uuid.UUID] = _store_fk()
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    file_name: Mapped[str] = mapped_column(String(255))
    kind: Mapped[str] = mapped_column(String(10))
    status: Mapped[str] = mapped_column(String(12), default="pending")
    rows_total: Mapped[int] = mapped_column(Integer, default=0)
    rows_ok: Mapped[int] = mapped_column(Integer, default=0)
    rows_bad: Mapped[int] = mapped_column(Integer, default=0)
    rows_skipped: Mapped[int] = mapped_column(
        Integer, default=0, comment="Rows already loaded before (for example a bill that exists)"
    )
    message: Mapped[str | None] = mapped_column(Text)
    mapping: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class StoredFile(Base):
    """The uploaded file, kept so a failed upload can be retried (ADR 0018).

    Deleted when the upload is done, and after UPLOAD_FILE_KEEP_DAYS days for failed ones.
    """

    __tablename__ = "upload_files"

    upload_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("uploads.id", ondelete="CASCADE"), primary_key=True
    )
    content: Mapped[bytes] = mapped_column(LargeBinary)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Product(Base):
    __tablename__ = "products"
    __table_args__ = (
        Index("ix_products_store_id_name_key", "store_id", "name_key"),
        Index(
            "uq_products_store_id_sku",
            "store_id",
            "sku",
            unique=True,
            postgresql_where=text("sku IS NOT NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    store_id: Mapped[uuid.UUID] = _store_fk()
    sku: Mapped[str | None] = mapped_column(String(100))
    name: Mapped[str] = mapped_column(String(300))
    name_key: Mapped[str] = mapped_column(
        String(300), comment="Cleaned name used to find the same product again"
    )
    category: Mapped[str | None] = mapped_column(String(150))
    unit: Mapped[str | None] = mapped_column(String(30))
    cost_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    is_active: Mapped[bool] = mapped_column(default=True)
    merged_into_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("products.id", ondelete="SET NULL"),
        comment="Set when this product was merged into another one",
    )
    upload_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("uploads.id", ondelete="SET NULL"), comment="Upload that created it"
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Bill(Base):
    __tablename__ = "bills"
    __table_args__ = (
        UniqueConstraint("store_id", "branch_id", "bill_no", name="uq_bills_store_branch_bill_no"),
        CheckConstraint("source IN ('upload', 'webhook')", name="source"),
        Index("ix_bills_store_id_sold_at", "store_id", "sold_at"),
        Index("ix_bills_upload_id", "upload_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    store_id: Mapped[uuid.UUID] = _store_fk()
    branch_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("branches.id", ondelete="CASCADE"))
    bill_no: Mapped[str] = mapped_column(String(100))
    sold_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    total: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    source: Mapped[str] = mapped_column(String(10), default="upload")
    upload_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("uploads.id", ondelete="CASCADE")
    )
    is_refund: Mapped[bool] = mapped_column(default=False)


class BillLine(Base):
    __tablename__ = "bill_lines"
    __table_args__ = (
        Index("ix_bill_lines_bill_id", "bill_id"),
        Index("ix_bill_lines_store_id_product_id", "store_id", "product_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    store_id: Mapped[uuid.UUID] = _store_fk()
    bill_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("bills.id", ondelete="CASCADE"))
    product_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("products.id"))
    qty: Mapped[Decimal] = mapped_column(Numeric(12, 3))
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    discount: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0)


class StockLevel(Base):
    __tablename__ = "stock_levels"
    __table_args__ = (
        UniqueConstraint(
            "store_id", "branch_id", "product_id", "as_of", name="uq_stock_levels_row"
        ),
        Index("ix_stock_levels_store_id_as_of", "store_id", "as_of"),
        Index("ix_stock_levels_upload_id", "upload_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    store_id: Mapped[uuid.UUID] = _store_fk()
    branch_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("branches.id", ondelete="CASCADE"))
    product_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("products.id"))
    qty: Mapped[Decimal] = mapped_column(Numeric(12, 3))
    as_of: Mapped[date] = mapped_column(Date)
    upload_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("uploads.id", ondelete="CASCADE")
    )


class CostHistory(Base):
    __tablename__ = "cost_history"
    __table_args__ = (
        Index("ix_cost_history_store_id_valid_from", "store_id", "valid_from"),
        Index("ix_cost_history_product_id", "product_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    store_id: Mapped[uuid.UUID] = _store_fk()
    product_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"))
    cost: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    valid_from: Mapped[date] = mapped_column(Date)
    upload_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("uploads.id", ondelete="CASCADE")
    )


class UploadError(Base):
    __tablename__ = "upload_errors"
    __table_args__ = (Index("ix_upload_errors_upload_id", "upload_id"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    upload_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("uploads.id", ondelete="CASCADE"))
    store_id: Mapped[uuid.UUID] = _store_fk()
    row_number: Mapped[int] = mapped_column(Integer, comment="Row in the file; the header is row 1")
    column: Mapped[str | None] = mapped_column(String(100))
    reason: Mapped[str] = mapped_column(String(300))
    raw: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict)


class ColumnMapping(Base):
    """The confirmed mapping (our field -> file column) per store and upload kind."""

    __tablename__ = "column_mappings"
    __table_args__ = (CheckConstraint("kind IN ('sales', 'products', 'stock')", name="kind"),)

    store_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"), primary_key=True
    )
    kind: Mapped[str] = mapped_column(String(10), primary_key=True)
    mapping: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class ProductMatchSuggestion(Base):
    """Two products that may be the same item. A person decides; we never merge by ourselves."""

    __tablename__ = "product_match_suggestions"
    __table_args__ = (
        UniqueConstraint("product_a", "product_b", name="uq_product_match_pair"),
        CheckConstraint("status IN ('new', 'merged', 'rejected')", name="status"),
        Index("ix_product_match_suggestions_store_id_status", "store_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    store_id: Mapped[uuid.UUID] = _store_fk()
    product_a: Mapped[uuid.UUID] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"))
    product_b: Mapped[uuid.UUID] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"))
    score: Mapped[float]
    status: Mapped[str] = mapped_column(String(10), default="new")
    decided_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
