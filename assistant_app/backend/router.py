"""AI Assistant app API. Mounted at /api/v1/assistant in core/backend/main.py."""

from typing import Annotated

from fastapi import APIRouter, Depends

from core.backend.deps import require_access
from core.backend.models import User

router = APIRouter(tags=["assistant"])

AppUser = Annotated[User, Depends(require_access("assistant"))]


@router.get("/ping")
def ping(user: AppUser) -> dict:
    """Placeholder route: proves the app is mounted and the access checks run."""
    return {"app": "assistant", "status": "ok"}
