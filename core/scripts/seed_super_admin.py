"""Create the first Super Admin from SUPER_ADMIN_EMAIL and SUPER_ADMIN_PASSWORD in .env.

Run from the repo root:  python -m core.scripts.seed_super_admin
Safe to run again: it does nothing if the user already exists.
"""

import sys

from sqlalchemy import select

from core.backend.config import settings
from core.backend.database import SessionLocal
from core.backend.models import Role, User
from core.backend.security import hash_password


def main() -> int:
    email = (settings.super_admin_email or "").strip().lower()
    password = settings.super_admin_password or ""
    if "@" not in email or len(password) < 8:
        print("Set SUPER_ADMIN_EMAIL and SUPER_ADMIN_PASSWORD (8+ characters) in .env first.")
        return 1

    with SessionLocal() as db:
        if db.scalar(select(User).where(User.email == email)):
            print(f"Super Admin {email} already exists. Nothing to do.")
            return 0
        db.add(
            User(
                email=email,
                full_name="Super Admin",
                password_hash=hash_password(password),
                role=Role.SUPER_ADMIN,
                store_id=None,
            )
        )
        db.commit()
    print(f"Super Admin {email} created.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
