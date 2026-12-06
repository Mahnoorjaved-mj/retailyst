"""Scheduled jobs of the Stock app. The core scheduler loads JOBS (core/backend/jobs/scheduler.py).

Nightly at 21:00 UTC (about 2 am in Pakistan): forecast again for every active store whose
Stock results are stale (new sales since the last run) and whose Stock app is on.
"""

import logging

from sqlalchemy import select

from core.backend.access import store_app_enabled
from core.backend.database import SessionLocal
from core.backend.models import Store, StoreAppState
from stock_app.backend.service import RunBusy, create_run, execute_run, fail_run

log = logging.getLogger("retailyst.stock")


def stale_store_ids() -> list:
    with SessionLocal() as db:
        return list(
            db.scalars(
                select(StoreAppState.store_id)
                .join(Store, Store.id == StoreAppState.store_id)
                .where(
                    StoreAppState.app_key == "stock",
                    StoreAppState.stale.is_(True),
                    Store.status == "active",
                )
            )
        )


def nightly_forecasts() -> int:
    """One automatic run per stale store, one store after the other. Returns runs done."""
    done = 0
    for store_id in stale_store_ids():
        with SessionLocal() as db:
            store = db.get(Store, store_id)
            if store is None or not store_app_enabled(db, store_id, "stock"):
                continue
            try:
                run = create_run(db, store, trigger="auto")
                db.commit()
            except RunBusy:
                continue
            run_id = run.id
            try:
                execute_run(db, run)
                db.commit()
                done += 1
            except Exception as exc:
                db.rollback()
                log.exception("Nightly Stock run failed for store %s", store_id)
                fail_run(db, run_id, exc)
    return done


JOBS = [(nightly_forecasts, "cron", {"hour": 21, "minute": 0})]
