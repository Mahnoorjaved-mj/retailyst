"""Login, token refresh and the current user."""

import uuid

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from core.backend.config import settings
from core.backend.deps import CurrentUser, DbSession, user_can_sign_in
from core.backend.models import AuditLog, User
from core.backend.schemas import LoginRequest, RefreshRequest, TokenResponse, UserOut
from core.backend.security import (
    DUMMY_HASH,
    TokenError,
    create_token,
    decode_token,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["auth"])

LOGIN_FAILED = "Incorrect email or password."


def _token_response(user: User) -> TokenResponse:
    claims = {"role": user.role, "store_id": str(user.store_id) if user.store_id else None}
    return TokenResponse(
        access_token=create_token(user.id, "access", claims),
        refresh_token=create_token(user.id, "refresh"),
        expires_in=settings.jwt_access_minutes * 60,
        user=UserOut.model_validate(user),
    )


@router.post("/login")
def login(body: LoginRequest, db: DbSession) -> TokenResponse:
    user = db.scalar(select(User).where(User.email == body.email))

    if user is None:
        verify_password(body.password, DUMMY_HASH)  # same timing as a wrong password
        ok = False
    else:
        ok = verify_password(body.password, user.password_hash) and user_can_sign_in(user)

    db.add(
        AuditLog(
            store_id=user.store_id if user else None,
            user_id=user.id if user else None,
            action="auth.login" if ok else "auth.login_failed",
            details={"email": body.email},
        )
    )
    db.commit()

    if not ok or user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, LOGIN_FAILED)
    return _token_response(user)


@router.post("/refresh")
def refresh(body: RefreshRequest, db: DbSession) -> TokenResponse:
    try:
        payload = decode_token(body.refresh_token, "refresh")
        user = db.get(User, uuid.UUID(payload["sub"]))
    except (TokenError, ValueError) as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token.") from exc
    if user is None or not user_can_sign_in(user):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token.")
    return _token_response(user)


@router.get("/me")
def me(user: CurrentUser) -> UserOut:
    return UserOut.model_validate(user)
