"""
Database readiness check & reference seeding.

Alembic owns the schema. Startup never creates or alters tables: it verifies that
the database is at the current Alembic head revision, then seeds idempotent
reference data. Schema creation and upgrades are explicit operations performed
through ``backend.scripts.manage_db``.
"""
import logging
from typing import Callable

from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

import backend.app.database.domain  # noqa: F401  (import registers every table)
from backend.app.database.engine import initialize_database
from backend.app.database.schema import (
    assert_migration_data_invariants,
    assert_schema_at_head,
    verify_schema_matches_metadata,
)
from backend.app.database.seed.reference import seed_reference_data
from backend.app.database.session import SessionLocal, engine as default_engine

logger = logging.getLogger("anvaya_nova_db")


def init_db(
    *,
    engine: Engine | None = None,
    session_factory: Callable[[], Session] | None = None,
) -> None:
    """Verify the schema is at Alembic head and load reference data.

    No tables are created or modified here. File-backed SQLite databases are
    switched to WAL mode first (PERF-04), then the recorded Alembic revision is
    compared with the code's head revision. A mismatch raises
    :class:`~backend.app.database.schema.SchemaNotAtHeadError` so startup fails
    with an actionable message instead of running against a stale schema.

    Being at head is necessary but not sufficient. Comprehensive schema
    verification and migration-data validation run *before* seeding; any drift
    (for example a missing index or column) raises
    :class:`~backend.app.database.schema.SchemaVerificationError` and prevents
    startup. Nothing is repaired and no reference data is written after a failed
    check.

    ``engine`` and ``session_factory`` are injectable so tests can exercise this
    exact startup path against an isolated database without touching the
    development database.
    """
    target_engine = engine if engine is not None else default_engine
    make_session = session_factory if session_factory is not None else SessionLocal

    initialize_database(target_engine)
    assert_schema_at_head(target_engine)

    # Fail closed: a database can be at the correct revision and still be
    # structurally incomplete (for example a dropped index or a migration that
    # omitted a mixin column). Starting against it would hide real migration
    # work and can cause request-time failures, so refuse before seeding.
    verify_schema_matches_metadata(target_engine)
    assert_migration_data_invariants(target_engine)

    db: Session = make_session()
    try:
        summary = seed_reference_data(db)
        logger.info("Reference seeding summary: %s", summary)
    finally:
        db.close()
