"""
Alembic environment for ANVAYA NOVA.

The URL is taken from the application settings so that ``DATABASE_URL`` in the environment (e.g. a
PostgreSQL DSN) is honoured automatically. Metadata is imported from the domain package so that
``alembic revision --autogenerate`` sees every table.
"""
from __future__ import annotations

import sys
from logging.config import fileConfig
from pathlib import Path

from alembic import context
from sqlalchemy import pool

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent
for path in (str(PROJECT_ROOT), str(BACKEND_DIR)):
    if path not in sys.path:
        sys.path.insert(0, path)

from backend.app.config import settings  # noqa: E402
import backend.app.database.domain  # noqa: E402,F401  (registers all tables)
from backend.app.database.engine import (  # noqa: E402
    create_database_engine,
    initialize_database,
)
from backend.app.database.session import Base  # noqa: E402

config = context.config
config.set_main_option("sqlalchemy.url", settings.DATABASE_URL)

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(
        url=settings.DATABASE_URL,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        render_as_batch=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    # An explicit connection may be injected by callers that run a migration
    # trial against an isolated copy of the database. The live database is never
    # touched by such a trial.
    injected = config.attributes.get("connection")
    if injected is not None:
        context.configure(
            connection=injected,
            target_metadata=target_metadata,
            compare_type=True,
            render_as_batch=True,
        )
        with context.begin_transaction():
            context.run_migrations()
        return

    connectable = create_database_engine(
        settings.DATABASE_URL,
        busy_timeout_ms=settings.SQLITE_BUSY_TIMEOUT_MS,
        poolclass=pool.NullPool,
    )
    # Serialize the one-time WAL transition before Alembic opens its own
    # connection and starts migrating.
    initialize_database(connectable)
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
            render_as_batch=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
