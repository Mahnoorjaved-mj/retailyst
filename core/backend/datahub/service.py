"""Run an upload from start to end, retry or recover it, delete it, and check readiness."""

import logging
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, exists, func, insert, select, text, update
from sqlalchemy.orm import Session

from core.backend.access import store_app_switches, user_branch_ids
from core.backend.app_state import mark_stale
from core.backend.audit import audit
from core.backend.config import settings
from core.backend.database import SessionLocal
from core.backend.datahub.limits import MAX_ROWS, MAX_SAVED_ERRORS
from core.backend.datahub.load import LOADERS
from core.backend.datahub.mapping import mapping_problems
from core.backend.datahub.matching import find_matches
from core.backend.datahub.models import (
    Bill,
    BillLine,
    CostHistory,
    Product,
    StockLevel,
    StoredFile,
    Upload,
    UploadError,
)
from core.backend.datahub.reader import FileProblem, read_table
from core.backend.datahub.validate import VALIDATORS, Context, local_today
from core.backend.features import APPS
from core.backend.models import Branch, Store, User

log = logging.getLogger("retailyst.datahub")

RESTARTED = "The server restarted while this file was processing. Click Retry."
# Uploads with at least this many loaded rows refresh the table statistics (ANALYZE).
ANALYZE_AFTER_ROWS = 10_000
ANALYZE_TABLES = {
    "sales": "bills, bill_lines",
    "products": "products, cost_history",
    "stock": "stock_levels",
}


def build_context(db: Session, store: Store, user: User) -> Context:
    branches = {
        code.upper(): branch_id
        for branch_id, code in db.execute(
            select(Branch.id, Branch.code).where(Branch.store_id == store.id)
        )
    }
    return Context(
        store_id=store.id,
        branches=branches,
        allowed_branch_ids=user_branch_ids(db, user),
        date_format=store.date_format,
        timezone=store.timezone,
        today=local_today(store.timezone),
    )


def _save_errors(db: Session, upload: Upload, errors) -> None:
    rows = [
        {
            "upload_id": upload.id,
            "store_id": upload.store_id,
            "row_number": e.row_number,
            "column": e.column,
            "reason": e.reason[:300],
            "raw": {str(k): str(v) for k, v in e.raw.items()},
        }
        for e in errors[:MAX_SAVED_ERRORS]
    ]
    for start in range(0, len(rows), 2000):
        db.execute(insert(UploadError), rows[start : start + 2000])


def run_upload(db: Session, upload: Upload, content: bytes) -> None:
    """Read, check and load one file. Raises FileProblem for whole-file problems."""
    store = db.get(Store, upload.store_id)
    user = db.get(User, upload.user_id)
    frame = read_table(content, upload.file_name)
    if len(frame) > MAX_ROWS:
        raise FileProblem(
            f"The file has {len(frame):,} rows. The limit is {MAX_ROWS:,} rows per file. "
            "Split it into smaller files (for example one per month)."
        )
    problems = mapping_problems(upload.mapping, upload.kind, list(frame.columns))
    if problems:
        raise FileProblem(" ".join(problems))

    ctx = build_context(db, store, user)
    result = VALIDATORS[upload.kind](frame, upload.mapping, ctx)
    _save_errors(db, upload, result.errors)
    loaded, skipped = LOADERS[upload.kind](db, ctx, upload.id, result.good)

    upload.rows_total = result.rows_total
    upload.rows_bad = len(result.bad_rows)
    upload.rows_ok = loaded
    upload.rows_skipped = skipped
    upload.status = "done"
    upload.finished_at = datetime.now(UTC)
    if len(result.errors) > MAX_SAVED_ERRORS:
        upload.message = f"Only the first {MAX_SAVED_ERRORS:,} rejected rows are kept."
    audit(
        db,
        "data.upload_done",
        user,
        upload.store_id,
        upload_id=upload.id,
        kind=upload.kind,
        file_name=upload.file_name,
        rows_ok=loaded,
        rows_bad=upload.rows_bad,
        rows_skipped=skipped,
    )
    if upload.kind == "sales" and loaded:
        mark_stale(db, upload.store_id, reason="upload")
    db.flush()
    if loaded >= ANALYZE_AFTER_ROWS:
        # Fresh table statistics, so the first app run after a big upload gets a good query
        # plan. PostgreSQL's own auto-analyze can come too late: once a Stock run read its
        # series on old statistics and took 47 minutes instead of 2.
        db.execute(text(f"ANALYZE {ANALYZE_TABLES[upload.kind]}"))
    if upload.kind in ("sales", "products", "stock"):
        find_matches(db, upload.store_id)


def process_upload(upload_id: uuid.UUID, content: bytes | None = None) -> None:
    """Background task: runs after the HTTP response is sent.

    Without `content` (a Retry), the file is read from upload_files. The stored file is
    deleted when the upload is done and kept when it failed, so it can be retried.
    """
    with SessionLocal() as db:
        upload = db.get(Upload, upload_id)
        if upload is None:
            return
        if content is None:
            content = db.scalar(select(StoredFile.content).where(StoredFile.upload_id == upload_id))
            if content is None:
                upload.status = "failed"
                upload.finished_at = datetime.now(UTC)
                upload.message = "The file is no longer kept. Please upload it again."
                db.commit()
                return
        upload.status = "processing"
        db.commit()
        try:
            run_upload(db, upload, content)
            db.execute(delete(StoredFile).where(StoredFile.upload_id == upload_id))
            db.commit()
        except Exception as exc:
            db.rollback()
            if not isinstance(exc, FileProblem):
                log.exception("Upload %s failed", upload_id)
            upload = db.get(Upload, upload_id)
            upload.status = "failed"
            upload.finished_at = datetime.now(UTC)
            upload.message = (
                str(exc)[:2000]
                if isinstance(exc, FileProblem)
                else "Something went wrong while processing the file. Please try again."
            )
            db.commit()


def has_file(db: Session, upload_id: uuid.UUID) -> bool:
    return bool(db.scalar(select(exists().where(StoredFile.upload_id == upload_id))))


def recover_stuck_uploads(db: Session) -> int:
    """At startup: uploads left 'pending' or 'processing' by a restart become 'failed'.

    Their file stays in upload_files, so the user can click Retry. The caller commits.
    Run the API with one worker (ADR 0014), or a restart of one worker would also stop
    uploads that another worker is still processing.
    """
    return db.execute(
        update(Upload)
        .where(Upload.status.in_(("pending", "processing")))
        .values(status="failed", message=RESTARTED, finished_at=datetime.now(UTC))
        .execution_options(synchronize_session=False)
    ).rowcount


def delete_old_upload_files(db: Session) -> int:
    """Delete kept files of uploads older than UPLOAD_FILE_KEEP_DAYS. The caller commits."""
    cutoff = datetime.now(UTC) - timedelta(days=settings.upload_file_keep_days)
    old = select(Upload.id).where(Upload.created_at < cutoff)
    return db.execute(
        delete(StoredFile)
        .where(StoredFile.upload_id.in_(old))
        .execution_options(synchronize_session=False)
    ).rowcount


def delete_upload(db: Session, upload: Upload, user: User) -> dict:
    """Remove every row that came from this upload, then the upload itself."""
    cost_products = set(
        db.scalars(select(CostHistory.product_id).where(CostHistory.upload_id == upload.id))
    )
    counts = {
        "bills": db.execute(delete(Bill).where(Bill.upload_id == upload.id)).rowcount,
        "stock_rows": db.execute(
            delete(StockLevel).where(StockLevel.upload_id == upload.id)
        ).rowcount,
        "cost_rows": db.execute(
            delete(CostHistory).where(CostHistory.upload_id == upload.id)
        ).rowcount,
    }
    # Products this upload created, if nothing else uses them now.
    unused = (
        select(Product.id)
        .where(Product.upload_id == upload.id)
        .where(~exists().where(BillLine.product_id == Product.id))
        .where(~exists().where(StockLevel.product_id == Product.id))
    )
    counts["products"] = db.execute(
        delete(Product).where(Product.id.in_(unused)).execution_options(synchronize_session=False)
    ).rowcount
    # Put back the latest remaining cost for products whose cost came from this upload.
    for product in db.scalars(select(Product).where(Product.id.in_(cost_products))):
        latest = db.scalar(
            select(CostHistory.cost)
            .where(CostHistory.product_id == product.id)
            .order_by(CostHistory.valid_from.desc(), CostHistory.id.desc())
            .limit(1)
        )
        if product.cost_price != latest:
            product.cost_price = latest
    audit(
        db,
        "data.upload_deleted",
        user,
        upload.store_id,
        upload_id=upload.id,
        file_name=upload.file_name,
        kind=upload.kind,
        **counts,
    )
    db.delete(upload)
    return counts


def readiness(db: Session, store_id: uuid.UUID) -> list[dict]:
    """For each app: can it run on the data we have, and what is missing."""
    bills = db.scalar(select(func.count()).select_from(Bill).where(Bill.store_id == store_id))
    multi_item_bills = db.scalar(
        select(func.count()).select_from(
            select(BillLine.bill_id)
            .where(BillLine.store_id == store_id)
            .group_by(BillLine.bill_id)
            .having(func.count(func.distinct(BillLine.product_id)) > 1)
            .limit(1)
            .subquery()
        )
    )
    stock_rows = db.scalar(
        select(func.count()).select_from(StockLevel).where(StockLevel.store_id == store_id)
    )
    costed = db.scalar(
        select(func.count())
        .select_from(Product)
        .where(Product.store_id == store_id, Product.cost_price.is_not(None))
    )
    no_sales = "Upload sales (with bill numbers)."
    missing = {
        "assortment": ([no_sales] if not bills else [])
        + (
            ["Sales with more than one product in a bill."]
            if bills and not multi_item_bills
            else []
        ),
        "stock": ([no_sales] if not bills else [])
        + (["Upload stock levels."] if not stock_rows else []),
        "pricing": ([no_sales] if not bills else [])
        + (["Upload products with cost prices."] if not costed else []),
    }
    others_ready = [key for key, items in missing.items() if not items]
    missing["assistant"] = [] if others_ready else ["At least one other app must be ready first."]
    switches = store_app_switches(db, store_id)
    return [
        {
            "app": key,
            "label": app.label,
            "enabled": switches[key],
            "ready": not missing[key],
            "missing": missing[key],
        }
        for key, app in APPS.items()
    ]


TEMPLATES = {
    "sales": (
        "Branch,Bill No,Date,SKU,Item Desc,Qty,Price,Discount,Refund\n"
        "BR01,BR01-000001,05/10/2026 14:30,SKU-00001,Nestle Milk Pak 1L,2,280.00,0,\n"
        "BR01,BR01-000001,05/10/2026 14:30,SKU-00002,Dawn Bread Large,1,190.00,10,\n"
        'BR02,BR02-000001,05/10/2026 15:05,SKU-00003,Tapal Danedar 950g,1,"1,650.00",0,\n'
        "BR02,BR02-000002,06/10/2026 11:20,SKU-00001,Nestle Milk Pak 1L,-1,280.00,0,Yes\n"
    ),
    "products": (
        "SKU,Product Name,Category,Unit,Cost Price\n"
        "SKU-00001,Nestle Milk Pak 1L,Dairy,L,240.00\n"
        "SKU-00002,Dawn Bread Large,Bakery,pcs,160.00\n"
        "SKU-00003,Tapal Danedar 950g,Tea & Coffee,pack,1400.00\n"
    ),
    "stock": (
        "Branch Code,SKU,Product,Qty On Hand,As Of\n"
        "BR01,SKU-00001,Nestle Milk Pak 1L,48,05/10/2026\n"
        "BR01,SKU-00002,Dawn Bread Large,15,05/10/2026\n"
        "BR02,SKU-00003,Tapal Danedar 950g,0,05/10/2026\n"
    ),
}
