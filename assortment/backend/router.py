"""Assortment app API. Mounted at /api/v1/assortment in core/backend/main.py."""

from typing import Annotated

from fastapi import APIRouter, Depends

from core.backend.deps import require_access
from core.backend.models import User

router = APIRouter(tags=["assortment"])

AppUser = Annotated[User, Depends(require_access("assortment"))]


@router.get("/ping")
def ping(user: AppUser) -> dict:
    """Placeholder route: proves the app is mounted and the access checks run."""
    return {"app": "assortment", "status": "ok"}
