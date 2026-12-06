"""POS sales webhook: signatures, request shape and loading (ADR 0013).

The POS signs each request:

    X-Retailyst-Key:       whk_...           (public key id)
    X-Retailyst-Timestamp: 1765000000        (Unix seconds)
    X-Retailyst-Signature: sha256=<hex>      HMAC-SHA256(secret, "<timestamp>.<raw body>")

The secret of a key is HMAC-SHA256(WEBHOOK_SIGNING_SECRET, key_id). It is never stored.
"""

import hashlib
import hmac
import secrets
import time
from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

import pandas as pd
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from core.backend.config import settings
from core.backend.datahub.load import insert_bills
from core.backend.datahub.mapping import FIELDS
from core.backend.datahub.service import build_context
from core.backend.datahub.validate import validate_sales
from core.backend.models import Store, User

MAX_BODY_BYTES = 2 * 1024 * 1024
MAX_BILLS = 500


class WebhookAuthError(Exception):
    """The request is not signed correctly. The message is sent back with 401."""


# ---------- Keys and signatures ----------


def new_key_id() -> str:
    return "whk_" + secrets.token_urlsafe(12)


def key_secret(key_id: str) -> str:
    if not settings.webhook_signing_secret:
        raise RuntimeError("WEBHOOK_SIGNING_SECRET is not set.")
    master = settings.webhook_signing_secret.encode()
    return hmac.new(master, key_id.encode(), hashlib.sha256).hexdigest()


def sign(secret: str, timestamp: str, body: bytes) -> str:
    digest = hmac.new(secret.encode(), timestamp.encode() + b"." + body, hashlib.sha256)
    return "sha256=" + digest.hexdigest()


def check_signature(
    key_id: str, timestamp: str | None, signature: str | None, body: bytes, now: float | None = None
) -> None:
    """Raise WebhookAuthError unless the timestamp is fresh and the signature matches."""
    if not timestamp or not signature:
        raise WebhookAuthError("Missing X-Retailyst-Timestamp or X-Retailyst-Signature header.")
    try:
        sent_at = int(timestamp)
    except ValueError as exc:
        raise WebhookAuthError("X-Retailyst-Timestamp must be Unix seconds.") from exc
    now = time.time() if now is None else now
    if abs(now - sent_at) > settings.webhook_max_age_seconds:
        raise WebhookAuthError("The timestamp is too old or in the future. Check the POS clock.")
    expected = sign(key_secret(key_id), timestamp, body)
    if not hmac.compare_digest(expected, signature.strip()):
        raise WebhookAuthError("Invalid key or signature.")


# ---------- Request shape ----------


class WebhookLine(BaseModel):
    sku: str | None = Field(default=None, max_length=100)
    product: str | None = Field(default=None, max_length=300)
    category: str | None = Field(default=None, max_length=150)
    qty: Decimal
    unit_price: Decimal
    discount: Decimal = Decimal(0)


class WebhookBill(BaseModel):
    branch_code: str = Field(min_length=1, max_length=50)
    bill_no: str = Field(min_length=1, max_length=100)
    sold_at: datetime = Field(description="ISO 8601. Without a time zone, the store's zone is used")
    is_refund: bool = False
    lines: list[WebhookLine] = Field(min_length=1, max_length=500)


class WebhookPayload(BaseModel):
    bills: list[WebhookBill] = Field(min_length=1, max_length=MAX_BILLS)


class RejectedBill(BaseModel):
    branch_code: str
    bill_no: str
    reasons: list[str]


class WebhookResult(BaseModel):
    received: int
    accepted: int
    duplicates: int
    rejected: list[RejectedBill]


# ---------- Loading ----------


def _to_rows(payload: WebhookPayload, timezone: str) -> tuple[pd.DataFrame, dict[int, int]]:
    """Flatten bills into the same table shape as an uploaded sales file."""
    zone = ZoneInfo(timezone)
    records, row_to_bill = [], {}
    for bill_index, bill in enumerate(payload.bills):
        sold_at = bill.sold_at
        if sold_at.tzinfo is not None:
            sold_at = sold_at.astimezone(zone).replace(tzinfo=None)
        for line in bill.lines:
            row_to_bill[len(records) + 2] = bill_index  # same numbering as files: header = row 1
            records.append(
                {
                    "branch_code": bill.branch_code,
                    "bill_no": bill.bill_no,
                    "sold_at": sold_at.strftime("%Y-%m-%d %H:%M:%S"),
                    "sku": line.sku or "",
                    "product": line.product or "",
                    "category": line.category or "",
                    "qty": str(line.qty),
                    "unit_price": str(line.unit_price),
                    "discount": str(line.discount),
                    "is_refund": "yes" if bill.is_refund else "",
                }
            )
    return pd.DataFrame(records, dtype=str), row_to_bill


def ingest(db: Session, store: Store, payload: WebhookPayload) -> WebhookResult:
    """Check and save the bills. A bill with any bad line is rejected as a whole."""
    # The POS acts for the whole store, like a Store Admin.
    acting = User(role="store_admin", store_id=store.id)
    ctx = build_context(db, store, acting)
    frame, row_to_bill = _to_rows(payload, store.timezone)
    mapping = {f.name: f.name for f in FIELDS["sales"]}
    result = validate_sales(frame, mapping, ctx)

    reasons: dict[int, list[str]] = {}
    for error in result.errors:
        reasons.setdefault(row_to_bill[error.row_number], []).append(error.reason)
    inserted = insert_bills(db, ctx, result.good, upload_id=None, source="webhook")

    good_bills = {(row["branch_id"], row["bill_no"]) for row in result.good}
    return WebhookResult(
        received=len(payload.bills),
        accepted=len(inserted),
        duplicates=len(good_bills - inserted),
        rejected=[
            RejectedBill(
                branch_code=payload.bills[i].branch_code,
                bill_no=payload.bills[i].bill_no,
                reasons=sorted(set(r)),
            )
            for i, r in sorted(reasons.items())
        ],
    )
