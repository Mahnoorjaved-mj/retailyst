"""POS sales webhook: signatures, request shape, event queue and loading (ADR 0013).

The POS signs each request:

    X-Retailyst-Key-Id:    whk_...           (public key id; tells us the store)
    X-Retailyst-Timestamp: 1765000000        (Unix seconds)
    X-Retailyst-Signature: sha256=<hex>      HMAC-SHA256(secret, "<timestamp>.<raw body>")

The secret of a key is HMAC-SHA256(WEBHOOK_SIGNING_SECRET, key_id). It is never stored.
Each accepted request is saved in webhook_events and loaded in the background.
"""

import hashlib
import hmac
import logging
import secrets
import time
import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

import pandas as pd
from pydantic import BaseModel, Field
from sqlalchemy import func, select, tuple_, update
from sqlalchemy.orm import Session

from core.backend.app_state import mark_stale
from core.backend.config import settings
from core.backend.database import SessionLocal
from core.backend.datahub.load import insert_bills
from core.backend.datahub.mapping import FIELDS
from core.backend.datahub.models import Bill
from core.backend.datahub.service import build_context
from core.backend.datahub.validate import validate_sales
from core.backend.models import Branch, Store, User, WebhookEvent

log = logging.getLogger("retailyst.webhook")

MAX_BILLS = 500
INGEST_PATH = "/api/v1/ingest/sales"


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
    is_refund: bool = Field(default=False, description="Refund or void: quantities may be negative")
    lines: list[WebhookLine] = Field(min_length=1, max_length=500)


class WebhookPayload(BaseModel):
    test: bool = Field(default=False, description="Check only; nothing is saved")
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


# ---------- Checks and loading (same code as file uploads) ----------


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


def ingest(db: Session, store: Store, payload: WebhookPayload, dry_run=False) -> WebhookResult:
    """Check and save the bills. A bill with any bad line is rejected as a whole."""
    acting = User(role="store_admin", store_id=store.id)  # the POS acts for the whole store
    ctx = build_context(db, store, acting)
    frame, row_to_bill = _to_rows(payload, store.timezone)
    mapping = {f.name: f.name for f in FIELDS["sales"]}
    result = validate_sales(frame, mapping, ctx)

    reasons: dict[int, list[str]] = {}
    for error in result.errors:
        reasons.setdefault(row_to_bill[error.row_number], []).append(error.reason)
    good_bills = {(row["branch_id"], row["bill_no"]) for row in result.good}
    if dry_run:
        inserted = good_bills
    else:
        inserted = insert_bills(db, ctx, result.good, upload_id=None, source="webhook")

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


def existing_bills(db: Session, store_id: uuid.UUID, payload: WebhookPayload) -> set[tuple]:
    """(branch_code, bill_no) pairs of this request that are already saved."""
    branches = {
        code.upper(): branch_id
        for branch_id, code in db.execute(
            select(Branch.id, Branch.code).where(Branch.store_id == store_id)
        )
    }
    wanted = {
        (branches[b.branch_code.upper()], b.bill_no): (b.branch_code, b.bill_no)
        for b in payload.bills
        if b.branch_code.upper() in branches
    }
    if not wanted:
        return set()
    found = db.execute(
        select(Bill.branch_id, Bill.bill_no).where(
            Bill.store_id == store_id, tuple_(Bill.branch_id, Bill.bill_no).in_(list(wanted))
        )
    )
    return {wanted[tuple(row)] for row in found}


def rate_limited(db: Session, store_id: uuid.UUID) -> bool:
    since = datetime.now(UTC) - timedelta(minutes=1)
    recent = db.scalar(
        select(func.count())
        .select_from(WebhookEvent)
        .where(WebhookEvent.store_id == store_id, WebhookEvent.received_at >= since)
    )
    return recent >= settings.webhook_rate_per_minute


def _apply(event: WebhookEvent, result: WebhookResult) -> None:
    event.accepted = result.accepted
    event.duplicates = result.duplicates
    event.rejected = [r.model_dump() for r in result.rejected]
    event.processed_at = datetime.now(UTC)
    event.error = None
    if event.is_test:
        event.status = "test"
    else:
        event.status = "rejected" if result.rejected else "done"


def run_test_event(db: Session, store: Store, event: WebhookEvent) -> WebhookResult:
    """A test sale is checked like a real one, but nothing is saved."""
    payload = WebhookPayload.model_validate(event.payload)
    result = ingest(db, store, payload, dry_run=True)
    event.attempts += 1
    _apply(event, result)
    return result


def process_event(event_id: uuid.UUID) -> None:
    """Background task: load one queued event. Errors are kept on the event for a retry."""
    with SessionLocal() as db:
        event = db.get(WebhookEvent, event_id, with_for_update={"skip_locked": True})
        if event is None or event.status not in ("queued", "failed"):
            return
        event.status = "processing"
        event.attempts += 1
        db.commit()
        try:
            store = db.get(Store, event.store_id)
            payload = WebhookPayload.model_validate(event.payload)
            result = ingest(db, store, payload)
            _apply(event, result)
            if result.accepted:
                mark_stale(db, store.id, reason="webhook")
            db.commit()
        except Exception as exc:
            db.rollback()
            log.exception("Webhook event %s failed", event_id)
            event = db.get(WebhookEvent, event_id)
            event.status = "failed"
            event.error = f"{type(exc).__name__}: {exc}"[:2000]
            event.processed_at = datetime.now(UTC)
            db.commit()


def process_waiting_events(older_than_seconds: int = 60) -> int:
    """Safety net for the scheduler: load events whose background task never ran."""
    cutoff = datetime.now(UTC) - timedelta(seconds=older_than_seconds)
    with SessionLocal() as db:
        ids = list(
            db.scalars(
                select(WebhookEvent.id)
                .where(WebhookEvent.status == "queued", WebhookEvent.received_at < cutoff)
                .order_by(WebhookEvent.received_at)
                .limit(100)
            )
        )
    for event_id in ids:
        process_event(event_id)
    return len(ids)


def recover_stuck_events(db: Session) -> int:
    """At startup: events left 'processing' by a restart become 'failed' (they can be retried).

    'queued' events are loaded again by the scheduler's safety net. The caller commits.
    """
    return db.execute(
        update(WebhookEvent)
        .where(WebhookEvent.status == "processing")
        .values(
            status="failed",
            error="The server restarted while this event was loading. Click Retry.",
            processed_at=datetime.now(UTC),
        )
        .execution_options(synchronize_session=False)
    ).rowcount


def payload_json(payload: WebhookPayload) -> dict[str, Any]:
    return payload.model_dump(mode="json")
