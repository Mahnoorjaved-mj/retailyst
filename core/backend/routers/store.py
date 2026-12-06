"""Store Admin routes: store settings, branches, users and user access.

Every query is limited to the logged-in user's own store (store_id from the token user).
"""

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, BackgroundTasks, HTTPException, status
from sqlalchemy import delete, select

from core.backend.access import user_branch_ids
from core.backend.audit import audit
from core.backend.config import settings
from core.backend.deps import ActiveStore, CurrentUser, DbSession, StoreAdmin
from core.backend.email import send_email
from core.backend.features import APPS
from core.backend.invites import create_token, invite_email
from core.backend.models import (
    Branch,
    Role,
    User,
    UserAppAccess,
    UserBranchAccess,
    UserPermission,
    WebhookKey,
)
from core.backend.schemas import (
    BranchIn,
    BranchOut,
    BranchUpdate,
    InviteUserIn,
    Message,
    StoreOut,
    StoreUpdate,
    StoreUserOut,
    UserAccessIn,
    UserAccessOut,
    UserUpdate,
    WebhookKeyCreated,
    WebhookKeyIn,
    WebhookKeyOut,
)
from core.backend.users import invite_user, store_user_out
from core.backend.webhook import key_secret, new_key_id

router = APIRouter(prefix="/store", tags=["store"])


# ---------- Store settings ----------


@router.get("")
def get_store(store: ActiveStore) -> StoreOut:
    return StoreOut.model_validate(store)


@router.patch("")
def update_store(
    body: StoreUpdate, store: ActiveStore, admin: StoreAdmin, db: DbSession
) -> StoreOut:
    changes = body.model_dump(exclude_unset=True, exclude_none=True)
    for key, value in changes.items():
        setattr(store, key, value)
    audit(db, "store.updated", admin, store.id, changes=changes)
    db.commit()
    return StoreOut.model_validate(store)


# ---------- Branches ----------


def _get_branch(db: DbSession, store_id: uuid.UUID, branch_id: uuid.UUID) -> Branch:
    branch = db.get(Branch, branch_id)
    if branch is None or branch.store_id != store_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Branch not found.")
    return branch


def _code_taken(db: DbSession, store_id: uuid.UUID, code: str, except_id=None) -> bool:
    query = select(Branch.id).where(Branch.store_id == store_id, Branch.code == code)
    if except_id:
        query = query.where(Branch.id != except_id)
    return db.scalar(query) is not None


@router.get("/branches")
def list_branches(store: ActiveStore, user: CurrentUser, db: DbSession) -> list[BranchOut]:
    query = select(Branch).where(Branch.store_id == store.id).order_by(Branch.code)
    if user.role != Role.STORE_ADMIN:
        query = query.where(Branch.id.in_(user_branch_ids(db, user)))
    return [BranchOut.model_validate(b) for b in db.scalars(query)]


@router.post("/branches", status_code=status.HTTP_201_CREATED)
def create_branch(
    body: BranchIn, store: ActiveStore, admin: StoreAdmin, db: DbSession
) -> BranchOut:
    if _code_taken(db, store.id, body.code):
        raise HTTPException(status.HTTP_409_CONFLICT, f"Branch code {body.code} is already used.")
    branch = Branch(store_id=store.id, code=body.code, name=body.name)
    db.add(branch)
    db.flush()
    audit(db, "branch.created", admin, store.id, branch_id=branch.id, code=branch.code)
    db.commit()
    return BranchOut.model_validate(branch)


@router.patch("/branches/{branch_id}")
def update_branch(
    branch_id: uuid.UUID,
    body: BranchUpdate,
    store: ActiveStore,
    admin: StoreAdmin,
    db: DbSession,
) -> BranchOut:
    branch = _get_branch(db, store.id, branch_id)
    if body.code and _code_taken(db, store.id, body.code, except_id=branch.id):
        raise HTTPException(status.HTTP_409_CONFLICT, f"Branch code {body.code} is already used.")
    changes = body.model_dump(exclude_unset=True, exclude_none=True)
    for key, value in changes.items():
        setattr(branch, key, value)
    audit(db, "branch.updated", admin, store.id, branch_id=branch.id, changes=changes)
    db.commit()
    return BranchOut.model_validate(branch)


# ---------- Users ----------


def _get_user(db: DbSession, store_id: uuid.UUID, user_id: uuid.UUID) -> User:
    user = db.get(User, user_id)
    if user is None or user.store_id != store_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found.")
    return user


@router.get("/users")
def list_users(store: ActiveStore, admin: StoreAdmin, db: DbSession) -> list[StoreUserOut]:
    users = db.scalars(select(User).where(User.store_id == store.id).order_by(User.full_name))
    return [store_user_out(u) for u in users]


@router.post("/users", status_code=status.HTTP_201_CREATED)
def create_user(
    body: InviteUserIn,
    store: ActiveStore,
    admin: StoreAdmin,
    db: DbSession,
    background: BackgroundTasks,
) -> StoreUserOut:
    user = invite_user(db, background, store, body.email, body.full_name, body.role, admin)
    return store_user_out(user)


@router.patch("/users/{user_id}")
def update_user(
    user_id: uuid.UUID,
    body: UserUpdate,
    store: ActiveStore,
    admin: StoreAdmin,
    db: DbSession,
) -> StoreUserOut:
    user = _get_user(db, store.id, user_id)
    changes = body.model_dump(exclude_unset=True, exclude_none=True)
    if user.id == admin.id and (
        changes.get("role") == "staff" or changes.get("is_active") is False
    ):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "You cannot remove your own admin access.")
    for key, value in changes.items():
        setattr(user, key, value)
    audit(db, "user.updated", admin, store.id, user_id=user.id, changes=changes)
    db.commit()
    return store_user_out(user)


@router.post("/users/{user_id}/deactivate")
def deactivate_user(
    user_id: uuid.UUID, store: ActiveStore, admin: StoreAdmin, db: DbSession
) -> StoreUserOut:
    return update_user(user_id, UserUpdate(is_active=False), store, admin, db)


@router.post("/users/{user_id}/resend-invite")
def resend_invite(
    user_id: uuid.UUID,
    store: ActiveStore,
    admin: StoreAdmin,
    db: DbSession,
    background: BackgroundTasks,
) -> Message:
    user = _get_user(db, store.id, user_id)
    if user.password_hash is not None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "This user has already joined.")
    token = create_token(db, user, "invite")
    audit(db, "user.invite_resent", admin, store.id, user_id=user.id)
    db.commit()
    subject, body = invite_email(user, token, store.name)
    background.add_task(send_email, user.email, subject, body)
    return Message(message="Invite sent again.")


# ---------- User access ----------


def _access_out(db: DbSession, user: User) -> UserAccessOut:
    perms = db.get(UserPermission, user.id)
    note = None
    if user.role == Role.STORE_ADMIN:
        note = "Store Admins can always open every app and branch and have all permissions."
    return UserAccessOut(
        user_id=user.id,
        role=user.role,
        apps=sorted(
            db.scalars(select(UserAppAccess.app_key).where(UserAppAccess.user_id == user.id))
        ),
        branch_ids=list(
            db.scalars(
                select(UserBranchAccess.branch_id).where(UserBranchAccess.user_id == user.id)
            )
        ),
        can_upload=bool(perms and perms.can_upload),
        can_use_whatsapp=bool(perms and perms.can_use_whatsapp),
        can_approve=bool(perms and perms.can_approve),
        note=note,
    )


@router.get("/users/{user_id}/access")
def get_access(
    user_id: uuid.UUID, store: ActiveStore, admin: StoreAdmin, db: DbSession
) -> UserAccessOut:
    return _access_out(db, _get_user(db, store.id, user_id))


@router.put("/users/{user_id}/access")
def set_access(
    user_id: uuid.UUID,
    body: UserAccessIn,
    store: ActiveStore,
    admin: StoreAdmin,
    db: DbSession,
) -> UserAccessOut:
    user = _get_user(db, store.id, user_id)
    unknown_apps = set(body.apps) - set(APPS)
    if unknown_apps:
        raise HTTPException(422, f"Unknown app: {', '.join(sorted(unknown_apps))}.")
    own_branches = set(db.scalars(select(Branch.id).where(Branch.store_id == store.id)))
    if not set(body.branch_ids) <= own_branches:
        raise HTTPException(422, "One or more branches do not belong to your store.")

    db.execute(delete(UserAppAccess).where(UserAppAccess.user_id == user.id))
    db.execute(delete(UserBranchAccess).where(UserBranchAccess.user_id == user.id))
    db.add_all(UserAppAccess(user_id=user.id, app_key=key) for key in set(body.apps))
    db.add_all(UserBranchAccess(user_id=user.id, branch_id=b) for b in set(body.branch_ids))
    perms = db.get(UserPermission, user.id) or UserPermission(user_id=user.id)
    perms.can_upload = body.can_upload
    perms.can_use_whatsapp = body.can_use_whatsapp
    perms.can_approve = body.can_approve
    db.add(perms)
    audit(
        db,
        "user.access_changed",
        admin,
        store.id,
        user_id=user.id,
        apps=sorted(set(body.apps)),
        branch_ids=[str(b) for b in body.branch_ids],
        can_upload=body.can_upload,
        can_use_whatsapp=body.can_use_whatsapp,
        can_approve=body.can_approve,
    )
    db.commit()
    return _access_out(db, user)


# ---------- POS webhook keys ----------

WEBHOOK_PATH = "/api/v1/webhooks/pos/sales"


@router.get("/webhook-keys")
def list_webhook_keys(store: ActiveStore, admin: StoreAdmin, db: DbSession) -> list[WebhookKeyOut]:
    keys = db.scalars(
        select(WebhookKey).where(WebhookKey.store_id == store.id).order_by(WebhookKey.created_at)
    )
    return [WebhookKeyOut.model_validate(k) for k in keys]


@router.post("/webhook-keys", status_code=status.HTTP_201_CREATED)
def create_webhook_key(
    body: WebhookKeyIn, store: ActiveStore, admin: StoreAdmin, db: DbSession
) -> WebhookKeyCreated:
    """Create a key for the POS. The secret is shown only in this reply."""
    if not settings.webhook_signing_secret:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "The POS webhook is not set up on this server."
        )
    key = WebhookKey(store_id=store.id, key_id=new_key_id(), label=body.label, created_by=admin.id)
    db.add(key)
    db.flush()
    audit(db, "webhook.key_created", admin, store.id, key_id=key.key_id, label=key.label)
    db.commit()
    return WebhookKeyCreated(
        **WebhookKeyOut.model_validate(key).model_dump(),
        secret=key_secret(key.key_id),
        endpoint=WEBHOOK_PATH,
    )


@router.post("/webhook-keys/{key_id}/revoke")
def revoke_webhook_key(
    key_id: uuid.UUID, store: ActiveStore, admin: StoreAdmin, db: DbSession
) -> WebhookKeyOut:
    key = db.get(WebhookKey, key_id)
    if key is None or key.store_id != store.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Key not found.")
    if key.revoked_at is None:
        key.revoked_at = datetime.now(UTC)
        audit(db, "webhook.key_revoked", admin, store.id, key_id=key.key_id)
        db.commit()
    return WebhookKeyOut.model_validate(key)
