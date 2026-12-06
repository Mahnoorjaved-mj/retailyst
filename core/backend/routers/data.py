"""Data Hub routes: preview, mapping, uploads, report, readiness, templates, product matching.

The store always comes from the logged-in user. Changing data needs the can_upload permission.
"""

import csv
import io
import json
import uuid
from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import (
    APIRouter,
    BackgroundTasks,
    File,
    Form,
    HTTPException,
    Query,
    Response,
    UploadFile,
    status,
)
from pydantic import BaseModel
from sqlalchemy import exists, select
from sqlalchemy.orm import aliased

from core.backend.audit import audit
from core.backend.datahub.limits import MAX_FILE_BYTES, MAX_ROWS, PREVIEW_ROWS
from core.backend.datahub.mapping import FIELDS, ONE_OF, guess_mapping, mapping_problems
from core.backend.datahub.matching import MergeProblem, merge_products
from core.backend.datahub.models import (
    ColumnMapping,
    Product,
    ProductMatchSuggestion,
    StoredFile,
    Upload,
)
from core.backend.datahub.models import UploadError as UploadErrorRow
from core.backend.datahub.reader import FileProblem, file_extension, read_table
from core.backend.datahub.service import (
    TEMPLATES,
    delete_upload,
    has_file,
    process_upload,
    readiness,
)
from core.backend.deps import ActiveStore, CurrentUser, DbSession, Uploader
from core.backend.models import User

router = APIRouter(prefix="/data", tags=["data hub"])

Kind = Literal["sales", "products", "stock"]


# ---------- Shapes ----------


class FieldOut(BaseModel):
    name: str
    label: str
    required: bool


class PreviewOut(BaseModel):
    kind: Kind
    file_name: str
    columns: list[str]
    sample_rows: list[dict[str, str]]
    fields: list[FieldOut]
    one_of: list[str]
    guessed_mapping: dict[str, str]
    saved_mapping: dict[str, str] | None
    problems: list[str]


class MappingIn(BaseModel):
    mapping: dict[str, str]


class MappingOut(BaseModel):
    kind: Kind
    mapping: dict[str, str]
    updated_at: datetime


class UploadOut(BaseModel):
    id: uuid.UUID
    kind: str
    file_name: str
    status: str
    rows_total: int
    rows_ok: int
    rows_bad: int
    rows_skipped: int
    message: str | None
    uploaded_by: str | None
    created_at: datetime
    finished_at: datetime | None
    can_retry: bool = False


class ReadinessOut(BaseModel):
    app: str
    label: str
    enabled: bool
    ready: bool
    missing: list[str]


class MatchProduct(BaseModel):
    id: uuid.UUID
    sku: str | None
    name: str
    category: str | None


class MatchOut(BaseModel):
    id: uuid.UUID
    score: float
    status: str
    product_a: MatchProduct
    product_b: MatchProduct
    created_at: datetime


class MergeIn(BaseModel):
    keep: Literal["a", "b"] = "a"


# ---------- Helpers ----------


async def _read_upload(file: UploadFile) -> bytes:
    file_extension(file.filename or "")
    content = await file.read(MAX_FILE_BYTES + 1)
    if len(content) > MAX_FILE_BYTES:
        raise FileProblem(f"The file is larger than {MAX_FILE_BYTES // (1024 * 1024)} MB.")
    return content


def _file_problem(exc: FileProblem) -> HTTPException:
    return HTTPException(status.HTTP_400_BAD_REQUEST, str(exc))


def _get_upload(db: DbSession, store_id: uuid.UUID, upload_id: uuid.UUID) -> Upload:
    upload = db.get(Upload, upload_id)
    if upload is None or upload.store_id != store_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Upload not found.")
    return upload


def _upload_out(upload: Upload, email: str | None, file_kept: bool = False) -> UploadOut:
    return UploadOut(
        id=upload.id,
        kind=upload.kind,
        file_name=upload.file_name,
        status=upload.status,
        rows_total=upload.rows_total,
        rows_ok=upload.rows_ok,
        rows_bad=upload.rows_bad,
        rows_skipped=upload.rows_skipped,
        message=upload.message,
        uploaded_by=email,
        created_at=upload.created_at,
        finished_at=upload.finished_at,
        can_retry=upload.status == "failed" and file_kept,
    )


def _file_kept():
    """Column: is the file of this upload still kept (for a Retry)?"""
    return exists().where(StoredFile.upload_id == Upload.id).label("file_kept")


def _saved_mapping(db: DbSession, store_id: uuid.UUID, kind: str) -> dict[str, str] | None:
    row = db.get(ColumnMapping, (store_id, kind))
    return dict(row.mapping) if row else None


# ---------- Mapping and preview ----------


@router.post("/uploads/preview")
async def preview(
    store: ActiveStore,
    user: Uploader,
    db: DbSession,
    kind: Annotated[Kind, Form()],
    file: Annotated[UploadFile, File()],
) -> PreviewOut:
    """Read the header and the first rows, and guess which column is which field."""
    try:
        frame = read_table(await _read_upload(file), file.filename or "", nrows=PREVIEW_ROWS)
    except FileProblem as exc:
        raise _file_problem(exc) from exc
    columns = list(frame.columns)
    guessed = guess_mapping(columns, kind)
    saved = _saved_mapping(db, store.id, kind)
    usable_saved = saved if saved and not mapping_problems(saved, kind, columns) else None
    return PreviewOut(
        kind=kind,
        file_name=file.filename or "",
        columns=columns,
        sample_rows=[{k: str(v) for k, v in r.items()} for r in frame.to_dict("records")],
        fields=[FieldOut(**f.__dict__) for f in FIELDS[kind]],
        one_of=list(ONE_OF.get(kind, ())),
        guessed_mapping=guessed,
        saved_mapping=saved,
        problems=mapping_problems(usable_saved or guessed, kind, columns),
    )


@router.get("/mappings/{kind}")
def get_mapping(kind: Kind, store: ActiveStore, user: CurrentUser, db: DbSession) -> MappingOut:
    row = db.get(ColumnMapping, (store.id, kind))
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No saved mapping yet.")
    return MappingOut(kind=kind, mapping=row.mapping, updated_at=row.updated_at)


@router.put("/mappings/{kind}")
def save_mapping(
    kind: Kind, body: MappingIn, store: ActiveStore, user: Uploader, db: DbSession
) -> MappingOut:
    mapping = {field: column for field, column in body.mapping.items() if column}
    problems = [p for p in mapping_problems(mapping, kind, list(mapping.values())) if p]
    if problems:
        raise HTTPException(422, " ".join(problems))
    row = db.get(ColumnMapping, (store.id, kind)) or ColumnMapping(store_id=store.id, kind=kind)
    row.mapping = mapping
    row.updated_at = datetime.now(UTC)
    db.add(row)
    audit(db, "data.mapping_saved", user, store.id, kind=kind, mapping=mapping)
    db.commit()
    return MappingOut(kind=kind, mapping=row.mapping, updated_at=row.updated_at)


# ---------- Uploads ----------


@router.post("/uploads", status_code=status.HTTP_202_ACCEPTED)
async def create_upload(
    store: ActiveStore,
    user: Uploader,
    db: DbSession,
    background: BackgroundTasks,
    kind: Annotated[Kind, Form()],
    file: Annotated[UploadFile, File()],
    mapping: Annotated[str | None, Form(description="JSON {field: column}; optional")] = None,
) -> UploadOut:
    """Save the upload and process it in the background. Poll GET /data/uploads/{id}."""
    try:
        content = await _read_upload(file)
    except FileProblem as exc:
        raise _file_problem(exc) from exc

    if mapping:
        try:
            chosen = {k: v for k, v in json.loads(mapping).items() if v}
        except (ValueError, AttributeError) as exc:
            raise HTTPException(422, "The mapping must be a JSON object.") from exc
    else:
        chosen = _saved_mapping(db, store.id, kind)
        if chosen is None:
            try:
                header = read_table(content, file.filename or "", nrows=1)
            except FileProblem as exc:
                raise _file_problem(exc) from exc
            chosen = guess_mapping(list(header.columns), kind)

    upload = Upload(
        store_id=store.id,
        user_id=user.id,
        file_name=(file.filename or "upload")[:255],
        kind=kind,
        status="pending",
        mapping=chosen,
    )
    db.add(upload)
    db.flush()
    # Kept until the upload is done, so a failed upload can be retried (ADR 0018).
    db.add(StoredFile(upload_id=upload.id, content=content))
    db.commit()
    background.add_task(process_upload, upload.id, content)
    return _upload_out(upload, user.email)


@router.get("/uploads")
def list_uploads(
    store: ActiveStore,
    user: CurrentUser,
    db: DbSession,
    kind: Kind | None = None,
    limit: int = Query(default=50, ge=1, le=200),
) -> list[UploadOut]:
    query = (
        select(Upload, User.email, _file_kept())
        .outerjoin(User, User.id == Upload.user_id)
        .where(Upload.store_id == store.id)
        .order_by(Upload.created_at.desc())
        .limit(limit)
    )
    if kind:
        query = query.where(Upload.kind == kind)
    return [_upload_out(upload, email, kept) for upload, email, kept in db.execute(query)]


@router.get("/uploads/{upload_id}")
def get_upload(
    upload_id: uuid.UUID, store: ActiveStore, user: CurrentUser, db: DbSession
) -> UploadOut:
    upload = _get_upload(db, store.id, upload_id)
    email = db.scalar(select(User.email).where(User.id == upload.user_id))
    kept = upload.status == "failed" and has_file(db, upload.id)
    return _upload_out(upload, email, kept)


@router.post("/uploads/{upload_id}/retry", status_code=status.HTTP_202_ACCEPTED)
def retry_upload(
    upload_id: uuid.UUID,
    store: ActiveStore,
    user: Uploader,
    db: DbSession,
    background: BackgroundTasks,
) -> UploadOut:
    """Process a failed upload again from its kept file. 409 if it cannot be retried."""
    upload = _get_upload(db, store.id, upload_id)
    if upload.status != "failed":
        raise HTTPException(status.HTTP_409_CONFLICT, "Only failed uploads can be retried.")
    if not has_file(db, upload.id):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "The file is no longer kept. Please upload it again."
        )
    upload.status = "pending"
    upload.message = None
    upload.finished_at = None
    audit(db, "data.upload_retried", user, store.id, upload_id=upload.id)
    db.commit()
    background.add_task(process_upload, upload.id)
    email = db.scalar(select(User.email).where(User.id == upload.user_id))
    return _upload_out(upload, email)


@router.get("/uploads/{upload_id}/errors.csv")
def upload_errors_csv(
    upload_id: uuid.UUID, store: ActiveStore, user: CurrentUser, db: DbSession
) -> Response:
    """Rejected rows with the reason, as a CSV file. Open it in Excel, fix, upload again."""
    upload = _get_upload(db, store.id, upload_id)
    errors = db.scalars(
        select(UploadErrorRow)
        .where(UploadErrorRow.upload_id == upload.id)
        .order_by(UploadErrorRow.row_number, UploadErrorRow.id)
    ).all()
    file_columns: list[str] = []
    for error in errors:
        for column in error.raw:
            if column not in file_columns:
                file_columns.append(column)
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["Row", "Column", "Reason", *file_columns])
    for error in errors:
        writer.writerow(
            [error.row_number, error.column or "", error.reason]
            + [error.raw.get(c, "") for c in file_columns]
        )
    name = upload.file_name.rsplit(".", 1)[0]
    return Response(
        content="﻿" + out.getvalue(),  # BOM so Excel opens it as UTF-8
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{name}-rejected-rows.csv"'},
    )


@router.delete("/uploads/{upload_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_upload(
    upload_id: uuid.UUID, store: ActiveStore, user: Uploader, db: DbSession
) -> Response:
    upload = _get_upload(db, store.id, upload_id)
    if upload.status in ("pending", "processing"):
        raise HTTPException(status.HTTP_409_CONFLICT, "Wait until the upload has finished.")
    delete_upload(db, upload, user)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------- Readiness and templates ----------


@router.get("/readiness")
def get_readiness(store: ActiveStore, user: CurrentUser, db: DbSession) -> list[ReadinessOut]:
    return [ReadinessOut(**item) for item in readiness(db, store.id)]


@router.get("/limits")
def get_limits(user: CurrentUser) -> dict:
    return {"max_file_mb": MAX_FILE_BYTES // (1024 * 1024), "max_rows": MAX_ROWS}


@router.get("/templates/{file_name}")
def template(file_name: str, user: CurrentUser) -> Response:
    kind = file_name.removesuffix(".csv")
    if not file_name.endswith(".csv") or kind not in TEMPLATES:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Template not found.")
    return Response(
        content=TEMPLATES[kind],
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="retailyst-{kind}-template.csv"'},
    )


# ---------- Product matching ----------


def _match_query(store_id: uuid.UUID):
    a, b = aliased(Product), aliased(Product)
    query = (
        select(ProductMatchSuggestion, a, b)
        .join(a, a.id == ProductMatchSuggestion.product_a)
        .join(b, b.id == ProductMatchSuggestion.product_b)
        .where(ProductMatchSuggestion.store_id == store_id)
    )
    return query


def _match_out(suggestion, a: Product, b: Product) -> MatchOut:
    def product(p: Product) -> MatchProduct:
        return MatchProduct(id=p.id, sku=p.sku, name=p.name, category=p.category)

    return MatchOut(
        id=suggestion.id,
        score=suggestion.score,
        status=suggestion.status,
        product_a=product(a),
        product_b=product(b),
        created_at=suggestion.created_at,
    )


@router.get("/product-matches")
def list_matches(
    store: ActiveStore,
    user: CurrentUser,
    db: DbSession,
    status_filter: Literal["new", "merged", "rejected"] = Query(default="new", alias="status"),
) -> list[MatchOut]:
    query = (
        _match_query(store.id)
        .where(ProductMatchSuggestion.status == status_filter)
        .order_by(ProductMatchSuggestion.score.desc(), ProductMatchSuggestion.created_at)
    )
    return [_match_out(*row) for row in db.execute(query)]


def _get_match(db: DbSession, store_id: uuid.UUID, match_id: uuid.UUID):
    row = db.execute(_match_query(store_id).where(ProductMatchSuggestion.id == match_id)).first()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Suggestion not found.")
    return row


@router.post("/product-matches/{match_id}/merge")
def merge_match(
    match_id: uuid.UUID, body: MergeIn, store: ActiveStore, user: Uploader, db: DbSession
) -> MatchOut:
    suggestion, a, b = _get_match(db, store.id, match_id)
    try:
        merge_products(db, suggestion, body.keep, user)
    except MergeProblem as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    db.commit()
    return _match_out(suggestion, a, b)


@router.post("/product-matches/{match_id}/reject")
def reject_match(
    match_id: uuid.UUID, store: ActiveStore, user: Uploader, db: DbSession
) -> MatchOut:
    suggestion, a, b = _get_match(db, store.id, match_id)
    if suggestion.status != "new":
        raise HTTPException(status.HTTP_409_CONFLICT, "This suggestion was already decided.")
    suggestion.status = "rejected"
    suggestion.decided_by = user.id
    suggestion.decided_at = datetime.now(UTC)
    audit(db, "data.match_rejected", user, store.id, product_a=a.id, product_b=b.id)
    db.commit()
    return _match_out(suggestion, a, b)
