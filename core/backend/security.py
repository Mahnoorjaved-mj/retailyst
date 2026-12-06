"""Password hashing (argon2), JWT access tokens and opaque refresh tokens.

Refresh tokens are random strings, not JWTs. Only their SHA-256 is stored in the
refresh_tokens table (see core/backend/sessions.py and ADR 0018).
"""

import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from core.backend.config import settings

ALGORITHM = "HS256"
TokenType = Literal["access"]

_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    if not password_hash:  # invited user who has not set a password yet
        return False
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


# Used when the email is unknown, so a wrong email takes as long as a wrong password.
DUMMY_HASH = hash_password("not-a-real-password")


class TokenError(Exception):
    """The token is missing, expired, badly signed or of the wrong type."""


def create_token(
    user_id: uuid.UUID,
    token_type: TokenType = "access",
    extra: dict[str, Any] | None = None,
) -> str:
    """A short-lived JWT access token (JWT_ACCESS_MINUTES, default 15)."""
    now = datetime.now(UTC)
    lifetime = timedelta(minutes=settings.jwt_access_minutes)
    payload = {
        "sub": str(user_id),
        "type": token_type,
        "iat": now,
        "exp": now + lifetime,
        "jti": uuid.uuid4().hex,
        **(extra or {}),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=ALGORITHM)


def decode_token(token: str, expected_type: TokenType) -> dict[str, Any]:
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[ALGORITHM],
            options={"require": ["sub", "exp", "type"]},
        )
    except jwt.PyJWTError as exc:
        raise TokenError(str(exc)) from exc
    if payload.get("type") != expected_type:
        raise TokenError("Wrong token type")
    return payload


def new_refresh_token() -> str:
    """A random, opaque refresh token (about 64 characters). Shown to the client only."""
    return "rt_" + secrets.token_urlsafe(48)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()
