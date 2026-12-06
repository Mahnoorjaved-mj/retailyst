"""Stale flags: new sales from uploads mark the store's app results out of date."""

from datetime import UTC, datetime, timedelta

from core.backend.app_state import mark_fresh, mark_stale
from core.backend.models import Role, StoreAppState
from tests.helpers import login_headers

SALES = b"Branch,Bill No,Date,SKU,Qty,Price\nBR01,S-1,05/10/2026,SKU-1,1,10\n"


def test_sales_upload_marks_assortment_stale(client, db, store, make_branch, make_user):
    make_branch(store, "BR01")
    make_user("owner@example.com", Role.STORE_ADMIN, store)
    headers = login_headers(client, "owner@example.com")

    client.post(
        "/api/v1/data/uploads",
        data={"kind": "sales"},
        files={"file": ("s.csv", SALES)},
        headers=headers,
    )

    state = db.get(StoreAppState, (store.id, "assortment"))
    assert state.stale is True and state.stale_reason == "upload"


def test_mark_fresh_keeps_flag_if_sales_arrived_during_the_run(db, store):
    started = datetime.now(UTC)
    mark_stale(db, store.id, reason="webhook")
    db.commit()

    # Sales arrived after the run started: still stale.
    mark_fresh(db, store.id, "assortment", started_at=started - timedelta(minutes=1))
    db.commit()
    assert db.get(StoreAppState, (store.id, "assortment")).stale is True

    mark_fresh(db, store.id, "assortment", started_at=datetime.now(UTC))
    db.commit()
    state = db.get(StoreAppState, (store.id, "assortment"))
    db.refresh(state)
    assert state.stale is False and state.last_run_at is not None


def test_mark_stale_keeps_the_first_stale_time(db, store):
    mark_stale(db, store.id, reason="upload")
    db.commit()
    first = db.get(StoreAppState, (store.id, "assortment")).stale_since

    mark_stale(db, store.id, reason="webhook")
    db.commit()
    state = db.get(StoreAppState, (store.id, "assortment"))
    db.refresh(state)
    assert state.stale_since == first and state.stale_reason == "webhook"
