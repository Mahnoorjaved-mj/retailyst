"""Refresh tokens in the database and the login rate limit (ADR 0018).

Refresh tokens
- Login creates a new token family. Each refresh marks the token used and gives a new
  token in the same family (rotation).
- A token that was already used is refused. If it comes back later than
  REFRESH_REUSE_GRACE_SECONDS after its first use, someone may have stolen it, so the
  whole family is revoked (theft detection) and the user must log in again.
- Logout revokes the family. Deactivating a user or resetting the password revokes
  every token of the user.

Login rate limit
- Failed logins are counted in login_attempts: per email (since the last successful
  login of that email) and per IP address, inside LOGIN_WINDOW_MINUTES.
- The IP is request.client.host. Behind a proxy this is the proxy's address; reading the
  real IP from a trusted header is planned for deployment (FYP-2).
"""

import math
import uuid
from datetime import UTC, datetime, timedelta

from fastapi import Request
from sqlalchemy import and_, delete, func, or_, select, update
from sqlalchemy.orm import Session, aliased

from core.backend.audit import audit
from core.backend.config import settings
from core.backend.models import LoginAttempt, RefreshToken, User
from core.backend.security import hash_token, new_refresh_token

CLEANUP_BATCH = 5_000


class RefreshRefused(Exception):
    """The refresh token is unknown, used, revoked or expired."""


def client_ip(request: Request) -> str:
    return request.client.host if request.client and request.client.host else "unknown"


def _user_agent(request: Request | None) -> str | None:
    if request is None:
        return None
    return (request.headers.get("user-agent") or "")[:300] or None


# ---------- Refresh tokens ----------


def issue_refresh_token(
    db: Session,
    user: User,
    family_id: uuid.UUID | None = None,
    request: Request | None = None,
) -> str:
    """Save a new refresh token (its hash) and return the token. The caller commits."""
    token = new_refresh_token()
    db.add(
        RefreshToken(
            user_id=user.id,
            family_id=family_id or uuid.uuid4(),
            token_hash=hash_token(token),
            expires_at=datetime.now(UTC) + timedelta(days=settings.jwt_refresh_days),
            user_agent=_user_agent(request),
            ip=client_ip(request) if request is not None else None,
        )
    )
    return token


def revoke_family(db: Session, family_id: uuid.UUID) -> int:
    result = db.execute(
        update(RefreshToken)
        .where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )
    return result.rowcount


def revoke_user_tokens(db: Session, user_id: uuid.UUID) -> int:
    """Log the user out everywhere. The caller commits."""
    result = db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )
    return result.rowcount


def rotate_refresh_token(
    db: Session, token: str, request: Request | None = None
) -> tuple[User, str]:
    """Use a refresh token once. Returns the user and the next token. The caller commits.

    Raises RefreshRefused. On reuse after the grace time, the family is revoked and
    committed before raising.
    """
    row = db.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == hash_token(token)).with_for_update()
    )
    now = datetime.now(UTC)
    if row is None or row.revoked_at is not None:
        raise RefreshRefused
    if row.used_at is not None:
        if now - row.used_at > timedelta(seconds=settings.refresh_reuse_grace_seconds):
            revoked = revoke_family(db, row.family_id)
            user = db.get(User, row.user_id)
            audit(db, "auth.refresh_reuse", user, family_id=row.family_id, revoked=revoked)
            db.commit()
        raise RefreshRefused
    if row.expires_at <= now:
        raise RefreshRefused
    user = db.get(User, row.user_id)
    if user is None or not user.is_active:
        raise RefreshRefused
    row.used_at = now
    return user, issue_refresh_token(db, user, row.family_id, request)


def revoke_by_token(db: Session, token: str) -> bool:
    """Logout: revoke the family of this token. True if anything was revoked."""
    row = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(token)))
    if row is None:
        return False
    return revoke_family(db, row.family_id) > 0


# ---------- Login rate limit ----------


def record_login_attempt(db: Session, email: str, ip: str, success: bool) -> None:
    db.add(LoginAttempt(email=email, ip=ip, success=success, created_at=datetime.now(UTC)))


def _wait_seconds(db: Session, condition, limit: int, now: datetime) -> float:
    """Seconds until fewer than `limit` failures match `condition` (0 = not blocked)."""
    times = db.scalars(
        select(LoginAttempt.created_at)
        .where(condition)
        .order_by(LoginAttempt.created_at.desc())
        .limit(limit)
    ).all()
    if len(times) < limit:
        return 0
    window = timedelta(minutes=settings.login_window_minutes)
    return max(1.0, (times[-1] + window - now).total_seconds())


def login_wait_seconds(db: Session, email: str, ip: str) -> int:
    """0 if this login may go ahead, else how many seconds to wait."""
    now = datetime.now(UTC)
    since = now - timedelta(minutes=settings.login_window_minutes)
    earlier = aliased(LoginAttempt)  # a second copy, so the sub-query is not correlated
    last_success = (
        select(func.max(earlier.created_at))
        .where(earlier.email == email, earlier.success.is_(True))
        .scalar_subquery()
    )
    failed = and_(LoginAttempt.success.is_(False), LoginAttempt.created_at >= since)
    email_failed = and_(
        failed,
        LoginAttempt.email == email,
        or_(last_success.is_(None), LoginAttempt.created_at > last_success),
    )
    ip_failed = and_(failed, LoginAttempt.ip == ip)
    # One round trip in the normal case: count both, look at the times only if blocked.
    email_count, ip_count = db.execute(
        select(
            select(func.count()).where(email_failed).scalar_subquery(),
            select(func.count()).where(ip_failed).scalar_subquery(),
        )
    ).one()
    wait = 0.0
    if email_count >= settings.login_max_failed_per_email:
        wait = _wait_seconds(db, email_failed, settings.login_max_failed_per_email, now)
    if ip_count >= settings.login_max_failed_per_ip:
        wait = max(wait, _wait_seconds(db, ip_failed, settings.login_max_failed_per_ip, now))
    return math.ceil(wait)


# ---------- Clean-up (scheduler and startup) ----------


def delete_old_security_rows(db: Session) -> int:
    """Delete login attempts older than one day and refresh tokens expired over a day ago."""
    cutoff = datetime.now(UTC) - timedelta(days=1)
    old_attempts = (
        select(LoginAttempt.id).where(LoginAttempt.created_at < cutoff).limit(CLEANUP_BATCH)
    )
    deleted = db.execute(
        delete(LoginAttempt)
        .where(LoginAttempt.id.in_(old_attempts))
        .execution_options(synchronize_session=False)
    ).rowcount
    deleted += db.execute(
        delete(RefreshToken)
        .where(RefreshToken.expires_at < cutoff)
        .execution_options(synchronize_session=False)
    ).rowcount
    return deleted
