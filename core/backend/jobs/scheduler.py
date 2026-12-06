"""Background jobs with APScheduler, inside the FastAPI process (ADR 0014).

- Every 15 minutes: rerun Assortment for stores whose results are stale and whose app is on.
- Every minute: load POS webhook events that are still waiting (safety net).
- Every hour: delete old login attempts, expired refresh tokens and old kept upload files.
- Each app may add its own jobs in <app>_app/backend/jobs.py as a list
  JOBS = [(function, trigger, trigger_options), ...]  (for example Stock's nightly forecast).

Run the API with ONE worker process, or the jobs run once per worker.
"""

import importlib
import logging

from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy import select

from assortment_app.backend.service import RunBusy, create_run, execute_run
from core.backend.access import store_app_enabled
from core.backend.config import settings
from core.backend.database import SessionLocal
from core.backend.jobs.cleanup import hourly_cleanup
from core.backend.models import Store, StoreAppState
from core.backend.webhook import process_waiting_events

log = logging.getLogger("retailyst.jobs")


def rerun_stale_assortment() -> int:
    """Start one automatic run per stale store. Returns how many runs were done."""
    with SessionLocal() as db:
        store_ids = list(
            db.scalars(
                select(StoreAppState.store_id)
                .join(Store, Store.id == StoreAppState.store_id)
                .where(
                    StoreAppState.app_key == "assortment",
                    StoreAppState.stale.is_(True),
                    Store.status == "active",
                )
            )
        )
    done = 0
    for store_id in store_ids:
        with SessionLocal() as db:
            store = db.get(Store, store_id)
            if not store_app_enabled(db, store_id, "assortment"):
                continue
            try:
                run = create_run(db, store, trigger="auto")
                db.commit()
            except RunBusy:
                continue
            try:
                execute_run(db, run)
                db.commit()
                done += 1
            except Exception:
                db.rollback()
                log.exception("Automatic Assortment run failed for store %s", store_id)
                run = db.merge(run)
                run.status = "failed"
                db.commit()
    return done


def start_scheduler() -> BackgroundScheduler | None:
    if not settings.scheduler_enabled or settings.env == "test":
        return None
    scheduler = BackgroundScheduler(timezone="UTC")
    scheduler.add_job(
        rerun_stale_assortment,
        "interval",
        minutes=settings.assortment_rerun_minutes,
        id="assortment-rerun",
        max_instances=1,
        coalesce=True,
    )
    scheduler.add_job(
        process_waiting_events,
        "interval",
        minutes=1,
        id="webhook-safety-net",
        max_instances=1,
        coalesce=True,
    )
    scheduler.add_job(
        hourly_cleanup,
        "interval",
        hours=1,
        id="security-cleanup",
        max_instances=1,
        coalesce=True,
    )
    for func, trigger, options in app_jobs():
        scheduler.add_job(
            func,
            trigger,
            id=f"{func.__module__}.{func.__name__}",
            max_instances=1,
            coalesce=True,
            **options,
        )
    scheduler.start()
    log.info("Scheduler started")
    return scheduler


APP_PACKAGES = ("assortment_app", "stock_app", "pricing_app", "assistant_app")


def app_jobs() -> list[tuple]:
    """Jobs that apps register in <app>_app/backend/jobs.py (JOBS list)."""
    jobs = []
    for package in APP_PACKAGES:
        try:
            module = importlib.import_module(f"{package}.backend.jobs")
        except ModuleNotFoundError:
            continue
        jobs.extend(getattr(module, "JOBS", []))
    return jobs
