"""Login, tokens, logout, the current user, invites and password reset (ADR 0018)."""

import math

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request, Response, status
from sqlalchemy import select

from core.backend.access import openable_apps, user_permissions
from core.backend.audit import audit
from core.backend.config import settings
from core.backend.deps import CurrentUser, DbSession
from core.backend.email import send_email
from core.backend.invites import create_token as create_link_token
from core.backend.invites import reset_email, use_token
from core.backend.models import Store, User
from core.backend.schemas import (
    ForgotPasswordRequest,
    LoginRequest,
    MeOut,
    Message,
    NewPassword,
    PermissionsOut,
    RefreshRequest,
    TokenResponse,
    UserOut,
)
from core.backend.security import DUMMY_HASH, create_token, hash_password, verify_password
from core.backend.sessions import (
    RefreshRefused,
    client_ip,
    issue_refresh_token,
    login_wait_seconds,
    record_login_attempt,
    revoke_by_token,
    revoke_user_tokens,
    rotate_refresh_token,
)

router = APIRouter(prefix="/auth", tags=["auth"])

LOGIN_FAILED = "Incorrect email or password."
LINK_INVALID = "This link is not valid or has expired. Ask for a new one."
STORE_SUSPENDED = "Your store is suspended. Please contact support."


def _token_response(
    db: DbSession, user: User, request: Request, refresh_token: str | None = None
) -> TokenResponse:
    """Access token plus a refresh token (a new family unless one is given). Caller commits."""
    claims = {"role": user.role, "store_id": str(user.store_id) if user.store_id else None}
    return TokenResponse(
        access_token=create_token(user.id, "access", claims),
        refresh_token=refresh_token or issue_refresh_token(db, user, request=request),
        expires_in=settings.jwt_access_minutes * 60,
        user=UserOut.model_validate(user),
    )


def _store_suspended(user: User) -> bool:
    return user.store is not None and user.store.status != "active"


def _too_many(seconds: int) -> HTTPException:
    minutes = max(1, math.ceil(seconds / 60))
    unit = "minute" if minutes == 1 else "minutes"
    return HTTPException(
        status.HTTP_429_TOO_MANY_REQUESTS,
        f"Too many failed logins. Try again in {minutes} {unit}.",
        headers={"Retry-After": str(seconds)},
    )


@router.post(
    "/login",
    responses={429: {"description": "Too many failed logins (per email or per IP address)"}},
)
def login(body: LoginRequest, request: Request, db: DbSession) -> TokenResponse:
    ip = client_ip(request)
    wait = login_wait_seconds(db, body.email, ip)
    if wait:
        # Not checked and not counted, so waiting is enough to try again.
        raise _too_many(wait)

    user = db.scalar(select(User).where(User.email == body.email))
    if user is None:
        verify_password(body.password, DUMMY_HASH)  # same timing as a wrong password
        ok = False
    else:
        ok = verify_password(body.password, user.password_hash) and user.is_active

    audit(
        db,
        "auth.login" if ok else "auth.login_failed",
        user,
        email=body.email,
    )
    record_login_attempt(db, body.email, ip, success=ok)

    if not ok or user is None:
        db.commit()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, LOGIN_FAILED)
    if _store_suspended(user):
        db.commit()
        raise HTTPException(status.HTTP_403_FORBIDDEN, STORE_SUSPENDED)
    response = _token_response(db, user, request)
    db.commit()
    return response


@router.post("/refresh")
def refresh(body: RefreshRequest, request: Request, db: DbSession) -> TokenResponse:
    """Use the refresh token once and get a new pair. The old refresh token stops working."""
    try:
        user, next_token = rotate_refresh_token(db, body.refresh_token, request)
    except RefreshRefused as exc:
        db.rollback()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token.") from exc
    response = _token_response(db, user, request, refresh_token=next_token)
    db.commit()
    return response


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(body: RefreshRequest, db: DbSession) -> Response:
    """Revoke this login (the refresh token and all tokens rotated from it). Always 204."""
    if revoke_by_token(db, body.refresh_token):
        db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/me")
def me(user: CurrentUser, db: DbSession) -> MeOut:
    store = db.get(Store, user.store_id) if user.store_id else None
    perms = user_permissions(db, user)
    return MeOut(
        **UserOut.model_validate(user).model_dump(),
        store_name=store.name if store else None,
        apps=openable_apps(db, user),
        permissions=PermissionsOut(**perms.__dict__),
    )


@router.post("/accept-invite")
def accept_invite(body: NewPassword, request: Request, db: DbSession) -> TokenResponse:
    """Set the first password from an invite link, then log the user in."""
    user = use_token(db, body.token, "invite")
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, LINK_INVALID)
    user.password_hash = hash_password(body.password)
    audit(db, "user.invite_accepted", user)
    if _store_suspended(user):
        db.commit()
        raise HTTPException(status.HTTP_403_FORBIDDEN, STORE_SUSPENDED)
    response = _token_response(db, user, request)
    db.commit()
    return response


@router.post("/forgot-password", status_code=status.HTTP_202_ACCEPTED)
def forgot_password(
    body: ForgotPasswordRequest, db: DbSession, background: BackgroundTasks
) -> Message:
    """Always gives the same answer, so nobody can check which emails exist."""
    user = db.scalar(select(User).where(User.email == body.email))
    if user is not None and user.is_active and user.password_hash:
        token = create_link_token(db, user, "password_reset")
        audit(db, "auth.password_reset_requested", user)
        db.commit()
        subject, text = reset_email(user, token)
        background.add_task(send_email, user.email, subject, text)
    return Message(message="If this email has an account, we have sent a reset link.")


@router.post("/reset-password")
def reset_password(body: NewPassword, db: DbSession) -> Message:
    user = use_token(db, body.token, "password_reset")
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, LINK_INVALID)
    user.password_hash = hash_password(body.password)
    revoke_user_tokens(db, user.id)  # log out every device that used the old password
    audit(db, "auth.password_reset", user)
    db.commit()
    return Message(message="Your password has been changed. You can log in now.")
