"""Write important actions to audit_log. The caller commits the session."""

import uuid
from typing import Any

from sqlalchemy.orm import Session

from core.backend.models import AuditLog, User


def audit(
    db: Session,
    action: str,
    user: User | None,
    store_id: uuid.UUID | None = None,
    **details: Any,
) -> None:
    db.add(
        AuditLog(
            action=action,
            user_id=user.id if user else None,
            store_id=store_id if store_id is not None else (user.store_id if user else None),
            details={
                key: str(value) if isinstance(value, uuid.UUID) else value
                for key, value in details.items()
            },
        )
    )
