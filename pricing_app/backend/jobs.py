"""Scheduled jobs of the Pricing app (registered by core/backend/jobs/scheduler.py).

Every hour:
  - refresh cost change alerts for every active store with the Pricing app on (product uploads
    with new cost prices do not mark the app stale, so alerts are checked here);
  - rerun Pricing for stores whose results are stale (new sales) and whose app is on.
    execute_run() marks the app fresh when it is done.
"""

import logging

from sqlalchemy import select

from core.backend.access import store_app_enabled
from core.backend.database import SessionLocal
from core.backend.models import Store, StoreAppState
from pricing_app.backend.costs import refresh_cost_alerts
from pricing_app.backend.service import RunBusy, create_run, execute_run

log = logging.getLogger("retailyst.jobs")


def refresh_all_cost_alerts() -> int:
    with SessionLocal() as db:
        store_ids = list(db.scalars(select(Store.id).where(Store.status == "active")))
    added = 0
    for store_id in store_ids:
        with SessionLocal() as db:
            if not store_app_enabled(db, store_id, "pricing"):
                continue
            try:
                added += refresh_cost_alerts(db, db.get(Store, store_id))
                db.commit()
            except Exception:
                db.rollback()
                log.exception("Cost alert check failed for store %s", store_id)
    return added


def rerun_stale_pricing() -> int:
    """Refresh cost alerts, then start one automatic run per stale store. Returns runs done."""
    refresh_all_cost_alerts()
    with SessionLocal() as db:
        store_ids = list(
            db.scalars(
                select(StoreAppState.store_id)
                .join(Store, Store.id == StoreAppState.store_id)
                .where(
                    StoreAppState.app_key == "pricing",
                    StoreAppState.stale.is_(True),
                    Store.status == "active",
                )
            )
        )
    done = 0
    for store_id in store_ids:
        with SessionLocal() as db:
            if not store_app_enabled(db, store_id, "pricing"):
                continue
            try:
                run = create_run(db, db.get(Store, store_id), trigger="auto")
                db.commit()
            except RunBusy:
                continue
            try:
                execute_run(db, run)
                db.commit()
                done += 1
            except Exception as exc:
                db.rollback()
                log.exception("Automatic Pricing run failed for store %s", store_id)
                run = db.merge(run)
                run.status = "failed"
                run.error = f"{type(exc).__name__}: {exc}"[:2000]
                db.commit()
    return done


JOBS = [(rerun_stale_pricing, "interval", {"hours": 1})]
