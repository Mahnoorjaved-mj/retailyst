"""Access rules: which apps, features, branches and permissions a user has.

The order of checks is fixed (ADR 0010):
    store active -> app on for the store -> feature on for the store
    -> user has the app -> user has the branch
Super Admins skip all of these. Store Admins skip the user-level checks.
"""

import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from core.backend.features import APPS, FEATURES
from core.backend.models import (
    Branch,
    Role,
    Store,
    StoreApp,
    StoreFeature,
    User,
    UserAppAccess,
    UserBranchAccess,
    UserPermission,
)


class AccessDenied(Exception):
    """The user may not do this. The message is shown to the user."""


@dataclass(frozen=True)
class Permissions:
    can_upload: bool = False
    can_use_whatsapp: bool = False
    can_approve: bool = False


def store_app_enabled(db: Session, store_id: uuid.UUID, app_key: str) -> bool:
    row = db.get(StoreApp, (store_id, app_key))
    return row.enabled if row else APPS[app_key].default


def store_feature_enabled(db: Session, store_id: uuid.UUID, feature_key: str) -> bool:
    row = db.get(StoreFeature, (store_id, feature_key))
    return row.enabled if row else FEATURES[feature_key].default


def store_app_switches(db: Session, store_id: uuid.UUID) -> dict[str, bool]:
    saved = {
        row.app_key: row.enabled
        for row in db.scalars(select(StoreApp).where(StoreApp.store_id == store_id))
    }
    return {key: saved.get(key, app.default) for key, app in APPS.items()}


def store_feature_switches(db: Session, store_id: uuid.UUID) -> dict[str, bool]:
    saved = {
        row.feature_key: row.enabled
        for row in db.scalars(select(StoreFeature).where(StoreFeature.store_id == store_id))
    }
    return {key: saved.get(key, feature.default) for key, feature in FEATURES.items()}


def user_app_keys(db: Session, user: User) -> set[str]:
    """Apps the user was given. Store admins get every app."""
    if user.role in (Role.SUPER_ADMIN, Role.STORE_ADMIN):
        return set(APPS)
    return set(db.scalars(select(UserAppAccess.app_key).where(UserAppAccess.user_id == user.id)))


def user_branch_ids(db: Session, user: User) -> set[uuid.UUID]:
    """Branches the user may see. Store admins see every branch of their store."""
    if user.role == Role.STORE_ADMIN:
        return set(db.scalars(select(Branch.id).where(Branch.store_id == user.store_id)))
    return set(
        db.scalars(select(UserBranchAccess.branch_id).where(UserBranchAccess.user_id == user.id))
    )


def user_permissions(db: Session, user: User) -> Permissions:
    if user.role in (Role.SUPER_ADMIN, Role.STORE_ADMIN):
        return Permissions(True, True, True)
    row = db.get(UserPermission, user.id)
    if row is None:
        return Permissions()
    return Permissions(row.can_upload, row.can_use_whatsapp, row.can_approve)


def openable_apps(db: Session, user: User) -> list[str]:
    """Apps that are on for the store AND given to the user (used for the sidebar)."""
    if user.role == Role.SUPER_ADMIN:
        return list(APPS)
    switches = store_app_switches(db, user.store_id)
    given = user_app_keys(db, user)
    return [key for key in APPS if switches[key] and key in given]


def check_access(
    db: Session,
    user: User,
    app_key: str,
    feature_key: str | None = None,
    branch_id: uuid.UUID | None = None,
) -> None:
    """Raise AccessDenied at the first check that fails, in the fixed order."""
    if user.role == Role.SUPER_ADMIN:
        return

    store = db.get(Store, user.store_id)
    if store is None or store.status != "active":
        raise AccessDenied("Your store is suspended. Please contact support.")
    if not store_app_enabled(db, store.id, app_key):
        raise AccessDenied(f"The {APPS[app_key].label} app is turned off for your store.")
    if feature_key and not store_feature_enabled(db, store.id, feature_key):
        raise AccessDenied(f"The feature '{FEATURES[feature_key].label}' is turned off.")
    if app_key not in user_app_keys(db, user):
        raise AccessDenied(f"You do not have access to the {APPS[app_key].label} app.")
    if branch_id is not None and branch_id not in user_branch_ids(db, user):
        raise AccessDenied("You do not have access to this branch.")
