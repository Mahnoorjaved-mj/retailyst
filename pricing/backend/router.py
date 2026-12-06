"""Pricing app API. Mounted at /api/v1/pricing in core/backend/main.py."""

from typing import Annotated

from fastapi import APIRouter, Depends

from core.backend.deps import require_access
from core.backend.models import User

router = APIRouter(tags=["pricing"])

AppUser = Annotated[User, Depends(require_access("pricing"))]


@router.get("/ping")
def ping(user: AppUser) -> dict:
    """Placeholder route: proves the app is mounted and the access checks run."""
    return {"app": "pricing", "status": "ok"}
