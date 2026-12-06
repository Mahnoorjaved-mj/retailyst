"""Demo step for tools/setup_demo.py: run one Pricing analysis for the demo store."""

from sqlalchemy.orm import Session

from core.backend.models import Store
from pricing_app.backend.service import create_run, execute_run


def run_demo_analysis(db: Session, store: Store) -> str:
    run = create_run(db, store, trigger="manual")
    db.commit()
    execute_run(db, run)
    db.commit()
    text = f"run {run.status}, {run.products_used} products, {run.suggestions_made} suggestions"
    return f"{text} ({run.error})" if run.error else text
