"""Pricing app API. Mounted at /api/v1/pricing in main.py."""

from fastapi import APIRouter

from core.backend.deps import CurrentUser

router = APIRouter(tags=["pricing"])


@router.get("/ping")
def ping(user: CurrentUser) -> dict:
    """Placeholder route: proves the app is mounted and login is required."""
    return {"app": "pricing", "status": "ok"}
