"""POS sales webhook. Authenticated by HMAC signature, not by a user token (ADR 0013)."""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Header, HTTPException, Request, status
from pydantic import ValidationError
from sqlalchemy import select
from starlette.concurrency import run_in_threadpool

from core.backend.config import settings
from core.backend.database import SessionLocal
from core.backend.models import Store, WebhookKey
from core.backend.webhook import (
    MAX_BODY_BYTES,
    WebhookAuthError,
    WebhookPayload,
    WebhookResult,
    check_signature,
    ingest,
)

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


def _unauthorized(message: str) -> HTTPException:
    return HTTPException(status.HTTP_401_UNAUTHORIZED, message)


def _process(key_id: str, timestamp: str | None, signature: str | None, body: bytes):
    """Runs in a worker thread: the database calls are blocking."""
    with SessionLocal() as db:
        key = db.scalar(select(WebhookKey).where(WebhookKey.key_id == key_id))
        if key is None or key.revoked_at is not None:
            raise _unauthorized("Invalid key or signature.")
        try:
            check_signature(key_id, timestamp, signature, body)
        except WebhookAuthError as exc:
            raise _unauthorized(str(exc)) from exc

        store = db.get(Store, key.store_id)
        if store is None or store.status != "active":
            raise HTTPException(status.HTTP_403_FORBIDDEN, "This store is suspended.")
        try:
            payload = WebhookPayload.model_validate_json(body)
        except ValidationError as exc:
            errors = exc.errors(include_url=False, include_context=False, include_input=False)
            raise HTTPException(422, errors) from exc

        result = ingest(db, store, payload)
        key.last_used_at = datetime.now(UTC)
        db.commit()
        return result


@router.post("/pos/sales")
async def pos_sales(
    request: Request,
    x_retailyst_key: Annotated[str | None, Header()] = None,
    x_retailyst_timestamp: Annotated[str | None, Header()] = None,
    x_retailyst_signature: Annotated[str | None, Header()] = None,
) -> WebhookResult:
    """Receive sales bills from a POS. Bills already saved are counted as duplicates."""
    if not settings.webhook_signing_secret:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "The POS webhook is not set up on this server."
        )
    if not x_retailyst_key:
        raise _unauthorized("Missing X-Retailyst-Key header.")
    body = await request.body()
    if len(body) > MAX_BODY_BYTES:
        raise HTTPException(
            status.HTTP_413_CONTENT_TOO_LARGE, "Send at most 2 MB (500 bills) per request."
        )
    return await run_in_threadpool(
        _process, x_retailyst_key, x_retailyst_timestamp, x_retailyst_signature, body
    )
