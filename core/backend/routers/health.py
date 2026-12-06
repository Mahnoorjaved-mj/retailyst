"""Health check: is the API up and can it reach the database?"""

from fastapi import APIRouter, Response, status
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from core.backend.database import engine

router = APIRouter(tags=["health"])


@router.get("/health")
def health(response: Response) -> dict:
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        database = "ok"
    except SQLAlchemyError:
        database = "down"
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return {
        "status": "ok" if database == "ok" else "degraded",
        "app": "retailyst",
        "version": "0.1.0",
        "database": database,
    }
