"""One-time tokens for invites and password resets.

Only a SHA-256 hash of the token is stored, so a database leak does not leak usable links.
"""

import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Literal

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from core.backend.config import settings
from core.backend.models import Invite, User

InviteKind = Literal["invite", "password_reset"]


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_token(db: Session, user: User, kind: InviteKind) -> str:
    """Create a new link token. Older unused tokens of the same kind stop working."""
    now = datetime.now(UTC)
    db.execute(
        update(Invite)
        .where(Invite.user_id == user.id, Invite.kind == kind, Invite.used_at.is_(None))
        .values(used_at=now)
    )
    lifetime = (
        timedelta(hours=settings.invite_hours)
        if kind == "invite"
        else timedelta(minutes=settings.reset_minutes)
    )
    token = secrets.token_urlsafe(32)
    db.add(Invite(user_id=user.id, kind=kind, token_hash=_hash(token), expires_at=now + lifetime))
    return token


def use_token(db: Session, token: str, kind: InviteKind) -> User | None:
    """Return the user and mark the token used, or None if it is wrong, used or expired."""
    invite = db.scalar(select(Invite).where(Invite.token_hash == _hash(token), Invite.kind == kind))
    now = datetime.now(UTC)
    if invite is None or invite.used_at is not None or invite.expires_at <= now:
        return None
    invite.used_at = now
    return db.get(User, invite.user_id)


def invite_link(token: str) -> str:
    return f"{settings.frontend_url.rstrip('/')}/accept-invite?token={token}"


def reset_link(token: str) -> str:
    return f"{settings.frontend_url.rstrip('/')}/reset-password?token={token}"


def invite_email(user: User, token: str, store_name: str) -> tuple[str, str]:
    subject = f"You are invited to Retailyst ({store_name})"
    body = (
        f"Hello {user.full_name},\n\n"
        f"You have been invited to use Retailyst for {store_name}.\n"
        f"Open this link to set your password (valid for {settings.invite_hours} hours):\n\n"
        f"{invite_link(token)}\n\n"
        "If you did not expect this email, you can ignore it.\n"
    )
    return subject, body


def reset_email(user: User, token: str) -> tuple[str, str]:
    subject = "Reset your Retailyst password"
    body = (
        f"Hello {user.full_name},\n\n"
        f"Open this link to choose a new password (valid for {settings.reset_minutes} minutes):\n\n"
        f"{reset_link(token)}\n\n"
        "If you did not ask for this, you can ignore this email.\n"
    )
    return subject, body
