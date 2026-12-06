"""Login, tokens, the current user, invites and password reset."""

import uuid

from fastapi import APIRouter, BackgroundTasks, HTTPException, status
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
from core.backend.security import (
    DUMMY_HASH,
    TokenError,
    create_token,
    decode_token,
    hash_password,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["auth"])

LOGIN_FAILED = "Incorrect email or password."
LINK_INVALID = "This link is not valid or has expired. Ask for a new one."
STORE_SUSPENDED = "Your store is suspended. Please contact support."


def _token_response(user: User) -> TokenResponse:
    claims = {"role": user.role, "store_id": str(user.store_id) if user.store_id else None}
    return TokenResponse(
        access_token=create_token(user.id, "access", claims),
        refresh_token=create_token(user.id, "refresh"),
        expires_in=settings.jwt_access_minutes * 60,
        user=UserOut.model_validate(user),
    )


def _store_suspended(user: User) -> bool:
    return user.store is not None and user.store.status != "active"


@router.post("/login")
def login(body: LoginRequest, db: DbSession) -> TokenResponse:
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
    db.commit()

    if not ok or user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, LOGIN_FAILED)
    if _store_suspended(user):
        raise HTTPException(status.HTTP_403_FORBIDDEN, STORE_SUSPENDED)
    return _token_response(user)


@router.post("/refresh")
def refresh(body: RefreshRequest, db: DbSession) -> TokenResponse:
    try:
        payload = decode_token(body.refresh_token, "refresh")
        user = db.get(User, uuid.UUID(payload["sub"]))
    except (TokenError, ValueError) as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token.") from exc
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token.")
    return _token_response(user)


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
def accept_invite(body: NewPassword, db: DbSession) -> TokenResponse:
    """Set the first password from an invite link, then log the user in."""
    user = use_token(db, body.token, "invite")
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, LINK_INVALID)
    user.password_hash = hash_password(body.password)
    audit(db, "user.invite_accepted", user)
    db.commit()
    if _store_suspended(user):
        raise HTTPException(status.HTTP_403_FORBIDDEN, STORE_SUSPENDED)
    return _token_response(user)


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
    audit(db, "auth.password_reset", user)
    db.commit()
    return Message(message="Your password has been changed. You can log in now.")
