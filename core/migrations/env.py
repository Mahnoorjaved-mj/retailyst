"""Alembic environment. Uses DATABASE_URL from settings and the models' metadata."""

import logging
from logging.config import fileConfig
from pathlib import Path

from alembic import context
from sqlalchemy import create_engine, pool

import assistant_app.backend.models  # noqa: F401  (registers AI Assistant tables)
import assortment_app.backend.models  # noqa: F401  (registers Assortment tables)
import core.backend.datahub.models  # noqa: F401  (registers Data Hub tables)
import core.backend.models  # noqa: F401  (registers core tables)
import pricing_app.backend.models  # noqa: F401  (registers Pricing tables)
import stock_app.backend.models  # noqa: F401  (registers Stock tables)
from core.backend.config import settings
from core.backend.database import Base

config = context.config
if config.config_file_name is not None and Path(config.config_file_name).exists():
    fileConfig(config.config_file_name)
else:
    # Settings live in pyproject.toml ([tool.alembic]); show Alembic's progress messages.
    logging.basicConfig(format="%(levelname)-5.5s [%(name)s] %(message)s")
    logging.getLogger("alembic").setLevel(logging.INFO)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Print SQL instead of running it: alembic upgrade head --sql"""
    context.configure(
        url=settings.database_url,
        target_metadata=target_metadata,
        literal_binds=True,
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = create_engine(settings.database_url, poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
