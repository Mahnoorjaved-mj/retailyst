"""Super Admin routes: stores, app and feature switches, first Store Admin, audit log."""

import uuid
from datetime import UTC, date, datetime, time, timedelta

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query, status
from sqlalchemy import func, or_, select

from core.backend.access import store_app_switches, store_feature_switches
from core.backend.audit import audit
from core.backend.deps import DbSession, SuperAdmin
from core.backend.features import APPS, FEATURES
from core.backend.models import (
    AuditLog,
    Branch,
    Role,
    Store,
    StoreApp,
    StoreFeature,
    User,
)
from core.backend.schemas import (
    AppSwitchOut,
    AuditLogOut,
    FeatureSwitchOut,
    StoreAdminInviteIn,
    StoreDetailOut,
    StoreOut,
    StoreSettings,
    StoreUpdate,
    StoreUserOut,
    Switch,
)
from core.backend.users import invite_user, store_user_out

router = APIRouter(prefix="/admin", tags=["admin"])


def _get_store(db: DbSession, store_id: uuid.UUID) -> Store:
    store = db.get(Store, store_id)
    if store is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Store not found.")
    return store


def _detail(db: DbSession, store: Store) -> StoreDetailOut:
    branches = db.scalar(select(func.count()).where(Branch.store_id == store.id))
    users = db.scalar(select(func.count()).where(User.store_id == store.id))
    return StoreDetailOut(
        **StoreOut.model_validate(store).model_dump(), branch_count=branches, user_count=users
    )


@router.get("/stores")
def list_stores(
    db: DbSession,
    admin: SuperAdmin,
    search: str | None = None,
    status_filter: str | None = Query(default=None, alias="status"),
) -> list[StoreOut]:
    query = select(Store).order_by(Store.name)
    if search:
        query = query.where(Store.name.ilike(f"%{search.strip()}%"))
    if status_filter in ("active", "suspended"):
        query = query.where(Store.status == status_filter)
    return [StoreOut.model_validate(s) for s in db.scalars(query)]


@router.post("/stores", status_code=status.HTTP_201_CREATED)
def create_store(body: StoreSettings, db: DbSession, admin: SuperAdmin) -> StoreDetailOut:
    store = Store(**body.model_dump())
    db.add(store)
    db.flush()
    audit(db, "store.created", admin, store.id, name=store.name)
    db.commit()
    return _detail(db, store)


@router.get("/stores/{store_id}")
def get_store(store_id: uuid.UUID, db: DbSession, admin: SuperAdmin) -> StoreDetailOut:
    return _detail(db, _get_store(db, store_id))


@router.patch("/stores/{store_id}")
def update_store(
    store_id: uuid.UUID, body: StoreUpdate, db: DbSession, admin: SuperAdmin
) -> StoreDetailOut:
    store = _get_store(db, store_id)
    changes = body.model_dump(exclude_unset=True, exclude_none=True)
    for key, value in changes.items():
        setattr(store, key, value)
    audit(db, "store.updated", admin, store.id, changes=changes)
    db.commit()
    return _detail(db, store)


@router.post("/stores/{store_id}/suspend")
def suspend_store(store_id: uuid.UUID, db: DbSession, admin: SuperAdmin) -> StoreDetailOut:
    store = _get_store(db, store_id)
    store.status = "suspended"
    store.suspended_at = datetime.now(UTC)
    audit(db, "store.suspended", admin, store.id)
    db.commit()
    return _detail(db, store)


@router.post("/stores/{store_id}/reactivate")
def reactivate_store(store_id: uuid.UUID, db: DbSession, admin: SuperAdmin) -> StoreDetailOut:
    store = _get_store(db, store_id)
    store.status = "active"
    store.suspended_at = None
    audit(db, "store.reactivated", admin, store.id)
    db.commit()
    return _detail(db, store)


@router.get("/stores/{store_id}/users")
def list_store_users(store_id: uuid.UUID, db: DbSession, admin: SuperAdmin) -> list[StoreUserOut]:
    _get_store(db, store_id)
    users = db.scalars(select(User).where(User.store_id == store_id).order_by(User.created_at))
    return [store_user_out(u) for u in users]


@router.post("/stores/{store_id}/store-admin", status_code=status.HTTP_201_CREATED)
def invite_store_admin(
    store_id: uuid.UUID,
    body: StoreAdminInviteIn,
    db: DbSession,
    admin: SuperAdmin,
    background: BackgroundTasks,
) -> StoreUserOut:
    store = _get_store(db, store_id)
    user = invite_user(
        db, background, store, body.email, body.full_name, Role.STORE_ADMIN, invited_by=admin
    )
    return store_user_out(user)


@router.get("/stores/{store_id}/apps")
def get_switches(store_id: uuid.UUID, db: DbSession, admin: SuperAdmin) -> list[AppSwitchOut]:
    _get_store(db, store_id)
    apps = store_app_switches(db, store_id)
    features = store_feature_switches(db, store_id)
    return [
        AppSwitchOut(
            key=key,
            label=app.label,
            enabled=apps[key],
            default=app.default,
            features=[
                FeatureSwitchOut(
                    key=f.key, label=f.label, enabled=features[f.key], default=f.default
                )
                for f in FEATURES.values()
                if f.app == key
            ],
        )
        for key, app in APPS.items()
    ]


@router.put("/stores/{store_id}/apps/{app_key}")
def switch_app(
    store_id: uuid.UUID, app_key: str, body: Switch, db: DbSession, admin: SuperAdmin
) -> list[AppSwitchOut]:
    _get_store(db, store_id)
    if app_key not in APPS:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown app.")
    row = db.get(StoreApp, (store_id, app_key)) or StoreApp(store_id=store_id, app_key=app_key)
    row.enabled = body.enabled
    db.add(row)
    audit(db, "store.app_switched", admin, store_id, app=app_key, enabled=body.enabled)
    db.commit()
    return get_switches(store_id, db, admin)


@router.put("/stores/{store_id}/features/{feature_key}")
def switch_feature(
    store_id: uuid.UUID, feature_key: str, body: Switch, db: DbSession, admin: SuperAdmin
) -> list[AppSwitchOut]:
    _get_store(db, store_id)
    if feature_key not in FEATURES:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown feature.")
    row = db.get(StoreFeature, (store_id, feature_key)) or StoreFeature(
        store_id=store_id, feature_key=feature_key
    )
    row.enabled = body.enabled
    db.add(row)
    audit(db, "store.feature_switched", admin, store_id, feature=feature_key, enabled=body.enabled)
    db.commit()
    return get_switches(store_id, db, admin)


@router.get("/audit-log")
def audit_log(
    db: DbSession,
    admin: SuperAdmin,
    store_id: uuid.UUID | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    action: str | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> list[AuditLogOut]:
    query = (
        select(AuditLog, User.email)
        .outerjoin(User, User.id == AuditLog.user_id)
        .order_by(AuditLog.created_at.desc())
    )
    if store_id:
        query = query.where(AuditLog.store_id == store_id)
    if date_from:
        query = query.where(AuditLog.created_at >= datetime.combine(date_from, time.min, UTC))
    if date_to:
        end = datetime.combine(date_to + timedelta(days=1), time.min, UTC)
        query = query.where(AuditLog.created_at < end)
    if action:
        query = query.where(
            or_(AuditLog.action == action, AuditLog.action.startswith(action + "."))
        )
    rows = db.execute(query.limit(limit).offset(offset)).all()
    return [
        AuditLogOut.model_validate(log).model_copy(update={"user_email": email})
        for log, email in rows
    ]
