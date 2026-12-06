"""Shared FastAPI dependencies: database session, current user, roles and access checks.

The store ID always comes from the logged-in user, never from the request body or URL.
"""

import uuid
from collections.abc import Callable, Iterator
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from core.backend.access import AccessDenied, check_access, user_permissions
from core.backend.database import SessionLocal
from core.backend.models import Role, Store, User
from core.backend.security import TokenError, decode_token


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


DbSession = Annotated[Session, Depends(get_db)]

_bearer = HTTPBearer(auto_error=False)


def _unauthorized(detail: str = "Not authenticated.") -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def forbidden(detail: str) -> HTTPException:
    return HTTPException(status.HTTP_403_FORBIDDEN, detail)


def get_current_user(
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> User:
    if credentials is None:
        raise _unauthorized()
    try:
        payload = decode_token(credentials.credentials, "access")
        user_id = uuid.UUID(payload["sub"])
    except (TokenError, ValueError) as exc:
        raise _unauthorized("Invalid or expired token.") from exc

    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise _unauthorized("Invalid or expired token.")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_roles(*roles: Role) -> Callable[[User], User]:
    """Dependency factory: only users with one of these roles may continue."""

    def check(user: CurrentUser) -> User:
        if user.role not in roles:
            raise forbidden("You do not have permission to do this.")
        return user

    return check


SuperAdmin = Annotated[User, Depends(require_roles(Role.SUPER_ADMIN))]


def get_active_store(user: CurrentUser, db: DbSession) -> Store:
    """The logged-in user's own store. It must exist and be active."""
    if user.store_id is None:
        raise forbidden("This page is for store users.")
    store = db.get(Store, user.store_id)
    if store is None or store.status != "active":
        raise forbidden("Your store is suspended. Please contact support.")
    return store


ActiveStore = Annotated[Store, Depends(get_active_store)]


def get_store_admin(user: CurrentUser, store: ActiveStore) -> User:
    if user.role != Role.STORE_ADMIN:
        raise forbidden("Only a Store Admin can do this.")
    return user


StoreAdmin = Annotated[User, Depends(get_store_admin)]


def get_uploader(user: CurrentUser, store: ActiveStore, db: DbSession) -> User:
    if not user_permissions(db, user).can_upload:
        raise forbidden("You do not have permission to upload or change data.")
    return user


Uploader = Annotated[User, Depends(get_uploader)]


def require_access(
    app_key: str,
    feature_key: str | None = None,
    branch_param: str | None = None,
) -> Callable[..., User]:
    """Dependency factory for app routes.

    Checks, in order: store active, app on, feature on, user has the app, user has the
    branch. `branch_param` is the name of the path or query parameter with the branch id.
    """

    def dependency(request: Request, user: CurrentUser, db: DbSession) -> User:
        branch_id = None
        if branch_param:
            raw = request.path_params.get(branch_param) or request.query_params.get(branch_param)
            if raw:
                try:
                    branch_id = uuid.UUID(str(raw))
                except ValueError as exc:
                    raise HTTPException(422, f"'{branch_param}' must be a branch id.") from exc
        try:
            check_access(db, user, app_key, feature_key, branch_id)
        except AccessDenied as exc:
            raise forbidden(str(exc)) from exc
        return user

    return dependency
