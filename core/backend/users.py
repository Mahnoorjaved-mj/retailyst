"""User helpers shared by the admin and store routes."""

from fastapi import BackgroundTasks, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from core.backend.audit import audit
from core.backend.email import send_email
from core.backend.invites import create_token, invite_email
from core.backend.models import Store, User
from core.backend.schemas import StoreUserOut, UserOut


def invite_user(
    db: Session,
    background: BackgroundTasks,
    store: Store,
    email: str,
    full_name: str,
    role: str,
    invited_by: User,
) -> User:
    """Create a user without a password and email them a link to set one."""
    if db.scalar(select(User.id).where(User.email == email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "A user with this email already exists.")
    user = User(
        store_id=store.id,
        email=email,
        full_name=full_name,
        role=role,
        password_hash=None,
    )
    db.add(user)
    db.flush()
    token = create_token(db, user, "invite")
    audit(db, "user.created", invited_by, store.id, user_id=user.id, email=email, role=role)
    db.commit()
    subject, body = invite_email(user, token, store.name)
    background.add_task(send_email, email, subject, body)
    return user


def store_user_out(user: User) -> StoreUserOut:
    if not user.is_active:
        status_ = "inactive"
    elif user.password_hash is None:
        status_ = "invited"
    else:
        status_ = "active"
    return StoreUserOut(
        **UserOut.model_validate(user).model_dump(), status=status_, created_at=user.created_at
    )
