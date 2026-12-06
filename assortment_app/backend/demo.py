"""Demo step for tools/setup_demo.py: run one Assortment analysis for the demo store."""

from sqlalchemy.orm import Session

from assortment_app.backend.service import create_run, execute_run
from core.backend.models import Store


def run_demo_analysis(db: Session, store: Store) -> str:
    run = create_run(db, store, period="365d", trigger="manual")
    db.commit()
    execute_run(db, run)
    db.commit()
    return f"run {run.status}, {run.bills_used:,} bills, {run.rules_found} rules"
