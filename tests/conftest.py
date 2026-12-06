"""Shared test setup.

Tests run against TEST_DATABASE_URL (a separate Neon branch locally, a Postgres
container in CI). ALL DATA IN THAT DATABASE IS DELETED.
"""

import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from dotenv import dotenv_values

ROOT_DIR = Path(__file__).resolve().parents[1]
_env_file = dotenv_values(ROOT_DIR / ".env")

TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL") or _env_file.get("TEST_DATABASE_URL")
if not TEST_DATABASE_URL:
    pytest.exit(
        "TEST_DATABASE_URL is not set. Add it to .env (see docs/setup.md). "
        "Use a separate database: tests delete all its data.",
        returncode=1,
    )
_main_url = os.getenv("DATABASE_URL") or _env_file.get("DATABASE_URL")
if _main_url == TEST_DATABASE_URL:
    pytest.exit("TEST_DATABASE_URL must not be the same as DATABASE_URL.", returncode=1)

# Settings are read on first import, so set the environment before importing the app.
os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ["ENV"] = "test"
os.environ.setdefault("JWT_SECRET", "test-only-secret-that-is-long-enough-for-hs256")

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from core.backend.database import Base, SessionLocal, engine  # noqa: E402
from core.backend.models import Role, Store, User  # noqa: E402
from core.backend.security import hash_password  # noqa: E402
from main import app  # noqa: E402
from tests.helpers import PASSWORD  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def database() -> Iterator[None]:
    """Fresh schema from the Alembic migrations (this also tests the migrations)."""
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
    command.upgrade(Config(str(ROOT_DIR / "alembic.ini")), "head")
    yield
    engine.dispose()


@pytest.fixture(autouse=True)
def clean_tables() -> Iterator[None]:
    yield
    with engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            conn.execute(table.delete())


@pytest.fixture
def db() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture
def store(db: Session) -> Store:
    store = Store(name="Test Mart", country="PK", currency="PKR")
    db.add(store)
    db.commit()
    return store


@pytest.fixture
def make_user(db: Session):
    def _make(
        email: str = "staff@example.com",
        role: Role = Role.STAFF,
        store: Store | None = None,
        is_active: bool = True,
    ) -> User:
        user = User(
            email=email,
            full_name="Test User",
            password_hash=hash_password(PASSWORD),
            role=role,
            store_id=store.id if store else None,
            is_active=is_active,
        )
        db.add(user)
        db.commit()
        return user

    return _make
