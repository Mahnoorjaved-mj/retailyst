"""POS sales ingest. Authenticated by HMAC signature, not by a user token (ADR 0013)."""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Header, HTTPException, Request, status
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from sqlalchemy import select
from starlette.concurrency import run_in_threadpool

from core.backend.config import settings
from core.backend.database import SessionLocal
from core.backend.models import Store, WebhookEvent, WebhookKey
from core.backend.webhook import (
    WebhookAuthError,
    WebhookPayload,
    check_signature,
    existing_bills,
    payload_json,
    process_event,
    rate_limited,
    run_test_event,
)

router = APIRouter(prefix="/ingest", tags=["pos ingest"])


def _unauthorized(message: str) -> HTTPException:
    return HTTPException(status.HTTP_401_UNAUTHORIZED, message)


def receive(key_id: str, timestamp: str | None, signature: str | None, body: bytes):
    """Check the request and save it as an event. Returns (status code, reply, event id to load).

    Runs in a worker thread: the database calls are blocking. Also used by "Send test sale".
    """
    with SessionLocal() as db:
        key = db.scalar(select(WebhookKey).where(WebhookKey.key_id == key_id))
        if key is None or key.revoked_at is not None:
            raise _unauthorized("Invalid key or signature.")
        try:
            check_signature(key_id, timestamp, signature, body)
        except WebhookAuthError as exc:
            raise _unauthorized(str(exc)) from exc

        store = db.get(Store, key.store_id)  # the store comes from the key, never the body
        if store is None or store.status != "active":
            raise HTTPException(status.HTTP_403_FORBIDDEN, "This store is suspended.")
        try:
            payload = WebhookPayload.model_validate_json(body)
        except ValidationError as exc:
            errors = exc.errors(include_url=False, include_context=False, include_input=False)
            raise HTTPException(422, errors) from exc
        if rate_limited(db, store.id):
            raise HTTPException(
                status.HTTP_429_TOO_MANY_REQUESTS,
                f"More than {settings.webhook_rate_per_minute} requests in one minute. "
                "Wait a little or send more bills per request.",
                headers={"Retry-After": "60"},
            )

        event = WebhookEvent(
            store_id=store.id,
            key_id=key_id,
            payload=payload_json(payload),
            bills_count=len(payload.bills),
            is_test=payload.test,
            status="queued",
            attempts=0,
            accepted=0,
            duplicates=0,
            rejected=[],
        )
        db.add(event)
        key.last_used_at = datetime.now(UTC)
        db.flush()

        if payload.test:
            result = run_test_event(db, store, event)
            db.commit()
            return 200, {"event_id": str(event.id), "test": True, **result.model_dump()}, None

        already = existing_bills(db, store.id, payload)
        if len(already) == len({(b.branch_code, b.bill_no) for b in payload.bills}):
            # Every bill was saved before: answer at once, nothing to load.
            event.status = "done"
            event.duplicates = len(payload.bills)
            event.processed_at = datetime.now(UTC)
            db.commit()
            return (
                200,
                {"event_id": str(event.id), "duplicate": True, "received": len(payload.bills)},
                None,
            )
        db.commit()
        reply = {
            "event_id": str(event.id),
            "status": "queued",
            "received": len(payload.bills),
            "duplicate_bills": sorted(bill_no for _, bill_no in already),
        }
        return 202, reply, event.id


@router.post("/sales", status_code=status.HTTP_202_ACCEPTED)
async def ingest_sales(
    request: Request,
    background: BackgroundTasks,
    x_retailyst_key_id: Annotated[str | None, Header()] = None,
    x_retailyst_timestamp: Annotated[str | None, Header()] = None,
    x_retailyst_signature: Annotated[str | None, Header()] = None,
) -> JSONResponse:
    """Receive one or more bills from a POS. Saved first (202), loaded in the background.

    A request whose bills are all saved already gets 200 with "duplicate": true.
    """
    if not settings.webhook_signing_secret:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "The POS webhook is not set up on this server."
        )
    if not x_retailyst_key_id:
        raise _unauthorized("Missing X-Retailyst-Key-Id header.")
    if int(request.headers.get("content-length") or 0) > settings.webhook_max_body_bytes:
        raise _too_large()
    body = await request.body()
    if len(body) > settings.webhook_max_body_bytes:
        raise _too_large()

    code, reply, event_id = await run_in_threadpool(
        receive, x_retailyst_key_id, x_retailyst_timestamp, x_retailyst_signature, body
    )
    if event_id is not None:
        background.add_task(process_event, event_id)
    return JSONResponse(reply, status_code=code, background=background)


def _too_large() -> HTTPException:
    limit_kb = settings.webhook_max_body_bytes // 1024
    return HTTPException(
        status.HTTP_413_CONTENT_TOO_LARGE, f"Send at most {limit_kb} KB per request."
    )
