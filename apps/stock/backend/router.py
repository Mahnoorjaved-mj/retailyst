"""Stock app API. Mounted at /api/v1/stock in main.py."""

from fastapi import APIRouter

from core.backend.deps import CurrentUser

router = APIRouter(tags=["stock"])


@router.get("/ping")
def ping(user: CurrentUser) -> dict:
    """Placeholder route: proves the app is mounted and login is required."""
    return {"app": "stock", "status": "ok"}
