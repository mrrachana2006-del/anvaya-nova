"""PERF-05 regression tests: Alembic is the single schema authority.

These tests use isolated temporary SQLite databases. The shared development
database (``backend/anvaya_nova.db``) is never opened for writing.
"""
from __future__ import annotations

import ast
import inspect
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest
import sqlalchemy as sa
from alembic import command as alembic_command
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy.orm import sessionmaker

import backend.app.database.domain  # noqa: F401  (registers every table)
import backend.app.database.init_db as init_db_module
import backend.scripts.manage_db as manage_db
from backend.app import main as main_module
from backend.app.database import schema
from backend.app.database.engine import (
    SQLiteInitializationError,
    create_database_engine,
    initialize_database,
)
from backend.app.database.init_db import init_db
from backend.app.database.schema import (
    SchemaManagementError,
    SchemaNotAtHeadError,
    SchemaVerificationError,
    assert_schema_at_head,
    current_revision,
    database_is_empty,
    head_revision,
    is_valid_family_id,
    known_revisions,
    migration_data_violations,
    schema_drift,
    stamp_head_after_verification,
    verify_schema_matches_metadata,
)
from backend.app.database.session import Base

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = PROJECT_ROOT / "backend"
TEST_SECRET = "perf05-test-secret-key-with-enough-entropy"
HEAD = "0026_notification_dashboards"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _env(db_path: Path) -> dict[str, str]:
    env = os.environ.copy()
    for name in ("DEBUG", "SECRET_KEY", "DATABASE_URL", "SQLITE_BUSY_TIMEOUT_MS"):
        env.pop(name, None)
    env.update(
        {
            "DEBUG": "true",
            "SECRET_KEY": TEST_SECRET,
            "DATABASE_URL": f"sqlite:///{db_path.as_posix()}",
            "SQLITE_BUSY_TIMEOUT_MS": "5000",
        }
    )
    return env


def _run_manage_db(db_path: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "backend.scripts.manage_db", *args],
        cwd=str(PROJECT_ROOT),
        env=_env(db_path),
        capture_output=True,
        text=True,
        timeout=180,
    )


def _engine(db_path: Path):
    return create_database_engine(
        f"sqlite:///{db_path.as_posix()}",
        busy_timeout_ms=5000,
    )


def _fresh_engine(tmp_path: Path, name: str = "schema.db"):
    """Create a complete metadata schema in an isolated temporary database."""
    engine = _engine(tmp_path / name)
    Base.metadata.create_all(bind=engine)
    return engine


def _sqlite_tables(db_path: Path) -> set[str]:
    connection = sqlite3.connect(db_path)
    try:
        return {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
    finally:
        connection.close()


def _sqlite_objects(db_path: Path) -> list[tuple]:
    connection = sqlite3.connect(db_path)
    try:
        return connection.execute(
            "SELECT type, name, tbl_name, sql FROM sqlite_master ORDER BY type, name"
        ).fetchall()
    finally:
        connection.close()


def _index_names(db_path: Path, table: str) -> set[str]:
    connection = sqlite3.connect(db_path)
    try:
        return {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='index' AND tbl_name=?",
                (table,),
            )
        }
    finally:
        connection.close()


def _drop_index(engine, index_name: str) -> None:
    with engine.begin() as connection:
        connection.exec_driver_sql(f'DROP INDEX "{index_name}"')


def _rebuild_table(engine, table_name: str, mutate) -> None:
    """Reflect, mutate and recreate one table in an isolated temporary database."""
    metadata = sa.MetaData()
    table = sa.Table(table_name, metadata, autoload_with=engine)
    mutate(table)
    with engine.begin() as connection:
        table.drop(connection, checkfirst=True)
        table.create(connection)


def _remove_unique_constraint(table, columns: tuple[str, ...]) -> None:
    table.constraints = {
        constraint
        for constraint in table.constraints
        if not (
            isinstance(constraint, sa.UniqueConstraint)
            and tuple(constraint.columns.keys()) == columns
        )
    }


def _complete_schema_at_head(tmp_path: Path, name: str = "complete_at_head.db"):
    """Create a complete metadata schema and stamp the verified head revision."""
    db_path = tmp_path / name
    engine = _engine(db_path)
    Base.metadata.create_all(bind=engine)
    stamp_head_after_verification(engine)
    return db_path, engine


def _insert_user(engine, user_id: int = 1, email: str = "schema@example.com") -> None:
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO users "
            "(id, email, password_hash, role, full_name, is_active, "
            "is_verified, created_at, updated_at) "
            "VALUES (?, ?, 'hash', 'farmer', 'Schema User', 1, 0, "
            "'2026-01-01', '2026-01-01')",
            (user_id, email),
        )


def _insert_refresh_token(
    engine,
    family_id: str | None,
    *,
    user_id: int = 1,
    token_id: int = 1,
) -> None:
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO refresh_tokens "
            "(id, user_id, family_id, jti, token_fingerprint, issued_at, expires_at) "
            "VALUES (?, ?, ?, ?, ?, '2026-01-01', '2026-12-31')",
            (token_id, user_id, family_id, f"jti-{token_id}", f"fp-{token_id}"),
        )


# ---------------------------------------------------------------------------
# 1. Production startup never creates schema
# ---------------------------------------------------------------------------
def test_production_startup_does_not_call_create_all(
    temp_engine, session_factory, monkeypatch
):
    # Guard against reintroducing the dual-management pattern in either the
    # startup function or the lifespan wrapper.
    assert "create_all" not in inspect.getsource(init_db)
    assert "create_all" not in inspect.getsource(main_module.lifespan)

    def _forbidden(*args, **kwargs):
        raise AssertionError("production startup must not call create_all/drop_all")

    monkeypatch.setattr(Base.metadata, "create_all", _forbidden)
    monkeypatch.setattr(Base.metadata, "drop_all", _forbidden)

    # The isolated database is already at head, so readiness + seeding must work
    # without touching metadata DDL.
    init_db(engine=temp_engine, session_factory=session_factory)


# ---------------------------------------------------------------------------
# 2. Alembic remains authoritative
# ---------------------------------------------------------------------------
def test_alembic_head_is_authoritative(temp_engine):
    assert head_revision() == HEAD
    assert current_revision(temp_engine) == HEAD
    assert assert_schema_at_head(temp_engine) == HEAD

    inspector = sa.inspect(temp_engine)
    assert set(Base.metadata.tables) <= set(inspector.get_table_names())


def test_shared_test_fixtures_initialize_at_head(temp_engine, session_factory, db):
    assert current_revision(temp_engine) == head_revision()
    assert verify_schema_matches_metadata(temp_engine).is_complete
    assert db.execute(sa.text("SELECT 1")).scalar() == 1


# ---------------------------------------------------------------------------
# 3. Fresh database follows the documented procedure
# ---------------------------------------------------------------------------
def test_fresh_database_bootstrap_follows_documented_procedure(tmp_path):
    db_path = tmp_path / "fresh.db"

    result = _run_manage_db(db_path, "bootstrap")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "stamped" in result.stdout.lower()

    engine = _engine(db_path)
    try:
        assert current_revision(engine) == head_revision()
        assert verify_schema_matches_metadata(engine).is_complete
        with engine.connect() as connection:
            assert connection.exec_driver_sql("PRAGMA journal_mode").scalar() == "wal"
    finally:
        engine.dispose()

    # bootstrap must not silently re-stamp an already-initialised database.
    second = _run_manage_db(db_path, "bootstrap")
    assert second.returncode == 1
    assert "already" in (second.stdout + second.stderr).lower()


# ---------------------------------------------------------------------------
# 4. Existing databases are not silently stamped or overwritten
# ---------------------------------------------------------------------------
def test_incomplete_schema_is_not_stamped(tmp_path):
    db_path = tmp_path / "partial.db"
    connection = sqlite3.connect(db_path)
    try:
        connection.execute("CREATE TABLE users (id INTEGER PRIMARY KEY)")
        connection.commit()
    finally:
        connection.close()

    engine = _engine(db_path)
    try:
        with pytest.raises(SchemaVerificationError):
            stamp_head_after_verification(engine)
    finally:
        engine.dispose()

    assert "alembic_version" not in _sqlite_tables(db_path)

    result = _run_manage_db(db_path, "stamp-head")
    assert result.returncode == 1
    assert "missing tables" in (result.stdout + result.stderr).lower()
    assert "alembic_version" not in _sqlite_tables(db_path)


def test_stamp_refuses_unknown_revision(tmp_path):
    db_path = tmp_path / "unknown.db"
    engine = _engine(db_path)
    try:
        Base.metadata.create_all(bind=engine)
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "CREATE TABLE alembic_version ("
                "version_num VARCHAR(32) NOT NULL PRIMARY KEY)"
            )
            connection.exec_driver_sql(
                "INSERT INTO alembic_version (version_num) VALUES ('9999_future')"
            )

        with pytest.raises(schema.SchemaManagementError) as exc_info:
            stamp_head_after_verification(engine)
        assert "unknown revision" in str(exc_info.value)
        assert current_revision(engine) == "9999_future"
    finally:
        engine.dispose()


def test_startup_refuses_database_below_head(tmp_path):
    db_path = tmp_path / "stale.db"
    engine = _engine(db_path)
    try:
        Base.metadata.create_all(bind=engine)
        script = ScriptDirectory.from_config(schema.alembic_config())
        with engine.begin() as connection:
            MigrationContext.configure(connection).stamp(script, "0001_baseline")

        assert current_revision(engine) == "0001_baseline"
        with pytest.raises(SchemaNotAtHeadError) as exc_info:
            init_db(
                engine=engine,
                session_factory=sessionmaker(bind=engine),
            )
        message = str(exc_info.value)
        assert "manage_db upgrade" in message
        assert current_revision(engine) == "0001_baseline"
    finally:
        engine.dispose()


# ---------------------------------------------------------------------------
# 5. Migration failures are surfaced clearly
# ---------------------------------------------------------------------------
def test_uninitialised_database_raises_actionable_error(tmp_path):
    db_path = tmp_path / "empty.db"
    engine = _engine(db_path)
    try:
        with pytest.raises(SchemaNotAtHeadError) as exc_info:
            assert_schema_at_head(engine)
        message = str(exc_info.value)
        assert "manage_db" in message
        assert "bootstrap" in message
    finally:
        engine.dispose()


def test_upgrade_failure_is_surfaced_not_swallowed(tmp_path):
    db_path = tmp_path / "baseline.db"
    baseline = subprocess.run(
        [
            sys.executable,
            "-m",
            "alembic",
            "-c",
            "alembic.ini",
            "upgrade",
            "0001_baseline",
        ],
        cwd=str(BACKEND_DIR),
        env=_env(db_path),
        capture_output=True,
        text=True,
        timeout=180,
    )
    assert baseline.returncode == 0, baseline.stdout + baseline.stderr

    result = _run_manage_db(db_path, "upgrade")
    assert result.returncode == 1
    combined = (result.stdout + result.stderr).lower()
    assert combined.strip()
    assert "circular" in combined or "0002" in combined or "error" in combined

    engine = _engine(db_path)
    try:
        # The failed migration must not advance the recorded revision.
        assert current_revision(engine) == "0001_baseline"
    finally:
        engine.dispose()


# ---------------------------------------------------------------------------
# 6. PERF-04 WAL initialization remains functional
# ---------------------------------------------------------------------------
def test_perf04_wal_initialization_still_runs(tmp_path):
    db_path = tmp_path / "wal.db"
    engine = create_database_engine(
        f"sqlite:///{db_path.as_posix()}",
        busy_timeout_ms=4321,
    )
    try:
        initialize_database(engine)
        with engine.connect() as connection:
            assert connection.exec_driver_sql("PRAGMA journal_mode").scalar() == "wal"
            assert int(connection.exec_driver_sql("PRAGMA busy_timeout").scalar()) == 4321
    finally:
        engine.dispose()


# ---------------------------------------------------------------------------
# 7. Existing data survives a supported upgrade
# ---------------------------------------------------------------------------
def test_supported_upgrade_preserves_existing_rows(tmp_path):
    """A real 0018-shaped database (complete minus family_id) upgrades cleanly."""
    db_path = tmp_path / "legacy_0018.db"
    engine = _engine(db_path)
    try:
        Base.metadata.create_all(bind=engine)
        with engine.begin() as connection:
            connection.exec_driver_sql(
                'DROP INDEX IF EXISTS "ix_refresh_tokens_family_id"'
            )
            connection.exec_driver_sql(
                "ALTER TABLE refresh_tokens DROP COLUMN family_id"
            )
            connection.exec_driver_sql(
                "INSERT INTO users "
                "(id, email, password_hash, role, full_name, is_active, "
                "is_verified, created_at, updated_at) "
                "VALUES (1, 'legacy@example.com', 'hash', 'farmer', 'Legacy', "
                "1, 0, '2026-01-01', '2026-01-01')"
            )
            connection.exec_driver_sql(
                "INSERT INTO refresh_tokens "
                "(id, user_id, jti, token_fingerprint, issued_at, expires_at) "
                "VALUES (7, 1, 'legacy-jti', 'fingerprint', "
                "'2026-01-01 00:00:00', '2026-12-31 00:00:00')"
            )

        script = ScriptDirectory.from_config(schema.alembic_config())
        with engine.begin() as connection:
            MigrationContext.configure(connection).stamp(
                script, "0018_market_ingestion_enhancements"
            )
    finally:
        engine.dispose()

    result = _run_manage_db(db_path, "upgrade")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "after comprehensive verification" in result.stdout.lower()

    connection = sqlite3.connect(db_path)
    try:
        version = connection.execute(
            "SELECT version_num FROM alembic_version"
        ).fetchone()[0]
        assert version == head_revision()

        row = connection.execute(
            "SELECT id, user_id, jti, token_fingerprint, family_id "
            "FROM refresh_tokens WHERE id = 7"
        ).fetchone()
        assert row[:4] == (7, 1, "legacy-jti", "fingerprint")
        assert row[4] and row[4].startswith("legacy-1-")
        assert is_valid_family_id(row[4], row[1])
    finally:
        connection.close()


# ---------------------------------------------------------------------------
# 8. Status/verify report drift without mutating the database
# ---------------------------------------------------------------------------
def test_verify_reports_drift_without_stamping(tmp_path):
    db_path = tmp_path / "drift.db"
    connection = sqlite3.connect(db_path)
    try:
        connection.execute("CREATE TABLE users (id INTEGER PRIMARY KEY)")
        connection.commit()
    finally:
        connection.close()

    result = _run_manage_db(db_path, "verify")
    assert result.returncode == 1
    assert "missing tables" in (result.stdout + result.stderr).lower()
    assert "alembic_version" not in _sqlite_tables(db_path)


def test_status_reports_head_and_current(tmp_path):
    db_path = tmp_path / "status.db"
    assert _run_manage_db(db_path, "bootstrap").returncode == 0

    result = _run_manage_db(db_path, "status")
    assert result.returncode == 0, result.stdout + result.stderr
    output = result.stdout.lower()
    assert "current revision:" in output
    assert HEAD.lower() in output
    assert "at head: true" in output


# ===========================================================================
# 9. Comprehensive schema verification
# ===========================================================================
def test_missing_table_is_detected(tmp_path):
    engine = _fresh_engine(tmp_path, "missing_table.db")
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql("DROP TABLE market_alerts")

        drift = schema_drift(engine)
        assert "market_alerts" in drift.missing_tables
        assert not drift.is_complete
        with pytest.raises(SchemaVerificationError, match="missing tables"):
            verify_schema_matches_metadata(engine)
    finally:
        engine.dispose()


def test_missing_column_is_detected(tmp_path):
    engine = _fresh_engine(tmp_path, "missing_column.db")
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql("ALTER TABLE users DROP COLUMN full_name")

        drift = schema_drift(engine)
        assert "full_name" in drift.missing_columns.get("users", ())
        assert not drift.is_complete
    finally:
        engine.dispose()


def test_missing_unique_index_is_detected(tmp_path):
    engine = _fresh_engine(tmp_path, "missing_unique_index.db")
    try:
        _drop_index(engine, "ix_users_email")

        drift = schema_drift(engine)
        assert any("users.ix_users_email" in item for item in drift.missing_indexes)
        assert not drift.is_complete
        with pytest.raises(SchemaVerificationError, match="ix_users_email"):
            verify_schema_matches_metadata(engine)
    finally:
        engine.dispose()


def test_missing_normal_index_is_detected(tmp_path):
    engine = _fresh_engine(tmp_path, "missing_normal_index.db")
    try:
        _drop_index(engine, "ix_users_role")

        drift = schema_drift(engine)
        assert any("users.ix_users_role" in item for item in drift.missing_indexes)
        assert not drift.is_complete
    finally:
        engine.dispose()


def test_missing_foreign_key_is_detected(tmp_path):
    engine = _fresh_engine(tmp_path, "missing_fk.db")
    try:
        def _drop_fk(table):
            for column in table.columns:
                column.foreign_keys.clear()
            table.constraints = {
                constraint
                for constraint in table.constraints
                if not isinstance(constraint, sa.ForeignKeyConstraint)
            }

        _rebuild_table(engine, "refresh_tokens", _drop_fk)

        drift = schema_drift(engine)
        assert any(
            "refresh_tokens(user_id)" in item for item in drift.missing_foreign_keys
        )
        assert not drift.is_complete
    finally:
        engine.dispose()


def test_missing_check_constraint_is_detected(tmp_path):
    engine = _fresh_engine(tmp_path, "missing_check.db")
    try:
        def _drop_check(table):
            table.constraints = {
                constraint
                for constraint in table.constraints
                if not (
                    isinstance(constraint, sa.CheckConstraint)
                    and constraint.name == "ck_industry_requirement_qty_range"
                )
            }

        _rebuild_table(engine, "industry_requirements", _drop_check)

        drift = schema_drift(engine)
        assert any(
            "ck_industry_requirement_qty_range" in item
            for item in drift.missing_check_constraints
        )
        assert not drift.is_complete
    finally:
        engine.dispose()


def test_missing_unique_constraint_is_detected(tmp_path):
    engine = _fresh_engine(tmp_path, "missing_unique_constraint.db")
    try:
        _rebuild_table(
            engine,
            "farmer_crops",
            lambda table: _remove_unique_constraint(
                table, ("farmer_id", "crop_id", "season")
            ),
        )

        drift = schema_drift(engine)
        assert any(
            "farmer_crops(farmer_id, crop_id, season)" in item
            for item in drift.missing_unique_constraints
        )
        assert not drift.is_complete
    finally:
        engine.dispose()


def test_incorrect_column_type_is_detected(tmp_path):
    engine = _fresh_engine(tmp_path, "wrong_type.db")
    try:
        def _widen_email(table):
            table.c.email.type = sa.String(100)

        _rebuild_table(engine, "users", _widen_email)

        drift = schema_drift(engine)
        assert any(
            "users.email" in item and "string(255)" in item
            for item in drift.column_mismatches
        )
        assert not drift.is_complete
    finally:
        engine.dispose()


def test_incorrect_nullability_is_detected(tmp_path):
    engine = _fresh_engine(tmp_path, "wrong_nullability.db")
    try:
        def _make_nullable(table):
            table.c.email.nullable = True

        _rebuild_table(engine, "users", _make_nullable)

        drift = schema_drift(engine)
        assert any(
            "users.email" in item and "nullability" in item
            for item in drift.column_mismatches
        )
        assert not drift.is_complete
    finally:
        engine.dispose()


def test_missing_server_default_is_detected(tmp_path):
    engine = _fresh_engine(tmp_path, "missing_default.db")
    try:
        def _drop_default(table):
            table.c.currency.server_default = None

        _rebuild_table(engine, "retail_price_references", _drop_default)

        drift = schema_drift(engine)
        assert any(
            "retail_price_references.currency" in item
            for item in drift.column_mismatches
        )
        assert not drift.is_complete
    finally:
        engine.dispose()


def test_composite_index_mismatch_is_detected(tmp_path):
    engine = _fresh_engine(tmp_path, "index_mismatch.db")
    try:
        def _change_index(table):
            old = next(
                index
                for index in table.indexes
                if index.name == "ix_offers_request_status"
            )
            table.indexes.discard(old)
            sa.Index("ix_offers_request_status", table.c.request_id)

        _rebuild_table(engine, "buyer_offers", _change_index)

        drift = schema_drift(engine)
        assert any(
            "ix_offers_request_status" in item for item in drift.index_mismatches
        )
        assert not drift.is_complete
    finally:
        engine.dispose()


def test_unexpected_schema_objects_are_tolerated_and_reported(tmp_path):
    engine = _fresh_engine(tmp_path, "extra_objects.db")
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "CREATE TABLE extension_owned (id INTEGER PRIMARY KEY)"
            )
            connection.exec_driver_sql(
                "ALTER TABLE users ADD COLUMN extension_note VARCHAR(32)"
            )
            connection.exec_driver_sql(
                "CREATE INDEX ix_users_extension_note ON users (extension_note)"
            )

        drift = schema_drift(engine)
        assert drift.is_complete
        assert "extension_owned" in drift.extra_tables
        assert "extension_note" in drift.extra_columns.get("users", ())
        assert any("ix_users_extension_note" in note for note in drift.notes)
        # Extra objects must not block a verified stamp.
        verify_schema_matches_metadata(engine)
    finally:
        engine.dispose()


# ===========================================================================
# 10. Stamping safety
# ===========================================================================
def test_complete_schema_can_be_stamped(tmp_path):
    engine = _fresh_engine(tmp_path, "stamp_complete.db")
    try:
        assert current_revision(engine) is None
        previous, head = stamp_head_after_verification(engine)
        assert previous is None
        assert head == head_revision()
        assert current_revision(engine) == head
    finally:
        engine.dispose()


def test_missing_index_prevents_stamping(tmp_path):
    engine = _fresh_engine(tmp_path, "stamp_missing_index.db")
    try:
        _drop_index(engine, "ix_users_email")

        with pytest.raises(SchemaVerificationError, match="ix_users_email"):
            stamp_head_after_verification(engine)
        assert current_revision(engine) is None
    finally:
        engine.dispose()


def test_missing_constraint_prevents_stamping(tmp_path):
    engine = _fresh_engine(tmp_path, "stamp_missing_constraint.db")
    try:
        _rebuild_table(
            engine,
            "farmer_crops",
            lambda table: _remove_unique_constraint(
                table, ("farmer_id", "crop_id", "season")
            ),
        )

        with pytest.raises(SchemaVerificationError, match="unique constraint"):
            stamp_head_after_verification(engine)
        assert current_revision(engine) is None
    finally:
        engine.dispose()


def test_incorrect_type_prevents_stamping(tmp_path):
    engine = _fresh_engine(tmp_path, "stamp_wrong_type.db")
    try:
        def _widen_email(table):
            table.c.email.type = sa.String(100)

        _rebuild_table(engine, "users", _widen_email)

        with pytest.raises(SchemaVerificationError, match="incorrect column type"):
            stamp_head_after_verification(engine)
        assert current_revision(engine) is None
    finally:
        engine.dispose()


def test_failed_verification_leaves_revision_unchanged(tmp_path):
    engine = _fresh_engine(tmp_path, "stamp_revision_unchanged.db")
    try:
        script = ScriptDirectory.from_config(schema.alembic_config())
        with engine.begin() as connection:
            MigrationContext.configure(connection).stamp(script, "0001_baseline")
        assert current_revision(engine) == "0001_baseline"

        _drop_index(engine, "ix_users_email")
        with pytest.raises(SchemaVerificationError):
            stamp_head_after_verification(engine)
        assert current_revision(engine) == "0001_baseline"
    finally:
        engine.dispose()


def test_data_backfill_violation_prevents_stamping(tmp_path):
    engine = _fresh_engine(tmp_path, "stamp_data_invariant.db")
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "INSERT INTO users "
                "(id, email, password_hash, role, full_name, is_active, "
                "is_verified, created_at, updated_at) "
                "VALUES (1, 'legacy@example.com', 'hash', 'farmer', 'Legacy', "
                "1, 0, '2026-01-01', '2026-01-01')"
            )
            connection.exec_driver_sql(
                "INSERT INTO refresh_tokens "
                "(id, user_id, family_id, jti, token_fingerprint, issued_at, "
                "expires_at) VALUES "
                "(1, 1, '', 'jti-1', 'fp-1', '2026-01-01', '2026-12-31')"
            )

        violations = migration_data_violations(engine)
        assert violations
        assert violations[0].revision == "0019_refresh_token_family"

        with pytest.raises(SchemaVerificationError, match="family identifier"):
            stamp_head_after_verification(engine)
        assert current_revision(engine) is None
    finally:
        engine.dispose()


def test_null_family_id_is_detected_by_data_validation(tmp_path):
    db_path = tmp_path / "null_family.db"
    connection = sqlite3.connect(db_path)
    try:
        connection.executescript(
            """
            CREATE TABLE refresh_tokens (
                id INTEGER NOT NULL PRIMARY KEY,
                user_id INTEGER NOT NULL,
                family_id VARCHAR(64),
                jti VARCHAR(64) NOT NULL,
                token_fingerprint VARCHAR(64) NOT NULL,
                issued_at DATETIME NOT NULL,
                expires_at DATETIME NOT NULL
            );
            INSERT INTO refresh_tokens
                (id, user_id, family_id, jti, token_fingerprint, issued_at, expires_at)
            VALUES
                (1, 1, NULL, 'jti', 'fp', '2026-01-01', '2026-12-31');
            """
        )
        connection.commit()
    finally:
        connection.close()

    engine = _engine(db_path)
    try:
        violations = migration_data_violations(engine)
        assert len(violations) == 1
        assert "1 row(s)" in violations[0].description
    finally:
        engine.dispose()


# ===========================================================================
# 11. Bootstrap and adoption safety
# ===========================================================================
def test_existing_database_without_revision_refuses_default_bootstrap(tmp_path):
    db_path = tmp_path / "existing_no_revision.db"
    engine = _engine(db_path)
    try:
        Base.metadata.create_all(bind=engine)
    finally:
        engine.dispose()

    result = _run_manage_db(db_path, "bootstrap")
    assert result.returncode == 1
    combined = (result.stdout + result.stderr).lower()
    assert "not empty" in combined
    assert "adopt-existing" in combined
    assert "alembic_version" not in _sqlite_tables(db_path)


def test_adoption_refuses_missing_index(tmp_path):
    db_path = tmp_path / "adopt_missing_index.db"
    engine = _engine(db_path)
    try:
        Base.metadata.create_all(bind=engine)
        _drop_index(engine, "ix_users_email")
    finally:
        engine.dispose()

    result = _run_manage_db(db_path, "bootstrap", "--adopt-existing")
    assert result.returncode == 1
    combined = (result.stdout + result.stderr).lower()
    assert "ix_users_email" in combined
    assert "alembic_version" not in _sqlite_tables(db_path)
    assert "ix_users_email" not in _index_names(db_path, "users")


def test_adoption_refuses_missing_constraints(tmp_path):
    db_path = tmp_path / "adopt_missing_constraint.db"
    engine = _engine(db_path)
    try:
        Base.metadata.create_all(bind=engine)
        _rebuild_table(
            engine,
            "farmer_crops",
            lambda table: _remove_unique_constraint(
                table, ("farmer_id", "crop_id", "season")
            ),
        )
    finally:
        engine.dispose()

    result = _run_manage_db(db_path, "bootstrap", "--adopt-existing")
    assert result.returncode == 1
    combined = (result.stdout + result.stderr).lower()
    assert "unique constraint" in combined
    assert "alembic_version" not in _sqlite_tables(db_path)


def test_incomplete_database_unchanged_after_prevalidation(tmp_path):
    db_path = tmp_path / "partial_unchanged.db"
    connection = sqlite3.connect(db_path)
    try:
        connection.execute("CREATE TABLE users (id INTEGER PRIMARY KEY)")
        connection.commit()
    finally:
        connection.close()

    before = _sqlite_objects(db_path)
    result = _run_manage_db(db_path, "bootstrap")
    assert result.returncode == 1
    assert _sqlite_objects(db_path) == before
    assert "alembic_version" not in _sqlite_tables(db_path)


def test_adoption_of_complete_existing_schema_succeeds_and_preserves_data(tmp_path):
    db_path = tmp_path / "adopt_complete.db"
    engine = _engine(db_path)
    try:
        Base.metadata.create_all(bind=engine)
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "INSERT INTO users "
                "(id, email, password_hash, role, full_name, is_active, "
                "is_verified, created_at, updated_at) "
                "VALUES (42, 'keep@example.com', 'hash', 'farmer', 'Keep Me', "
                "1, 0, '2026-01-01', '2026-01-01')"
            )
    finally:
        engine.dispose()

    result = _run_manage_db(db_path, "bootstrap", "--adopt-existing")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "adopted" in result.stdout.lower()

    connection = sqlite3.connect(db_path)
    try:
        assert (
            connection.execute("SELECT version_num FROM alembic_version").fetchone()[0]
            == HEAD
        )
        assert (
            connection.execute("SELECT email FROM users WHERE id = 42").fetchone()[0]
            == "keep@example.com"
        )
    finally:
        connection.close()


def test_adoption_does_not_repair_missing_schema(tmp_path):
    db_path = tmp_path / "adopt_no_repair.db"
    engine = _engine(db_path)
    try:
        Base.metadata.create_all(bind=engine)
        with engine.begin() as connection:
            connection.exec_driver_sql("DROP TABLE market_alerts")
    finally:
        engine.dispose()

    before = _sqlite_tables(db_path)
    result = _run_manage_db(db_path, "bootstrap", "--adopt-existing")
    assert result.returncode == 1
    assert "missing tables" in (result.stdout + result.stderr).lower()
    assert _sqlite_tables(db_path) == before
    assert "alembic_version" not in _sqlite_tables(db_path)


def test_database_is_empty_treats_alembic_version_as_non_empty(tmp_path):
    db_path = tmp_path / "emptiness.db"
    engine = _engine(db_path)
    try:
        assert database_is_empty(engine) is True
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "CREATE TABLE alembic_version ("
                "version_num VARCHAR(32) NOT NULL PRIMARY KEY)"
            )
        assert database_is_empty(engine) is False
    finally:
        engine.dispose()


# ===========================================================================
# 12. Startup failure behaviour
# ===========================================================================
def test_init_db_rejects_unstamped_database(tmp_path):
    db_path = tmp_path / "init_unstamped.db"
    engine = _engine(db_path)
    try:
        with pytest.raises(SchemaNotAtHeadError):
            init_db(engine=engine, session_factory=sessionmaker(bind=engine))
    finally:
        engine.dispose()


def _run_lifespan() -> None:
    """Exercise the real lifespan without starting a second TestClient app."""
    import asyncio

    async def _start() -> None:
        async with main_module.lifespan(main_module.app):
            pass

    asyncio.run(_start())


def test_lifespan_propagates_schema_verification_error(monkeypatch):
    def _boom():
        raise SchemaVerificationError("forced schema verification failure")

    monkeypatch.setattr(main_module, "init_db", _boom)
    with pytest.raises(
        SchemaVerificationError, match="forced schema verification failure"
    ):
        _run_lifespan()


def test_lifespan_propagates_unexpected_initialization_error(monkeypatch):
    def _boom():
        raise RuntimeError("forced unexpected initialization failure")

    monkeypatch.setattr(main_module, "init_db", _boom)
    with pytest.raises(RuntimeError, match="forced unexpected initialization failure"):
        _run_lifespan()


def test_init_db_propagates_seeding_failure(
    monkeypatch, temp_engine, session_factory
):
    def _boom(session):
        raise RuntimeError("forced reference seeding failure")

    monkeypatch.setattr(init_db_module, "seed_reference_data", _boom)
    with pytest.raises(RuntimeError, match="forced reference seeding failure"):
        init_db(engine=temp_engine, session_factory=session_factory)


def test_init_db_propagates_wal_initialization_failure(
    monkeypatch, temp_engine, session_factory
):
    def _boom(engine):
        raise SQLiteInitializationError("forced WAL initialization failure")

    monkeypatch.setattr(init_db_module, "initialize_database", _boom)
    with pytest.raises(SQLiteInitializationError, match="forced WAL initialization failure"):
        init_db(engine=temp_engine, session_factory=session_factory)


def test_init_db_propagates_unexpected_inspector_failure(
    monkeypatch, temp_engine, session_factory
):
    def _boom(engine):
        raise RuntimeError("forced inspector failure")

    monkeypatch.setattr(init_db_module, "verify_schema_matches_metadata", _boom)
    with pytest.raises(RuntimeError, match="forced inspector failure"):
        init_db(engine=temp_engine, session_factory=session_factory)


# ===========================================================================
# 13. Round 2 — H-01: startup fails closed on drift at head
# ===========================================================================
def test_init_db_rejects_metadata_drift_at_head(tmp_path, monkeypatch):
    _, engine = _complete_schema_at_head(tmp_path, "startup_drift.db")
    try:
        _drop_index(engine, "ix_users_email")
        assert current_revision(engine) == HEAD

        seeded = {"called": False}

        def _forbidden_seed(session):
            seeded["called"] = True
            raise AssertionError("seeding must not run after schema drift")

        monkeypatch.setattr(init_db_module, "seed_reference_data", _forbidden_seed)

        with pytest.raises(SchemaVerificationError, match="ix_users_email"):
            init_db(engine=engine, session_factory=sessionmaker(bind=engine))

        assert seeded["called"] is False
        assert current_revision(engine) == HEAD
    finally:
        engine.dispose()


# ===========================================================================
# 14. Round 2 — M-02: the 0019 family_id invariant is enforced at startup
# ===========================================================================
@pytest.mark.parametrize(
    "family_id",
    [
        "",
        "fam_not-hex",
        "legacy-2-" + "a" * 32,  # belongs to a different user
        "legacy-1-" + "A" * 32,  # uppercase hex is never produced
    ],
)
def test_init_db_rejects_invalid_family_id(tmp_path, monkeypatch, family_id):
    _, engine = _complete_schema_at_head(tmp_path, "startup_bad_family.db")
    try:
        _insert_user(engine)
        _insert_refresh_token(engine, family_id)

        seeded = {"called": False}

        def _forbidden_seed(session):
            seeded["called"] = True
            raise AssertionError("seeding must not run after invalid family data")

        monkeypatch.setattr(init_db_module, "seed_reference_data", _forbidden_seed)

        with pytest.raises(SchemaVerificationError, match="family identifier"):
            init_db(engine=engine, session_factory=sessionmaker(bind=engine))

        assert seeded["called"] is False
        assert current_revision(engine) == HEAD
    finally:
        engine.dispose()


def test_init_db_accepts_valid_family_id(tmp_path):
    _, engine = _complete_schema_at_head(tmp_path, "startup_good_family.db")
    try:
        _insert_user(engine)
        _insert_refresh_token(engine, "fam_" + "a" * 32, token_id=1)
        _insert_refresh_token(engine, "legacy-1-" + "b" * 32, token_id=2)

        init_db(engine=engine, session_factory=sessionmaker(bind=engine))

        assert migration_data_violations(engine) == ()
        assert current_revision(engine) == HEAD
    finally:
        engine.dispose()


def test_family_id_validator_accepts_contract_formats_and_rejects_others():
    assert is_valid_family_id("fam_" + "a" * 32, 1)
    assert is_valid_family_id("legacy-1-" + "b" * 32, 1)
    assert not is_valid_family_id(None, 1)
    assert not is_valid_family_id("", 1)
    assert not is_valid_family_id("fam_short", 1)
    assert not is_valid_family_id("legacy-2-" + "b" * 32, 1)
    assert not is_valid_family_id("legacy-1-" + "B" * 32, 1)
    assert not is_valid_family_id("x" * 65, 1)


# ===========================================================================
# 15. Round 2 — M-01: upgrade validates before and after migrating
# ===========================================================================
def test_upgrade_rejects_stamped_empty_database(tmp_path):
    db_path = tmp_path / "stamped_empty.db"
    connection = sqlite3.connect(db_path)
    try:
        connection.execute(
            "CREATE TABLE alembic_version "
            "(version_num VARCHAR(32) NOT NULL PRIMARY KEY)"
        )
        connection.execute(
            "INSERT INTO alembic_version (version_num) VALUES (?)", (HEAD,)
        )
        connection.commit()
    finally:
        connection.close()

    result = _run_manage_db(db_path, "upgrade")
    assert result.returncode == 1
    combined = (result.stdout + result.stderr).lower()
    assert "missing tables" in combined
    assert "upgraded to revision" not in combined

    connection = sqlite3.connect(db_path)
    try:
        assert (
            connection.execute("SELECT version_num FROM alembic_version").fetchone()[0]
            == HEAD
        )
    finally:
        connection.close()


def test_upgrade_rejects_stamped_behind_empty_database(tmp_path):
    db_path = tmp_path / "stamped_behind_empty.db"
    connection = sqlite3.connect(db_path)
    try:
        connection.execute(
            "CREATE TABLE alembic_version "
            "(version_num VARCHAR(32) NOT NULL PRIMARY KEY)"
        )
        connection.execute(
            "INSERT INTO alembic_version (version_num) VALUES (?)",
            ("0018_market_ingestion_enhancements",),
        )
        connection.commit()
    finally:
        connection.close()

    result = _run_manage_db(db_path, "upgrade")
    assert result.returncode == 1
    combined = (result.stdout + result.stderr).lower()
    assert "missing application tables" in combined
    assert "upgraded to revision" not in combined

    connection = sqlite3.connect(db_path)
    try:
        assert (
            connection.execute("SELECT version_num FROM alembic_version").fetchone()[0]
            == "0018_market_ingestion_enhancements"
        )
    finally:
        connection.close()


def test_upgrade_rejects_unversioned_non_empty_database(tmp_path):
    db_path = tmp_path / "unstamped_existing.db"
    connection = sqlite3.connect(db_path)
    try:
        connection.execute("CREATE TABLE users (id INTEGER PRIMARY KEY)")
        connection.commit()
    finally:
        connection.close()

    result = _run_manage_db(db_path, "upgrade")
    assert result.returncode == 1
    combined = (result.stdout + result.stderr).lower()
    assert "adopt-existing" in combined
    assert "alembic_version" not in _sqlite_tables(db_path)


def test_upgrade_rejects_empty_database(tmp_path):
    db_path = tmp_path / "empty_upgrade.db"

    result = _run_manage_db(db_path, "upgrade")
    assert result.returncode == 1
    combined = (result.stdout + result.stderr).lower()
    assert "bootstrap" in combined
    assert "alembic_version" not in _sqlite_tables(db_path)


def test_upgrade_rejects_stamped_head_with_drift(tmp_path):
    db_path, engine = _complete_schema_at_head(tmp_path, "upgrade_head_drift.db")
    try:
        _drop_index(engine, "ix_users_email")
    finally:
        engine.dispose()

    result = _run_manage_db(db_path, "upgrade")
    assert result.returncode == 1
    combined = (result.stdout + result.stderr).lower()
    assert "ix_users_email" in combined
    assert "upgraded to revision" not in combined

    engine = _engine(db_path)
    try:
        assert current_revision(engine) == HEAD
    finally:
        engine.dispose()


def test_upgrade_does_not_report_success_when_post_verification_fails(tmp_path):
    db_path = tmp_path / "upgrade_post_verify.db"
    engine = _engine(db_path)
    try:
        Base.metadata.create_all(bind=engine)
        with engine.begin() as connection:
            connection.exec_driver_sql(
                'DROP INDEX IF EXISTS "ix_refresh_tokens_family_id"'
            )
            connection.exec_driver_sql(
                "ALTER TABLE refresh_tokens DROP COLUMN family_id"
            )
        _drop_index(engine, "ix_users_email")

        script = ScriptDirectory.from_config(schema.alembic_config())
        with engine.begin() as connection:
            MigrationContext.configure(connection).stamp(
                script, "0018_market_ingestion_enhancements"
            )
    finally:
        engine.dispose()

    result = _run_manage_db(db_path, "upgrade")
    assert result.returncode == 1
    combined = (result.stdout + result.stderr).lower()
    assert "ix_users_email" in combined
    assert "upgraded to revision" not in combined

    # Round 3: the genuine drift is caught by pre-upgrade verification, so the
    # live database and its revision are left completely untouched.
    engine = _engine(db_path)
    try:
        assert current_revision(engine) == "0018_market_ingestion_enhancements"
    finally:
        engine.dispose()


def test_upgrade_rejects_invalid_family_id_at_head(tmp_path):
    db_path, engine = _complete_schema_at_head(tmp_path, "upgrade_bad_family.db")
    try:
        _insert_user(engine)
        _insert_refresh_token(engine, "fam_not-hex")
    finally:
        engine.dispose()

    result = _run_manage_db(db_path, "upgrade")
    assert result.returncode == 1
    combined = (result.stdout + result.stderr).lower()
    assert "family identifier" in combined
    assert "upgraded to revision" not in combined

    engine = _engine(db_path)
    try:
        assert current_revision(engine) == HEAD
    finally:
        engine.dispose()


# ===========================================================================
# 16. Round 2 — M-03: ordinary stamp-head cannot skip migrations
# ===========================================================================
def test_stamp_head_refuses_known_behind_revision(tmp_path):
    engine = _engine(tmp_path / "stamp_behind.db")
    try:
        Base.metadata.create_all(bind=engine)
        script = ScriptDirectory.from_config(schema.alembic_config())
        with engine.begin() as connection:
            MigrationContext.configure(connection).stamp(script, "0001_baseline")

        assert "0001_baseline" in known_revisions()
        with pytest.raises(schema.SchemaManagementError, match="upgrade"):
            stamp_head_after_verification(engine)
        assert current_revision(engine) == "0001_baseline"
    finally:
        engine.dispose()


def test_stamp_head_cli_refuses_known_behind_revision(tmp_path):
    db_path = tmp_path / "stamp_behind_cli.db"
    engine = _engine(db_path)
    try:
        Base.metadata.create_all(bind=engine)
        script = ScriptDirectory.from_config(schema.alembic_config())
        with engine.begin() as connection:
            MigrationContext.configure(connection).stamp(script, "0001_baseline")
    finally:
        engine.dispose()

    result = _run_manage_db(db_path, "stamp-head")
    assert result.returncode == 1
    combined = (result.stdout + result.stderr).lower()
    assert "upgrade" in combined
    assert "after comprehensive verification" not in combined

    connection = sqlite3.connect(db_path)
    try:
        assert (
            connection.execute("SELECT version_num FROM alembic_version").fetchone()[0]
            == "0001_baseline"
        )
    finally:
        connection.close()


def test_stamp_head_accepts_unversioned_complete_schema(tmp_path):
    db_path = tmp_path / "stamp_unversioned.db"
    engine = _engine(db_path)
    try:
        Base.metadata.create_all(bind=engine)
    finally:
        engine.dispose()

    result = _run_manage_db(db_path, "stamp-head")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "after comprehensive verification" in result.stdout.lower()

    connection = sqlite3.connect(db_path)
    try:
        assert (
            connection.execute("SELECT version_num FROM alembic_version").fetchone()[0]
            == HEAD
        )
    finally:
        connection.close()


def test_adoption_rejects_invalid_family_id_without_stamping(tmp_path):
    db_path = tmp_path / "adopt_bad_family.db"
    engine = _engine(db_path)
    try:
        Base.metadata.create_all(bind=engine)
        _insert_user(engine)
        _insert_refresh_token(engine, "")
    finally:
        engine.dispose()

    result = _run_manage_db(db_path, "bootstrap", "--adopt-existing")
    assert result.returncode == 1
    combined = (result.stdout + result.stderr).lower()
    assert "family identifier" in combined
    assert "alembic_version" not in _sqlite_tables(db_path)


# ===========================================================================
# 17. Round 2 — low-severity gaps
# ===========================================================================
def test_status_returns_nonzero_on_drift(tmp_path):
    db_path = tmp_path / "status_drift.db"
    connection = sqlite3.connect(db_path)
    try:
        connection.execute("CREATE TABLE users (id INTEGER PRIMARY KEY)")
        connection.commit()
    finally:
        connection.close()

    result = _run_manage_db(db_path, "status")
    assert result.returncode == 1
    output = result.stdout.lower()
    assert "missing tables" in output
    assert "attention required" in output


def test_status_returns_nonzero_below_head(tmp_path):
    db_path = tmp_path / "status_behind.db"
    engine = _engine(db_path)
    try:
        Base.metadata.create_all(bind=engine)
        script = ScriptDirectory.from_config(schema.alembic_config())
        with engine.begin() as connection:
            MigrationContext.configure(connection).stamp(script, "0001_baseline")
    finally:
        engine.dispose()

    result = _run_manage_db(db_path, "status")
    assert result.returncode == 1
    output = result.stdout.lower()
    assert "at head: false" in output
    assert "attention required" in output


def test_composite_primary_key_order_and_name_are_compared(tmp_path):
    engine = _engine(tmp_path / "composite_pk.db")
    try:
        live_metadata = sa.MetaData()
        live = sa.Table(
            "pair",
            live_metadata,
            sa.Column("a", sa.Integer),
            sa.Column("b", sa.Integer),
            sa.PrimaryKeyConstraint("b", "a", name="pk_pair"),
        )
        live.create(engine)

        meta = sa.MetaData()
        meta_table = sa.Table(
            "pair",
            meta,
            sa.Column("a", sa.Integer),
            sa.Column("b", sa.Integer),
            sa.PrimaryKeyConstraint("a", "b", name="pk_other"),
        )
        mismatches: list[str] = []
        schema._compare_columns(
            "pair",
            meta_table,
            sa.inspect(engine),
            "sqlite",
            {},
            {},
            mismatches,
            [],
        )
        combined = " ".join(mismatches)
        assert "primary-key mismatch" in combined
        assert "(metadata ('a', 'b'), database ('b', 'a'))" in combined
        assert "primary-key name mismatch" in combined
        assert "pk_other" in combined and "pk_pair" in combined
    finally:
        engine.dispose()


def test_expression_index_signatures_are_compared():
    metadata = sa.MetaData()
    table = sa.Table("probe", metadata, sa.Column("email", sa.String(50)))
    index = sa.Index("ix_probe_lower_email", sa.func.lower(table.c.email))

    meta_expr = schema._metadata_index_expressions(index)
    assert meta_expr is not None
    db_expr = schema._db_index_expressions(
        {
            "column_names": [None],
            "expressions": [str(sa.func.lower(table.c.email))],
        }
    )
    assert db_expr == meta_expr

    other = schema._db_index_expressions(
        {
            "column_names": [None],
            "expressions": [str(sa.func.upper(table.c.email))],
        }
    )
    assert other != meta_expr
    assert schema._db_index_expressions({"column_names": ["email"]}) is None


def test_sqlite_expression_index_is_marked_unverifiable(tmp_path):
    table = sa.Table(
        "_expr_probe",
        Base.metadata,
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("email", sa.String(50)),
    )
    sa.Index("ix__expr_probe_lower_email", sa.func.lower(table.c.email))

    engine = None
    try:
        engine = _engine(tmp_path / "expr_index.db")
        table.create(engine)

        drift = schema_drift(engine)
        assert not drift.is_verifiable
        assert any(
            "expression indexes" in item for item in drift.unsupported_checks
        )
    finally:
        if engine is not None:
            engine.dispose()
        Base.metadata.remove(table)


def test_non_native_enum_columns_follow_string_length_contract():
    role = Base.metadata.tables["users"].c.role
    assert isinstance(role.type, sa.Enum)
    assert role.type.native_enum is False
    assert role.type.create_constraint is False
    assert schema._type_signature(role.type) == ("string", role.type.length)


# ===========================================================================
# 18. Round 3 - F-01: revision-aware upgrade verification
# ===========================================================================
# Objects introduced by 0018 that a faithful 0017 database must not yet contain.
_COLUMNS_ADDED_BY_0018 = {
    "market_ingestion_runs": (
        "requested_records",
        "duplicate_records",
        "rejected_records",
        "failed_requests",
        "latest_observation_date",
        "details_json",
    ),
    "market_records": ("source_resource_id", "retrieved_at", "quality_flags"),
}

# Stage 6.2 objects that a database stamped before 0022 must not yet contain.
_COLUMNS_ADDED_BY_0022 = (
    "status",
    "title",
    "total_quantity_kg",
    "quantity_unit",
    "currency",
    "price_unit",
    "price_type",
    "min_price_per_kg",
    "max_price_per_kg",
    "price_updated_at",
    "collection_location",
    "quality_requirements",
    "moisture_max_pct",
    "published_at",
    "paused_at",
    "closed_at",
    "expired_at",
    "version",
)

# Stage 6.3 objects that a database stamped before 0023 must not yet contain.
_COLUMNS_ADDED_BY_0023 = (
    "title",
    "price_original",
    "price_unit",
    "available_from",
    "available_until",
    "village",
    "collection_location",
    "image_paths",
    "published_at",
    "withdrawn_at",
    "expired_at",
    "version",
)

# Stage 6.1 objects that a database stamped before 0021 must not yet contain.
_COLUMNS_ADDED_BY_0021 = (
    "business_registration_number",
    "business_registration_type",
    "gstin",
    "supported_commodities",
    "processing_capacity_note",
    "review_started_at",
    "reviewed_at",
    "reviewed_by",
    "verification_note",
    "suspended_at",
)


def _build_legacy_database(
    tmp_path: Path,
    revision: str,
    name: str,
):
    """Build a metadata-based database then strip objects not yet introduced.

    The result is a faithful schema for ``revision`` (head schema minus 0017,
    0018 and 0019 additions as applicable), stamped at that revision. It is
    isolated in ``tmp_path``; the development database is never used.
    """
    db_path = tmp_path / name
    engine = _engine(db_path)
    Base.metadata.create_all(bind=engine)
    revision_order = [
        "0016_farmer_storage_records",
        "0017_provenance_metadata",
        "0018_market_ingestion_enhancements",
        "0019_refresh_token_family",
        "0020_reconcile_schema_history",
        "0021_industry_verification_workflow",
        "0022_procurement_requirement_lifecycle",
        "0023_farmer_listing_lifecycle",
        "0024_industry_enquiry_workflow",
        "0025_negotiation_procurement_tracking",
    ]
    position = revision_order.index(revision)
    with engine.begin() as connection:
        # 0019 has not run yet on any earlier revision.
        if position < revision_order.index("0019_refresh_token_family"):
            connection.exec_driver_sql(
                'DROP INDEX IF EXISTS "ix_refresh_tokens_family_id"'
            )
            connection.exec_driver_sql(
                "ALTER TABLE refresh_tokens DROP COLUMN family_id"
            )
        if position < revision_order.index("0018_market_ingestion_enhancements"):
            for table, columns in _COLUMNS_ADDED_BY_0018.items():
                for column in columns:
                    connection.exec_driver_sql(
                        f'ALTER TABLE "{table}" DROP COLUMN "{column}"'
                    )
        if position < revision_order.index("0017_provenance_metadata"):
            connection.exec_driver_sql('DROP TABLE "provenance_metadata"')
        if position < revision_order.index("0021_industry_verification_workflow"):
            connection.exec_driver_sql('DROP TABLE IF EXISTS "industry_verification_events"')
            # SQLite refuses an in-place DROP of ``reviewed_by`` because it carries a
            # foreign key. It is left in place here; the migration's guarded
            # branch still adds the other Stage 6.1 columns and the event table,
            # which is the part that needs upgrade coverage.
            for column in _COLUMNS_ADDED_BY_0021:
                if column == "reviewed_by":
                    continue
                connection.exec_driver_sql(
                    f'ALTER TABLE "industries" DROP COLUMN "{column}"'
                )
        if position < revision_order.index("0022_procurement_requirement_lifecycle"):
            connection.exec_driver_sql(
                'DROP TABLE IF EXISTS "industry_requirement_events"'
            )
            connection.exec_driver_sql(
                'DROP INDEX IF EXISTS "ix_industry_requirements_status"'
            )
            # SQLite cannot drop ``created_by`` because it carries a foreign key.
            # It is left in place; the migration's guarded branch skips it and
            # the upgraded schema still matches metadata.
            for column in _COLUMNS_ADDED_BY_0022:
                connection.exec_driver_sql(
                    f'ALTER TABLE "industry_requirements" DROP COLUMN "{column}"'
                )
        if position < revision_order.index("0023_farmer_listing_lifecycle"):
            connection.exec_driver_sql(
                'DROP TABLE IF EXISTS "produce_listing_events"'
            )
            connection.exec_driver_sql(
                'DROP INDEX IF EXISTS "ix_produce_listings_available_until"'
            )
            for column in _COLUMNS_ADDED_BY_0023:
                connection.exec_driver_sql(
                    f'ALTER TABLE "produce_listings" DROP COLUMN "{column}"'
                )
        if position < revision_order.index("0024_industry_enquiry_workflow"):
            # Both Stage 6.5 tables are new; dropping them (and their indexes)
            # exercises the migration's creation path during upgrade tests.
            connection.exec_driver_sql(
                'DROP TABLE IF EXISTS "industry_enquiry_events"'
            )
            connection.exec_driver_sql('DROP TABLE IF EXISTS "industry_enquiries"')
        if position < revision_order.index("0025_negotiation_procurement_tracking"):
            # Stage 6.6 tables are additive. Drop them for earlier revisions so
            # the 0025 migration's creation path is exercised by upgrade tests.
            connection.exec_driver_sql(
                'DROP TABLE IF EXISTS "procurement_agreement_events"'
            )
            connection.exec_driver_sql('DROP TABLE IF EXISTS "procurement_agreements"')
            connection.exec_driver_sql(
                'DROP TABLE IF EXISTS "enquiry_negotiation_events"'
            )
            connection.exec_driver_sql('DROP TABLE IF EXISTS "enquiry_proposals"')
            connection.exec_driver_sql('DROP TABLE IF EXISTS "enquiry_negotiations"')
        script = ScriptDirectory.from_config(schema.alembic_config())
        MigrationContext.configure(connection).stamp(script, revision)
    return db_path, engine


def test_pending_schema_changes_are_derived_from_migration_scripts():
    pending = schema.pending_schema_changes("0016_farmer_storage_records")
    assert pending.created_tables == frozenset(
        {
            "provenance_metadata",
            "industry_verification_events",
            "industry_requirement_events",
            "produce_listing_events",
            "industry_enquiries",
            "industry_enquiry_events",
            "enquiry_negotiations",
            "enquiry_proposals",
            "enquiry_negotiation_events",
            "procurement_agreements",
            "procurement_agreement_events",
        }
    )
    assert "family_id" in pending.added_columns["refresh_tokens"]
    assert "requested_records" in pending.added_columns["market_ingestion_runs"]
    assert "retrieved_at" in pending.added_columns["market_records"]
    assert "ix_refresh_tokens_family_id" in pending.created_indexes["refresh_tokens"]

    stage61 = schema.pending_schema_changes("0019_refresh_token_family")
    assert "business_registration_number" in stage61.added_columns["industries"]
    assert "review_started_at" in stage61.added_columns["industries"]
    assert "industry_verification_events" in stage61.created_tables
    assert "ix_industry_verification_events_industry_id" in stage61.created_indexes[
        "industry_verification_events"
    ]

    stage62 = schema.pending_schema_changes("0021_industry_verification_workflow")
    assert "status" in stage62.added_columns["industry_requirements"]
    assert "total_quantity_kg" in stage62.added_columns["industry_requirements"]
    assert "version" in stage62.added_columns["industry_requirements"]
    assert "industry_requirement_events" in stage62.created_tables
    assert "ix_industry_requirements_status" in stage62.created_indexes[
        "industry_requirements"
    ]
    assert (
        "ix_industry_requirement_events_requirement_id"
        in stage62.created_indexes["industry_requirement_events"]
    )

    stage63 = schema.pending_schema_changes("0022_procurement_requirement_lifecycle")
    assert "title" in stage63.added_columns["produce_listings"]
    assert "price_original" in stage63.added_columns["produce_listings"]
    assert "available_until" in stage63.added_columns["produce_listings"]
    assert "version" in stage63.added_columns["produce_listings"]
    assert "produce_listing_events" in stage63.created_tables
    assert "ix_produce_listings_available_until" in stage63.created_indexes[
        "produce_listings"
    ]
    assert (
        "ix_produce_listing_events_listing_id"
        in stage63.created_indexes["produce_listing_events"]
    )

    stage65 = schema.pending_schema_changes("0023_farmer_listing_lifecycle")
    assert "industry_enquiries" in stage65.created_tables
    assert "industry_enquiry_events" in stage65.created_tables
    assert "uq_industry_enquiries_active" in stage65.created_indexes[
        "industry_enquiries"
    ]
    assert (
        "ix_industry_enquiry_events_enquiry_id"
        in stage65.created_indexes["industry_enquiry_events"]
    )

    stage66 = schema.pending_schema_changes("0024_industry_enquiry_workflow")
    assert {
        "enquiry_negotiations",
        "enquiry_proposals",
        "enquiry_negotiation_events",
        "procurement_agreements",
        "procurement_agreement_events",
    } <= stage66.created_tables

    # At head there is nothing pending, so full metadata verification stands.
    at_head = schema.pending_schema_changes(HEAD)
    assert at_head.created_tables == frozenset()
    assert dict(at_head.added_columns) == {}
    assert dict(at_head.created_indexes) == {}


def test_upgrade_from_0016_missing_only_pending_0017_table_succeeds(tmp_path):
    db_path, engine = _build_legacy_database(
        tmp_path, "0016_farmer_storage_records", "legacy_0016_ok.db"
    )
    engine.dispose()

    result = _run_manage_db(db_path, "upgrade")
    assert result.returncode == 0, result.stdout + result.stderr
    combined = result.stdout.lower()
    assert f"upgraded to revision {HEAD}".lower() in combined
    assert "after comprehensive verification" in combined

    engine = _engine(db_path)
    try:
        assert current_revision(engine) == HEAD
        verify_schema_matches_metadata(engine)
        assert "provenance_metadata" in sa.inspect(engine).get_table_names()
        assert "family_id" in {
            column["name"]
            for column in sa.inspect(engine).get_columns("refresh_tokens")
        }
        industry_columns = {
            column["name"]
            for column in sa.inspect(engine).get_columns("industries")
        }
        assert {
            "business_registration_number",
            "business_registration_type",
            "gstin",
            "supported_commodities",
            "processing_capacity_note",
            "review_started_at",
            "reviewed_at",
            "reviewed_by",
            "verification_note",
            "suspended_at",
        } <= industry_columns
        assert "industry_verification_events" in sa.inspect(engine).get_table_names()
        requirement_columns = {
            column["name"]
            for column in sa.inspect(engine).get_columns("industry_requirements")
        }
        assert {
            "status",
            "title",
            "total_quantity_kg",
            "quantity_unit",
            "currency",
            "price_unit",
            "price_type",
            "min_price_per_kg",
            "max_price_per_kg",
            "price_updated_at",
            "collection_location",
            "quality_requirements",
            "moisture_max_pct",
            "published_at",
            "paused_at",
            "closed_at",
            "expired_at",
            "created_by",
            "version",
        } <= requirement_columns
        assert "industry_requirement_events" in sa.inspect(engine).get_table_names()
        listing_columns = {
            column["name"]
            for column in sa.inspect(engine).get_columns("produce_listings")
        }
        assert {
            "title",
            "price_original",
            "price_unit",
            "available_from",
            "available_until",
            "village",
            "collection_location",
            "image_paths",
            "published_at",
            "withdrawn_at",
            "expired_at",
            "version",
        } <= listing_columns
        assert "produce_listing_events" in sa.inspect(engine).get_table_names()
    finally:
        engine.dispose()


def test_upgrade_from_0021_preserves_requirement_state(tmp_path):
    """Existing requirements keep their active/retired meaning after 0022."""
    db_path, engine = _build_legacy_database(
        tmp_path,
        "0021_industry_verification_workflow",
        "legacy_0021_requirements.db",
    )
    try:
        with engine.begin() as connection:
            for requirement_id, active, minimum, maximum in (
                (1, 1, 100, 500),
                (2, 0, 50, 250),
            ):
                connection.exec_driver_sql(
                    "INSERT INTO industry_requirements "
                    "(id, industry_id, crop_id, required_grades, min_quantity_kg, "
                    "max_quantity_kg, is_active, created_at, updated_at) "
                    "VALUES (?, 1, 'crop_tomato', 'A', ?, ?, ?, "
                    "'2026-01-01', '2026-01-01')",
                    (requirement_id, minimum, maximum, active),
                )
    finally:
        engine.dispose()

    result = _run_manage_db(db_path, "upgrade")
    assert result.returncode == 0, result.stdout + result.stderr

    engine = _engine(db_path)
    try:
        assert current_revision(engine) == HEAD
        verify_schema_matches_metadata(engine)
        with engine.connect() as connection:
            rows = connection.exec_driver_sql(
                "SELECT id, status, is_active, total_quantity_kg, version "
                "FROM industry_requirements ORDER BY id"
            ).fetchall()
        assert [(row.id, row.status, row.is_active) for row in rows] == [
            (1, "published", 1),
            (2, "closed", 0),
        ]
        assert rows[0].total_quantity_kg == 500
        assert rows[1].total_quantity_kg == 250
        assert all(row.version == 1 for row in rows)
        assert "industry_requirement_events" in sa.inspect(engine).get_table_names()
    finally:
        engine.dispose()


def test_upgrade_from_0022_migrates_listing_lifecycle(tmp_path):
    """Historical listing statuses keep their meaning and price detail is backfilled."""
    db_path, engine = _build_legacy_database(
        tmp_path,
        "0022_procurement_requirement_lifecycle",
        "legacy_0022_listings.db",
    )
    engine.dispose()

    connection = sqlite3.connect(db_path)
    try:
        connection.execute(
            "INSERT INTO users "
            "(id, email, password_hash, role, full_name, is_active, is_verified, "
            "created_at, updated_at) "
            "VALUES (1, 'listing@example.com', 'hash', 'farmer', 'Listing Farmer', "
            "1, 0, '2026-01-01', '2026-01-01')"
        )
        connection.execute(
            "INSERT INTO farmer_profiles "
            "(id, user_id, farmer_code, created_at, updated_at) "
            "VALUES (1, 1, 'F-LISTING', '2026-01-01', '2026-01-01')"
        )
        for listing_id, status, price in (
            (1, "active", 42.5),
            (2, "inactive", 30.0),
            (3, "draft", 12.0),
        ):
            connection.execute(
                "INSERT INTO produce_listings "
                "(id, listing_code, farmer_id, crop_id, quantity_kg, unit, "
                "asking_price_per_kg, status, created_at, updated_at) "
                "VALUES (?, ?, 1, 'crop_tomato', 100, 'kg', ?, ?, "
                "'2026-02-01', '2026-02-01')",
                (listing_id, f"PL-LEGACY-{listing_id}", price, status),
            )
        connection.commit()
    finally:
        connection.close()

    result = _run_manage_db(db_path, "upgrade")
    assert result.returncode == 0, result.stdout + result.stderr

    engine = _engine(db_path)
    try:
        assert current_revision(engine) == HEAD
        verify_schema_matches_metadata(engine)
        assert "produce_listing_events" in sa.inspect(engine).get_table_names()
        with engine.connect() as connection:
            rows = connection.exec_driver_sql(
                "SELECT id, status, price_original, price_unit, version, published_at "
                "FROM produce_listings ORDER BY id"
            ).fetchall()
        assert [(row.id, row.status) for row in rows] == [
            (1, "published"),
            (2, "withdrawn"),
            (3, "draft"),
        ]
        assert rows[0].price_original == 42.5
        assert rows[0].price_unit == "INR_per_kg"
        assert all(row.version == 1 for row in rows)
        assert rows[0].published_at is not None
        assert rows[2].published_at is None
    finally:
        engine.dispose()


def test_upgrade_from_0017_proceeds_through_remaining_migrations(tmp_path):
    db_path, engine = _build_legacy_database(
        tmp_path, "0017_provenance_metadata", "legacy_0017_ok.db"
    )
    engine.dispose()

    result = _run_manage_db(db_path, "upgrade")
    assert result.returncode == 0, result.stdout + result.stderr
    assert f"upgraded to revision {HEAD}".lower() in (
        result.stdout.lower()
    )

    engine = _engine(db_path)
    try:
        assert current_revision(engine) == HEAD
        verify_schema_matches_metadata(engine)
        columns = {
            column["name"]
            for column in sa.inspect(engine).get_columns("market_records")
        }
        assert {"source_resource_id", "retrieved_at", "quality_flags"} <= columns
    finally:
        engine.dispose()


def test_upgrade_from_0018_to_0019_preserves_existing_rows(tmp_path):
    db_path, engine = _build_legacy_database(
        tmp_path, "0018_market_ingestion_enhancements", "legacy_0018_rows.db"
    )
    try:
        _insert_user(engine)
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "INSERT INTO refresh_tokens "
                "(id, user_id, jti, token_fingerprint, issued_at, expires_at) "
                "VALUES (1, 1, 'jti-1', 'fp-1', '2026-01-01', '2026-12-31')"
            )
    finally:
        engine.dispose()

    result = _run_manage_db(db_path, "upgrade")
    assert result.returncode == 0, result.stdout + result.stderr

    engine = _engine(db_path)
    try:
        assert current_revision(engine) == HEAD
        with engine.connect() as connection:
            rows = connection.exec_driver_sql(
                "SELECT id, user_id, family_id FROM refresh_tokens"
            ).fetchall()
        assert [row.id for row in rows] == [1]
        assert is_valid_family_id(rows[0].family_id, rows[0].user_id)
        assert rows[0].family_id.startswith("legacy-1-")
        assert migration_data_violations(engine) == ()
    finally:
        engine.dispose()


def test_upgrade_from_0016_rejects_genuinely_missing_existing_table(tmp_path):
    db_path, engine = _build_legacy_database(
        tmp_path, "0016_farmer_storage_records", "legacy_0016_missing_table.db"
    )
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql('DROP TABLE "storage_inspections"')
    finally:
        engine.dispose()

    before = _sqlite_objects(db_path)
    result = _run_manage_db(db_path, "upgrade")
    assert result.returncode == 1
    combined = (result.stdout + result.stderr).lower()
    assert "missing application tables" in combined
    assert "storage_inspections" in combined
    assert "upgraded to revision" not in combined

    engine = _engine(db_path)
    try:
        assert current_revision(engine) == "0016_farmer_storage_records"
    finally:
        engine.dispose()
    assert _sqlite_objects(db_path) == before


@pytest.mark.parametrize("drift", ["missing_index", "modified_column"])
def test_upgrade_from_0016_rejects_genuine_drift(tmp_path, drift):
    db_path, engine = _build_legacy_database(
        tmp_path, "0016_farmer_storage_records", f"legacy_0016_{drift}.db"
    )
    try:
        if drift == "missing_index":
            _drop_index(engine, "ix_users_email")
        else:
            _rebuild_table(
                engine,
                "storage_inspections",
                lambda table: setattr(table.c.notes, "type", sa.String(10)),
            )
    finally:
        engine.dispose()

    before = _sqlite_objects(db_path)
    result = _run_manage_db(db_path, "upgrade")
    assert result.returncode == 1
    combined = (result.stdout + result.stderr).lower()
    assert "does not match the schema expected at that revision" in combined
    assert "upgraded to revision" not in combined
    if drift == "missing_index":
        assert "ix_users_email" in combined
    else:
        assert "storage_inspections.notes" in combined

    engine = _engine(db_path)
    try:
        assert current_revision(engine) == "0016_farmer_storage_records"
    finally:
        engine.dispose()
    assert _sqlite_objects(db_path) == before


def test_failed_pre_validation_leaves_database_and_revision_untouched(tmp_path):
    """Genuine drift must be rejected before *any* pending migration is applied."""
    db_path, engine = _build_legacy_database(
        tmp_path, "0016_farmer_storage_records", "legacy_0016_no_write.db"
    )
    try:
        _rebuild_table(
            engine,
            "storage_inspections",
            lambda table: setattr(table.c.notes, "type", sa.String(10)),
        )
    finally:
        engine.dispose()

    before = _sqlite_objects(db_path)
    result = _run_manage_db(db_path, "upgrade")
    assert result.returncode == 1
    combined = (result.stdout + result.stderr).lower()
    assert "does not match the schema expected at that revision" in combined
    assert "upgraded to revision" not in combined

    # Pre-validation runs before the trial and before the real upgrade, so the
    # pending objects must not have been created and the revision must be intact.
    after = _sqlite_objects(db_path)
    assert after == before
    assert "provenance_metadata" not in {row[1] for row in after}
    engine = _engine(db_path)
    try:
        assert current_revision(engine) == "0016_farmer_storage_records"
        assert "family_id" not in {
            column["name"]
            for column in sa.inspect(engine).get_columns("refresh_tokens")
        }
        assert "ix_refresh_tokens_family_id" not in _index_names(
            db_path, "refresh_tokens"
        )
    finally:
        engine.dispose()


def test_upgrade_rejects_unknown_revision_without_modification(tmp_path):
    db_path = tmp_path / "unknown_revision.db"
    connection = sqlite3.connect(db_path)
    try:
        connection.execute(
            "CREATE TABLE alembic_version "
            "(version_num VARCHAR(32) NOT NULL PRIMARY KEY)"
        )
        connection.execute(
            "INSERT INTO alembic_version (version_num) VALUES (?)",
            ("9999_not_a_revision",),
        )
        connection.commit()
    finally:
        connection.close()

    before = _sqlite_objects(db_path)
    result = _run_manage_db(db_path, "upgrade")
    assert result.returncode == 1
    combined = (result.stdout + result.stderr).lower()
    assert "unknown revision" in combined
    assert "9999_not_a_revision" in combined
    assert "upgraded to revision" not in combined

    connection = sqlite3.connect(db_path)
    try:
        assert (
            connection.execute("SELECT version_num FROM alembic_version").fetchone()[0]
            == "9999_not_a_revision"
        )
    finally:
        connection.close()
    assert _sqlite_objects(db_path) == before


def test_successful_upgrade_verifies_head_schema_and_data_invariants(tmp_path):
    db_path, engine = _build_legacy_database(
        tmp_path, "0016_farmer_storage_records", "legacy_0016_verified.db"
    )
    engine.dispose()

    result = _run_manage_db(db_path, "upgrade")
    assert result.returncode == 0, result.stdout + result.stderr

    engine = _engine(db_path)
    try:
        drift = verify_schema_matches_metadata(engine)
        assert drift.is_complete and drift.is_verifiable
        schema.assert_migration_data_invariants(engine)
        assert migration_data_violations(engine) == ()
        assert current_revision(engine) == HEAD
    finally:
        engine.dispose()


def test_repeated_upgrade_at_head_is_idempotent(tmp_path):
    db_path, engine = _build_legacy_database(
        tmp_path, "0016_farmer_storage_records", "legacy_0016_repeat.db"
    )
    engine.dispose()

    first = _run_manage_db(db_path, "upgrade")
    assert first.returncode == 0, first.stdout + first.stderr
    after_first = _sqlite_objects(db_path)

    second = _run_manage_db(db_path, "upgrade")
    assert second.returncode == 0, second.stdout + second.stderr
    combined = second.stdout.lower()
    assert f"already at revision {HEAD}" in combined
    assert "upgraded to revision" not in combined

    assert _sqlite_objects(db_path) == after_first
    engine = _engine(db_path)
    try:
        assert current_revision(engine) == HEAD
    finally:
        engine.dispose()


# ===========================================================================
# 19. Round 4 - real-migration compatibility, downgrade safety and recovery
# ===========================================================================
_CANONICAL_0020_INDEXES = [
    ("b2c_selling_plans", "ix_b2c_selling_plans_created_at"),
    ("b2c_selling_plans", "ix_b2c_selling_plans_farmer_id"),
    ("b2c_selling_plans", "ix_b2c_selling_plans_listing_id"),
    ("delivery_acknowledgements", "ix_delivery_acknowledgements_created_at"),
    ("farmer_storage_records", "ix_farmer_storage_records_created_at"),
    ("farmer_storage_records", "ix_farmer_storage_records_crop_id"),
    ("farmer_storage_records", "ix_farmer_storage_records_farmer_id"),
    ("farmer_storage_records", "ix_farmer_storage_records_listing_id"),
    ("farmer_storage_records", "ix_farmer_storage_records_record_code"),
    ("procurement_requests", "ix_procurement_requests_buyer_id"),
    ("provenance_metadata", "ix_provenance_metadata_created_at"),
    ("provenance_metadata", "ix_provenance_metadata_entity_id"),
    ("provenance_metadata", "ix_provenance_metadata_entity_type"),
    ("provenance_metadata", "ix_provenance_metadata_verification_status"),
    ("retail_price_references", "ix_retail_price_references_created_at"),
    ("retail_price_references", "ix_retail_price_references_crop_id"),
    ("retail_price_references", "ix_retail_price_references_district"),
    ("retail_price_references", "ix_retail_price_references_grade"),
    ("retail_price_references", "ix_retail_price_references_is_active"),
    ("retail_price_references", "ix_retail_price_references_observed_on"),
    ("retail_price_references", "ix_retail_price_references_state"),
    ("storage_inspections", "ix_storage_inspections_created_at"),
    ("storage_inspections", "ix_storage_inspections_record_id"),
    ("transactions", "ix_transactions_created_by_user_id"),
    ("transactions", "ix_transactions_delivery_id"),
]


def _run_alembic(db_path: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "alembic", "-c", "alembic.ini", *args],
        cwd=str(BACKEND_DIR),
        env=_env(db_path),
        capture_output=True,
        text=True,
        timeout=180,
    )


def _collect_operations(source: str) -> dict[str, object]:
    """Parse a migration snippet and collect the operations it declares."""
    tree = ast.parse(source)
    created_tables: set[str] = set()
    added_columns: dict[str, set[str]] = {}
    created_indexes: dict[str, set[str]] = {}
    altered_columns: dict[str, set[str]] = {}
    created_foreign_keys: set[str] = set()
    created_check_constraints: dict[str, set[str]] = {}
    schema._collect_pending_operations(
        tree.body,
        constants=schema._module_constants(tree),
        batch_table=None,
        batch_var=None,
        created_tables=created_tables,
        added_columns=added_columns,
        created_indexes=created_indexes,
        altered_columns=altered_columns,
        created_foreign_keys=created_foreign_keys,
        created_check_constraints=created_check_constraints,
    )
    return {
        "tables": created_tables,
        "columns": added_columns,
        "indexes": created_indexes,
        "altered": altered_columns,
        "foreign_keys": created_foreign_keys,
        "checks": created_check_constraints,
    }


# ---------------------------------------------------------------------------
# 19a. Parser fails closed on dynamic SQL and resolves every FK form
# ---------------------------------------------------------------------------
def test_pending_parser_fails_closed_on_ddl_in_execute():
    with pytest.raises(schema.SchemaManagementError, match="non-DML"):
        _collect_operations('op.execute("CREATE TABLE hidden (id INTEGER)")')

    with pytest.raises(schema.SchemaManagementError, match="non-DML"):
        _collect_operations('op.execute(sa.text("DROP TABLE users"))')


def test_pending_parser_fails_closed_on_unresolvable_execute():
    with pytest.raises(schema.SchemaManagementError):
        _collect_operations("op.execute(some_dynamic_sql)")

    with pytest.raises(schema.SchemaManagementError):
        _collect_operations('op.execute(f"ALTER TABLE {name} ADD COLUMN x INTEGER")')


def test_pending_parser_accepts_provably_safe_dml_execute():
    collected = _collect_operations(
        'op.execute(sa.text("UPDATE delivery_acknowledgements SET updated_at = '
        'created_at WHERE updated_at IS NULL"))'
    )
    assert collected["tables"] == set()
    assert collected["columns"] == {}


def test_pending_parser_detects_inline_foreign_key_on_add_column():
    collected = _collect_operations(
        'op.add_column("transactions", sa.Column("created_by_user_id", '
        'sa.Integer, sa.ForeignKey("users.id", ondelete="SET NULL")))'
    )
    assert collected["columns"]["transactions"] == {"created_by_user_id"}
    assert (
        "missing foreign key: transactions(created_by_user_id) -> users(id) "
        "ON DELETE SET NULL"
    ) in collected["foreign_keys"]


def test_pending_parser_detects_positional_batch_foreign_key():
    collected = _collect_operations(
        """
with op.batch_alter_table("settlements") as batch_op:
    batch_op.create_foreign_key(
        "fk_settlements_verified_by",
        "users",
        ["verified_by_user_id"],
        ["id"],
        ondelete="SET NULL",
    )
"""
    )
    assert (
        "missing foreign key: settlements(verified_by_user_id) -> users(id) "
        "ON DELETE SET NULL"
    ) in collected["foreign_keys"]


def test_pending_parser_detects_keyword_batch_foreign_key():
    collected = _collect_operations(
        """
with op.batch_alter_table("transactions") as batch_op:
    batch_op.create_foreign_key(
        constraint_name="fk_transactions_created_by",
        referent_table="users",
        local_cols=["created_by_user_id"],
        remote_cols=["id"],
        ondelete="CASCADE",
    )
"""
    )
    assert (
        "missing foreign key: transactions(created_by_user_id) -> users(id) "
        "ON DELETE CASCADE"
    ) in collected["foreign_keys"]


# ---------------------------------------------------------------------------
# 19b. SQLite URI handling never silently skips validation or backup
# ---------------------------------------------------------------------------
def test_sqlite_uri_database_path_resolves_and_rejects_memory():
    from sqlalchemy.engine import make_url

    resolved = manage_db._sqlite_uri_database_path(
        make_url("sqlite:///file:C:/temp/a.db?uri=true")
    )
    assert resolved == Path("C:/temp/a.db")

    for url in (
        "sqlite:///file::memory:?uri=true",
        "sqlite:///file:?uri=true",
    ):
        with pytest.raises(SchemaManagementError, match="In-memory"):
            manage_db._sqlite_uri_database_path(make_url(url))


def test_sqlite_database_path_rejects_in_memory_and_missing_files(tmp_path):
    memory = sa.create_engine("sqlite://")
    try:
        with pytest.raises(SchemaManagementError, match="In-memory"):
            manage_db._sqlite_database_path(memory)
    finally:
        memory.dispose()

    missing = sa.create_engine(f"sqlite:///{(tmp_path / 'missing.db').as_posix()}")
    try:
        with pytest.raises(SchemaManagementError, match="does not exist"):
            manage_db._sqlite_database_path(missing)
    finally:
        missing.dispose()


def test_sqlite_database_path_resolves_file_uri_engine(tmp_path):
    db_path = tmp_path / "uri_on_disk.db"
    sqlite3.connect(db_path).close()
    engine = sa.create_engine(f"sqlite:///file:{db_path.as_posix()}?uri=true")
    try:
        assert manage_db._sqlite_database_path(engine) == db_path.resolve()
    finally:
        engine.dispose()


# ---------------------------------------------------------------------------
# 19c. F-02: migration 0010 creates each index exactly once
# ---------------------------------------------------------------------------
def test_migration_0010_creates_each_index_once(tmp_path):
    db_path = tmp_path / "migration_0010.db"
    connection = sqlite3.connect(db_path)
    try:
        connection.executescript(
            """
            CREATE TABLE users (id INTEGER PRIMARY KEY);
            CREATE TABLE deliveries (id INTEGER PRIMARY KEY);
            CREATE TABLE alembic_version (
                version_num VARCHAR(32) NOT NULL PRIMARY KEY
            );
            INSERT INTO alembic_version
                VALUES ('0009_deliveries_phase3224_ack');
            """
        )
        connection.commit()
    finally:
        connection.close()

    result = _run_alembic(db_path, "upgrade", "0010_delivery_acknowledgements")
    assert result.returncode == 0, result.stdout + result.stderr

    expected = {
        "ix_delivery_acknowledgements_actor_user_id",
        "ix_delivery_acknowledgements_delivery_id",
        "ix_delivery_acknowledgements_delivery_created",
    }
    assert _index_names(db_path, "delivery_acknowledgements") == expected

    connection = sqlite3.connect(db_path)
    try:
        rows = connection.execute(
            "SELECT name, sql FROM sqlite_master "
            "WHERE type='index' AND tbl_name='delivery_acknowledgements' "
            "AND sql IS NOT NULL"
        ).fetchall()
    finally:
        connection.close()
    assert len(rows) == len(expected)
    assert len({name for name, _ in rows}) == len(expected)


# ---------------------------------------------------------------------------
# 19d. F-01: a realistic 0018 database (not metadata-perfect) upgrades
# ---------------------------------------------------------------------------
def _build_realistic_0018_drift_database(tmp_path: Path, name: str) -> Path:
    """Build a genuine 0018-shaped database with the observed production drift.

    This mirrors the real dev database: the historical 0010 table lacks
    ``updated_at``, ``produce_listings.unit`` is nullable, and the canonical
    ``ix_<table>_<column>`` indexes introduced by the metadata do not exist.
    """
    db_path, engine = _build_legacy_database(
        tmp_path, "0018_market_ingestion_enhancements", name
    )
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql(
                'ALTER TABLE "delivery_acknowledgements" DROP COLUMN "updated_at"'
            )
        _rebuild_table(
            engine,
            "produce_listings",
            lambda table: setattr(table.c.unit, "nullable", True),
        )
        for _, index in _CANONICAL_0020_INDEXES:
            _drop_index(engine, index)
    finally:
        engine.dispose()
    return db_path


def test_realistic_0018_drift_upgrades_and_preserves_rows(tmp_path):
    db_path = _build_realistic_0018_drift_database(tmp_path, "realistic_0018.db")

    # Insert rows that exercise both reconciliations. Foreign-key enforcement is
    # off in the raw SQLite connection, exactly as it is on the real file.
    connection = sqlite3.connect(db_path)
    try:
        connection.execute(
            "INSERT INTO delivery_acknowledgements "
            "(delivery_id, received_kg, rejected_kg, is_correction, created_at) "
            "VALUES (999, 12.5, 0, 0, '2026-02-03 04:05:06')"
        )
        connection.execute(
            "INSERT INTO produce_listings "
            "(listing_code, farmer_id, crop_id, quantity_kg, unit, status, "
            "created_at, updated_at) "
            "VALUES ('LIST-DRIFT-1', 1, 'crop_drift', 7.5, NULL, 'draft', "
            "'2026-02-03 04:05:06', '2026-02-03 04:05:06')"
        )
        connection.commit()
    finally:
        connection.close()

    result = _run_manage_db(db_path, "upgrade")
    assert result.returncode == 0, result.stdout + result.stderr
    assert f"upgraded to revision {HEAD}" in (
        result.stdout.lower()
    )

    engine = _engine(db_path)
    try:
        assert current_revision(engine) == HEAD
        drift = verify_schema_matches_metadata(engine)
        assert drift.is_complete and drift.is_verifiable
        assert migration_data_violations(engine) == ()

        inspector = sa.inspect(engine)
        updated = {
            column["name"]: column
            for column in inspector.get_columns("delivery_acknowledgements")
        }
        assert updated["updated_at"]["nullable"] is False
        unit = {
            column["name"]: column
            for column in inspector.get_columns("produce_listings")
        }["unit"]
        assert unit["nullable"] is False
    finally:
        engine.dispose()

    # Backfilled and preserved rows.
    connection = sqlite3.connect(db_path)
    try:
        ack = connection.execute(
            "SELECT received_kg, created_at, updated_at "
            "FROM delivery_acknowledgements WHERE delivery_id = 999"
        ).fetchone()
        assert ack is not None
        assert ack[0] == 12.5
        assert ack[2] == ack[1]
        assert connection.execute(
            "SELECT unit FROM produce_listings WHERE listing_code = 'LIST-DRIFT-1'"
        ).fetchone() == ("kg",)
    finally:
        connection.close()

    for table, index in _CANONICAL_0020_INDEXES:
        assert index in _index_names(db_path, table)


# ---------------------------------------------------------------------------
# 19e. F-03: historical downgrade still works, reconciliation downgrade refuses
# ---------------------------------------------------------------------------
def test_historical_0016_to_0017_downgrade_preserves_rows(tmp_path):
    db_path, engine = _build_legacy_database(
        tmp_path, "0016_farmer_storage_records", "f03_0016.db"
    )
    try:
        _insert_user(engine)
    finally:
        engine.dispose()

    upgrade = _run_alembic(db_path, "upgrade", "0017_provenance_metadata")
    assert upgrade.returncode == 0, upgrade.stdout + upgrade.stderr
    assert "provenance_metadata" in _sqlite_tables(db_path)

    downgrade = _run_alembic(db_path, "downgrade", "0016_farmer_storage_records")
    assert downgrade.returncode == 0, downgrade.stdout + downgrade.stderr
    assert "provenance_metadata" not in _sqlite_tables(db_path)

    engine = _engine(db_path)
    try:
        assert current_revision(engine) == "0016_farmer_storage_records"
        with engine.connect() as connection:
            assert connection.exec_driver_sql(
                "SELECT COUNT(*) FROM users"
            ).scalar() == 1
    finally:
        engine.dispose()


def test_0020_downgrade_refuses_and_keeps_head_revision(tmp_path):
    db_path, engine = _complete_schema_at_head(tmp_path, "f03_head.db")
    try:
        _insert_user(engine)
    finally:
        engine.dispose()

    before = _sqlite_objects(db_path)
    config = schema.alembic_config()
    engine = _engine(db_path)
    try:
        with engine.connect() as connection:
            config.attributes["connection"] = connection
            with pytest.raises(RuntimeError, match="forward-only"):
                alembic_command.downgrade(config, "0019_refresh_token_family")
        assert current_revision(engine) == HEAD
        with engine.connect() as connection:
            assert connection.exec_driver_sql(
                "SELECT COUNT(*) FROM users"
            ).scalar() == 1
    finally:
        engine.dispose()
    assert _sqlite_objects(db_path) == before


# ---------------------------------------------------------------------------
# 19f. F-04: verified backup, WAL-safe copies and automatic restore
# ---------------------------------------------------------------------------
def test_copy_sqlite_database_includes_committed_wal_writes(tmp_path):
    source = tmp_path / "wal_source.db"
    connection = sqlite3.connect(source)
    try:
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("CREATE TABLE items (id INTEGER PRIMARY KEY, value TEXT)")
        connection.commit()
        connection.execute("INSERT INTO items (value) VALUES ('committed-in-wal')")
        connection.commit()
        assert source.with_name(source.name + "-wal").exists()

        backup = tmp_path / "wal_backup.db"
        manage_db._copy_sqlite_database(source, backup)
    finally:
        connection.close()

    copied = sqlite3.connect(backup)
    try:
        assert copied.execute("SELECT value FROM items").fetchall() == [
            ("committed-in-wal",)
        ]
        assert copied.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        # The snapshot is a single rollback-journal database, not a WAL pair.
        assert copied.execute("PRAGMA journal_mode").fetchone()[0] == "delete"
    finally:
        copied.close()


def test_verified_backup_records_expected_revision(tmp_path):
    _, engine = _complete_schema_at_head(tmp_path, "backup_revision.db")
    try:
        backup = manage_db._create_verified_backup(engine, HEAD)
        assert backup is not None and backup.is_file()
        manage_db._verify_sqlite_backup(backup, HEAD)
        with pytest.raises(SchemaManagementError, match="expected"):
            manage_db._verify_sqlite_backup(backup, "0001_baseline")
    finally:
        engine.dispose()


def test_corrupted_backup_is_rejected(tmp_path):
    corrupted = tmp_path / "corrupted.db"
    corrupted.write_bytes(b"this is definitely not a sqlite database" * 64)
    with pytest.raises(SchemaManagementError, match="not a readable SQLite"):
        manage_db._verify_sqlite_backup(corrupted, HEAD)


def test_restore_replaces_partial_ddl_and_preserves_data(tmp_path):
    db_path, engine = _complete_schema_at_head(tmp_path, "restore_partial.db")
    try:
        _insert_user(engine)
        backup = manage_db._create_verified_backup(engine, HEAD)
        assert backup is not None
        with engine.begin() as connection:
            connection.exec_driver_sql("CREATE TABLE partial_marker (id INTEGER)")
    finally:
        engine.dispose()

    manage_db._restore_sqlite_database(backup, db_path, HEAD)

    assert "partial_marker" not in _sqlite_tables(db_path)
    connection = sqlite3.connect(db_path)
    try:
        assert connection.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 1
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    finally:
        connection.close()
    engine = _engine(db_path)
    try:
        assert current_revision(engine) == HEAD
    finally:
        engine.dispose()


def test_recovery_refuses_locked_live_database(tmp_path):
    db_path, engine = _complete_schema_at_head(tmp_path, "restore_locked.db")
    try:
        backup = manage_db._create_verified_backup(engine, HEAD)
        assert backup is not None
    finally:
        engine.dispose()

    locker = sqlite3.connect(db_path, timeout=1.0)
    try:
        locker.execute("BEGIN EXCLUSIVE")
        with pytest.raises(SchemaManagementError, match="locked"):
            manage_db._restore_sqlite_database(backup, db_path, HEAD)
    finally:
        locker.rollback()
        locker.close()

    # The live database was never replaced, so it is still at head and readable.
    engine = _engine(db_path)
    try:
        assert current_revision(engine) == HEAD
    finally:
        engine.dispose()


def test_live_upgrade_failure_restores_verified_backup(tmp_path, monkeypatch):
    db_path = tmp_path / "live_failure.db"
    engine = _engine(db_path)
    Base.metadata.create_all(bind=engine)
    with engine.begin() as connection:
        script = ScriptDirectory.from_config(schema.alembic_config())
        MigrationContext.configure(connection).stamp(
            script, "0019_refresh_token_family"
        )
    _insert_user(engine)

    monkeypatch.setattr(manage_db, "engine", engine)
    real_upgrade = manage_db.command.upgrade

    def fake_upgrade(config, revision):
        if config.attributes.get("connection") is not None:
            # The isolated trial still runs the real migrations.
            return real_upgrade(config, revision)
        # The live call: simulate a partially applied, non-transactional DDL
        # failure after the backup was taken.
        with engine.begin() as connection:
            connection.exec_driver_sql("CREATE TABLE partial_marker (id INTEGER)")
        raise RuntimeError("injected live migration failure")

    monkeypatch.setattr(manage_db.command, "upgrade", fake_upgrade)

    try:
        with pytest.raises(SchemaManagementError) as exc_info:
            manage_db._upgrade()
    finally:
        engine.dispose()

    message = str(exc_info.value).lower()
    assert "restored from the verified pre-upgrade backup" in message
    assert "injected live migration failure" in message

    assert "partial_marker" not in _sqlite_tables(db_path)
    connection = sqlite3.connect(db_path)
    try:
        assert connection.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 1
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert connection.execute(
            "SELECT version_num FROM alembic_version"
        ).fetchone()[0] == "0019_refresh_token_family"
    finally:
        connection.close()

