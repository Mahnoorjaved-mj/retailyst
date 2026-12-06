"""Stale flags: new sales make an app's saved results out of date (ADR 0014).

Uploads and the POS webhook call mark_stale(). The scheduler reruns stale apps.
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy import func
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from core.backend.models import StoreAppState

# Apps whose results depend on sales. Phase 4 and 5 add stock and pricing here.
SALES_APPS = ("assortment",)


def mark_stale(db: Session, store_id: uuid.UUID, reason: str) -> None:
    """Flag every sales-based app of the store as stale. Keeps the first stale time."""
    now = datetime.now(UTC)
    for app_key in SALES_APPS:
        statement = insert(StoreAppState).values(
            store_id=store_id, app_key=app_key, stale=True, stale_since=now, stale_reason=reason
        )
        db.execute(
            statement.on_conflict_do_update(
                index_elements=["store_id", "app_key"],
                set_={
                    "stale": True,
                    "stale_reason": reason,
                    "stale_since": func.coalesce(StoreAppState.stale_since, now),
                },
            )
        )


def mark_fresh(db: Session, store_id: uuid.UUID, app_key: str, started_at: datetime) -> None:
    """After a successful run. If new sales arrived during the run, the flag stays on."""
    state = db.get(StoreAppState, (store_id, app_key))
    if state is None:
        state = StoreAppState(store_id=store_id, app_key=app_key)
        db.add(state)
    state.last_run_at = datetime.now(UTC)
    if state.stale_since is None or state.stale_since <= started_at:
        state.stale = False
        state.stale_since = None
        state.stale_reason = None
