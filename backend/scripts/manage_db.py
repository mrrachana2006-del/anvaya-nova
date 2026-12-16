"""Explicit Alembic schema-management CLI for ANVAYA NOVA.

Alembic is the authoritative schema manager. The API process only verifies that
the database is at the current head revision; it never creates or alters tables.

Usage (from the project root):

    python -m backend.scripts.manage_db status
    python -m backend.scripts.manage_db verify
    python -m backend.scripts.manage_db upgrade
    python -m backend.scripts.manage_db stamp-head
    python -m backend.scripts.manage_db bootstrap
    python -m backend.scripts.manage_db bootstrap --adopt-existing

``bootstrap`` is the documented fresh-install path and refuses to run against a
database that is not genuinely empty. The historical revision
``0002_listing_phase321`` cannot run on a brand-new SQLite database because of a
pre-existing circular-dependency error, so ``bootstrap`` applies the
metadata-based baseline (``0001_baseline``), comprehensively verifies that the
resulting schema and migration data match the current model, and only then
records the head revision.

``bootstrap --adopt-existing`` is the explicit opt-in for a pre-existing,
complete schema that has no Alembic revision. It inspects and verifies the
schema and data but never repairs anything: if any required object or data
invariant is missing, adoption is refused and the database is left untouched.

``upgrade`` validates the starting state first (rejecting stamped-but-empty or
otherwise inconsistent databases), runs the pending migrations, then performs
full schema and migration-data verification. It exits nonzero and never prints a
success message unless that post-migration verification passes.

``stamp-head`` applies the same comprehensive verification before writing any
revision. It refuses a known-but-behind revision: use ``upgrade`` so pending
migrations actually run. Only ``bootstrap`` has a separate, fully verified path
that advances the baseline revision it just created.
"""
from __future__ import annotations

import argparse
import os
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

from alembic import command

from backend.app.config import settings
from backend.app.database.engine import create_database_engine, initialize_database
from backend.app.database.schema import (
    SchemaManagementError,
    alembic_config,
    assert_migration_data_invariants,
    current_revision,
    database_is_empty,
    existing_schema_objects,
    head_revision,
    known_revisions,
    migration_data_violations,
    pending_schema_changes,
    schema_drift,
    stamp_head_after_bootstrap_verification,
    stamp_head_after_verification,
    verify_schema_matches_metadata,
)
from backend.app.database.session import engine


def _recovery_guidance(action: str) -> str:
    return (
        f"{action} failed after baseline DDL started. SQLite DDL is not "
        "transactional, so the database may be partially initialised. Restore the "
        "pre-bootstrap backup, or delete the SQLite file and retry bootstrap. "
        "Never stamp a partially initialised database."
    )


def _status() -> int:
    current = current_revision(engine)
    head = head_revision()
    drift = schema_drift(engine)
    violations = migration_data_violations(engine)
    print(f"database: {engine.url.render_as_string(hide_password=True)}")
    print(f"current revision: {current or '<none>'}")
    print(f"head revision: {head}")
    print(f"at head: {current == head}")
    print(f"schema: {drift.describe()}")
    if violations:
        print(
            "data invariants: "
            + "; ".join(
                f"{violation.revision}: {violation.description}"
                for violation in violations
            )
        )
    else:
        print("data invariants: ok")

    healthy = (
        current == head
        and drift.is_complete
        and drift.is_verifiable
        and not violations
    )
    print(f"status: {'ok' if healthy else 'attention required'}")
    return 0 if healthy else 1


def _verify() -> int:
    drift = verify_schema_matches_metadata(engine)
    assert_migration_data_invariants(engine)
    print(f"schema and data match metadata ({drift.describe()})")
    return 0


def _sqlite_uri_database_path(url) -> Path:
    """Convert a ``mode=ro``/``uri=true`` style SQLite URL into a filesystem path.

    SQLAlchemy exposes the raw database portion with the ``file:`` prefix intact
    for URI URLs (for example ``file:C:/data/app.db``). In-memory URIs cannot be
    backed up or trialled and are rejected explicitly instead of being skipped.
    """
    database = url.database or ""
    query = dict(url.query)
    raw = database
    if raw.startswith("file:"):
        raw = raw[len("file:") :]
    # Some drivers keep the URI query in the database portion; never treat it as
    # part of the path.
    raw = raw.split("?", 1)[0]
    mode = str(query.get("mode", "")).lower()
    if raw in {"", ":memory:"} or raw.startswith(":memory:") or mode == "memory":
        raise SchemaManagementError(
            "In-memory SQLite databases cannot be backed up or trial-migrated; "
            "use a file-backed SQLite database (or PostgreSQL) for managed "
            "upgrades."
        )
    # Windows file URIs may be ``file:C:/path`` or ``file:///C:/path``.
    if raw.startswith("//"):
        raw = raw[2:]
    if raw.startswith("/") and len(raw) >= 3 and raw[1].isalpha() and raw[2] == ":":
        raw = raw[1:]
    return Path(raw)


def _sqlite_database_path(engine) -> Path | None:
    """Return the on-disk SQLite database path, or ``None`` if not SQLite.

    URI-style SQLite URLs are resolved to a real path so they cannot silently
    bypass trial-migration validation or backup. Unsupported SQLite URLs
    (in-memory, missing database part) are rejected with a clear error.
    """
    if engine.dialect.name != "sqlite":
        return None
    url = engine.url
    database = url.database
    query = dict(url.query)
    is_uri = bool(database and database.startswith("file:")) or str(
        query.get("uri", "")
    ).lower() in {"1", "true", "yes", "on"}
    if is_uri:
        path = _sqlite_uri_database_path(url)
    else:
        if not database or database == ":memory:":
            raise SchemaManagementError(
                "In-memory SQLite databases cannot be backed up or "
                "trial-migrated; use a file-backed SQLite database (or "
                "PostgreSQL) for managed upgrades."
            )
        path = Path(database)
    path = path.resolve()
    if not path.is_file():
        raise SchemaManagementError(
            f"SQLite database file {path} does not exist; refusing to guess its "
            "location for backup or trial validation."
        )
    return path


def _sqlite_uri(path: Path, *, immutable: bool = False) -> str:
    params = "mode=ro"
    if immutable:
        params += "&immutable=1"
    return f"file:{path.as_posix()}?{params}"


def _backup_connection(source_uri: str, destination: Path) -> None:
    source = sqlite3.connect(source_uri, uri=True)
    try:
        target = sqlite3.connect(destination)
        try:
            source.backup(target)
        finally:
            target.close()
    finally:
        source.close()


def _copy_sqlite_database(source_path: Path, destination: Path) -> None:
    """Copy a SQLite database into a consistent snapshot via the backup API.

    Sidecar handling:

    * A quiescent rollback-journal database is read with
      ``mode=ro&immutable=1``; SQLite takes no locks and creates no ``-wal`` /
      ``-shm`` / ``-journal`` files next to the live database.
    * If a ``-wal`` or hot ``-journal`` exists, the main file and that sidecar
      are staged into a temporary directory first, replayed/checkpointed there,
      and integrity-checked. The live directory is never opened by SQLite, so
      read-only inspection cannot create sidecars beside it and cannot corrupt
      the original. A torn snapshot is refused by the integrity check.
    """
    sidecars = [
        source_path.with_name(source_path.name + suffix)
        for suffix in ("-wal", "-journal")
    ]
    if any(sidecar.exists() for sidecar in sidecars):
        with tempfile.TemporaryDirectory(prefix="anvaya-sqlite-stage-") as stage_dir:
            staged = Path(stage_dir) / "stage.db"
            shutil.copy2(source_path, staged)
            for suffix in ("-wal", "-journal"):
                sidecar = source_path.with_name(source_path.name + suffix)
                if sidecar.exists():
                    shutil.copy2(sidecar, staged.with_name(staged.name + suffix))
            staged_connection = sqlite3.connect(staged)
            try:
                # Fold any write-ahead log into the staged main file and switch
                # to a rollback journal so the snapshot is a single file.
                staged_connection.execute("PRAGMA journal_mode=DELETE")
                staged_connection.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                integrity = staged_connection.execute(
                    "PRAGMA integrity_check"
                ).fetchone()[0]
            finally:
                staged_connection.close()
            if integrity != "ok":
                raise SchemaManagementError(
                    "The SQLite snapshot failed an integrity check while staging "
                    "its sidecar files. Stop every writer and retry; the live "
                    "database was not modified."
                )
            shutil.copy2(staged, destination)
        return

    # Quiescent database: immutable read is lock-free and creates no sidecars.
    _backup_connection(_sqlite_uri(source_path, immutable=True), destination)


def _verify_sqlite_backup(backup: Path, expected_revision: str | None) -> None:
    """Verify a backup's integrity and recorded Alembic revision."""
    try:
        connection = sqlite3.connect(backup)
        try:
            integrity = connection.execute("PRAGMA integrity_check").fetchone()[0]
            if integrity != "ok":
                raise SchemaManagementError(
                    f"SQLite integrity check failed for backup {backup}: {integrity!r}."
                )
            try:
                row = connection.execute(
                    "SELECT version_num FROM alembic_version"
                ).fetchone()
            except sqlite3.OperationalError:
                row = None
            revision = row[0] if row else None
            if revision != expected_revision:
                raise SchemaManagementError(
                    f"Backup {backup} records revision {revision!r}, expected "
                    f"{expected_revision!r}; refusing to rely on it."
                )
        finally:
            connection.close()
    except sqlite3.DatabaseError as exc:
        # A truncated or non-SQLite file must be refused explicitly; it can never
        # be treated as a usable recovery point.
        raise SchemaManagementError(
            f"Backup {backup} is not a readable SQLite database: {exc}"
        ) from exc


def _create_verified_backup(engine, expected_revision: str | None) -> Path | None:
    """Create and verify a consistent pre-upgrade backup (SQLite only)."""
    source_path = _sqlite_database_path(engine)
    if source_path is None:
        return None
    workdir = Path(tempfile.mkdtemp(prefix="anvaya-upgrade-backup-"))
    backup = workdir / "pre_upgrade.db"
    _copy_sqlite_database(source_path, backup)
    _verify_sqlite_backup(backup, expected_revision)
    return backup


def _assert_sqlite_not_locked(path: Path) -> None:
    """Refuse recovery when another process still holds the live database."""
    try:
        connection = sqlite3.connect(path, timeout=2.0)
    except sqlite3.Error:
        # An unreadable/corrupt database has no live writer to protect; the atomic
        # replace below still refuses to clobber a locked file on Windows.
        return
    try:
        connection.execute("BEGIN EXCLUSIVE")
        connection.rollback()
    except sqlite3.OperationalError as exc:
        raise SchemaManagementError(
            f"The live database {path} is locked by another process ({exc}); "
            "refusing to overwrite it during recovery. Stop the application and "
            "restore from the verified backup manually."
        ) from exc
    finally:
        connection.close()


def _restore_sqlite_database(
    backup: Path, live_path: Path, expected_revision: str | None
) -> None:
    """Restore ``live_path`` from a verified backup, then re-verify it.

    The backup is first materialised into a sibling temporary file and verified
    there. An atomic replace only happens while no other process holds the live
    database, so a concurrent writer is never silently overwritten.
    """
    temporary = live_path.with_name(live_path.name + ".restore-tmp")
    if temporary.exists():
        temporary.unlink()
    try:
        _copy_sqlite_database(backup, temporary)
        _verify_sqlite_backup(temporary, expected_revision)
        _assert_sqlite_not_locked(live_path)
        os.replace(temporary, live_path)
        for suffix in ("-wal", "-shm", "-journal"):
            sidecar = live_path.with_name(live_path.name + suffix)
            if sidecar.exists():
                sidecar.unlink()
        _verify_sqlite_backup(live_path, expected_revision)
    finally:
        if temporary.exists():
            temporary.unlink()


def _recover_after_failed_upgrade(
    engine, backup_path: Path | None, expected_revision: str | None
) -> str:
    """Restore a failed live upgrade from the verified backup, or explain how to."""
    if backup_path is None:
        return (
            "No automatic recovery is available for this backend; restore the "
            "database from your own backup and run `manage_db status` to verify it."
        )
    try:
        live_path = _sqlite_database_path(engine)
    except SchemaManagementError as exc:
        return (
            f"Restore the verified pre-upgrade backup {backup_path} manually: {exc}"
        )
    if live_path is None:
        return (
            f"No automatic SQLite restore is available; the verified pre-upgrade "
            f"backup is at {backup_path}."
        )
    try:
        _restore_sqlite_database(backup_path, live_path, expected_revision)
    except Exception as restore_exc:  # noqa: BLE001 - report every restore failure
        return (
            f"Automatic restore FAILED: {type(restore_exc).__name__}: "
            f"{restore_exc}. The verified pre-upgrade backup is preserved at "
            f"{backup_path}; stop the application and restore it manually."
        )
    return (
        f"The live database was restored from the verified pre-upgrade backup at "
        f"{backup_path}, is back at revision {expected_revision!r}, and passed an "
        "integrity check."
    )


def _validate_upgrade_against_trial(engine) -> None:
    """Replay the pending migrations on an isolated copy before touching the live DB.

    SQLite DDL is not transactional, so a failure part-way through the real
    upgrade would leave a partially migrated database. This trial runs the exact
    normal Alembic upgrade path on a byte-consistent copy, then verifies the full
    head schema and data invariants on that copy. Nothing is written to the live
    database or its revision.

    Non-SQLite databases and in-memory databases are skipped here; their
    revision-aware pre-check still uses the metadata comparison filtered by the
    pending migration objects.
    """
    source_path = _sqlite_database_path(engine)
    if source_path is None:
        return

    workdir = Path(tempfile.mkdtemp(prefix="anvaya-upgrade-trial-"))
    trial_path = workdir / "trial.db"
    trial_engine = None
    try:
        _copy_sqlite_database(source_path, trial_path)
        trial_engine = create_database_engine(
            f"sqlite:///{trial_path.as_posix()}",
            busy_timeout_ms=settings.SQLITE_BUSY_TIMEOUT_MS,
        )
        config = alembic_config()
        with trial_engine.connect() as connection:
            config.attributes["connection"] = connection
            command.upgrade(config, "head")

        verify_schema_matches_metadata(trial_engine)
        assert_migration_data_invariants(trial_engine)
        trial_revision = current_revision(trial_engine)
        expected = head_revision()
        if trial_revision != expected:
            raise SchemaManagementError(
                "Pre-upgrade trial finished but the isolated copy records "
                f"revision {trial_revision!r}, not {expected!r}."
            )
    except SchemaManagementError:
        raise
    except Exception as exc:  # noqa: BLE001 - report every trial failure clearly
        raise SchemaManagementError(
            "Pre-upgrade validation failed while applying the pending migrations "
            "to an isolated copy of the database; the live database and its "
            f"revision were not modified. {type(exc).__name__}: {exc}"
        ) from exc
    finally:
        if trial_engine is not None:
            trial_engine.dispose()
        shutil.rmtree(workdir, ignore_errors=True)


def _upgrade() -> int:
    initialize_database(engine)
    current = current_revision(engine)
    head = head_revision()
    revisions = known_revisions()

    # Validate the starting state before Alembic is allowed to write anything.
    if current is None:
        if database_is_empty(engine):
            raise SchemaManagementError(
                "Database is empty; use `python -m backend.scripts.manage_db "
                "bootstrap` for a fresh install."
            )
        raise SchemaManagementError(
            "Database has no Alembic revision but is not empty; refusing to run "
            "baseline DDL over existing objects. Use `bootstrap --adopt-existing` "
            "only for a complete, trusted schema, or restore from backup."
        )

    if current not in revisions:
        raise SchemaManagementError(
            f"Database records unknown revision {current!r}; refusing to upgrade. "
            "Restore the matching code/migration history or a database backup."
        )

    if current == head:
        # A revision row at head is not proof that the schema exists. This is the
        # stamped-but-empty case: verify before claiming success.
        drift = verify_schema_matches_metadata(engine)
        assert_migration_data_invariants(engine)
        print(
            f"database already at revision {head} and verified "
            f"({drift.describe()})"
        )
        return 0

    # Behind head. Verify the live database against the schema expected at its
    # *current* revision, not against full head metadata. Objects that the
    # pending migrations are proven to create or redefine are suppressed; every
    # other missing or altered object is genuine drift and refuses the upgrade.
    pending = pending_schema_changes(current)
    drift = schema_drift(engine, pending=pending)
    if not drift.is_verifiable:
        raise SchemaManagementError(
            "Database cannot be comprehensively verified before upgrade: "
            f"{drift.describe()}."
        )
    if drift.missing_tables:
        raise SchemaManagementError(
            f"Database records revision {current!r} but is missing application "
            f"tables: {', '.join(drift.missing_tables)}. Refusing to upgrade an "
            "inconsistent database; restore it from backup or rebuild it."
        )
    if not drift.is_complete:
        raise SchemaManagementError(
            f"Database records revision {current!r} but does not match the schema "
            f"expected at that revision: {drift.describe()}. Refusing to upgrade an "
            "inconsistent database; restore it from backup or rebuild it."
        )

    # Secondary confirmation: run the pending migrations on an isolated copy and
    # verify the resulting head schema. A failure here leaves the live database
    # and its revision untouched.
    _validate_upgrade_against_trial(engine)

    # SQLite DDL is not transactional, so a live failure can leave a partially
    # migrated file. Take a verified, consistent backup first and restore it if
    # the live upgrade raises. (Trial validation above prevents most failures,
    # but it cannot rule out environment-specific errors on the real file.)
    backup_path = _create_verified_backup(engine, current)

    try:
        command.upgrade(alembic_config(), "head")
    except Exception as exc:  # noqa: BLE001 - recover, then surface the failure
        engine.dispose()
        recovery = _recover_after_failed_upgrade(engine, backup_path, current)
        raise SchemaManagementError(
            "Live migration failed after the pre-upgrade trial "
            f"({type(exc).__name__}: {exc}). {recovery}"
        ) from exc
    finally:
        # Reconnect after the migration so verification observes the new schema.
        engine.dispose()

    # Post-migration verification is mandatory. A success message is printed only
    # after both the schema and the applicable data invariants pass.
    drift = verify_schema_matches_metadata(engine)
    assert_migration_data_invariants(engine)
    upgraded = current_revision(engine)
    if upgraded != head:
        raise SchemaManagementError(
            f"Migration finished but the recorded revision is {upgraded!r}, "
            f"not {head!r}."
        )
    if backup_path is not None:
        print(f"pre-upgrade backup retained at {backup_path}")
    print(
        f"upgraded to revision {upgraded} after comprehensive verification "
        f"({drift.describe()})"
    )
    return 0


def _stamp_head() -> int:
    initialize_database(engine)
    previous, head = stamp_head_after_verification(engine)
    print(f"stamped {previous or '<none>'} -> {head} after comprehensive verification")
    return 0


def _bootstrap(adopt_existing: bool = False) -> int:
    initialize_database(engine)
    current = current_revision(engine)
    empty = database_is_empty(engine)

    if adopt_existing:
        if empty:
            raise SchemaManagementError(
                "Database is genuinely empty; run `bootstrap` without "
                "`--adopt-existing` to create the baseline schema."
            )
        if current is not None:
            raise SchemaManagementError(
                f"Database already records revision {current!r}; use `upgrade` "
                "for a database behind head, or `stamp-head` only when the schema "
                "is already complete. Adoption is for unstamped databases."
            )

        # Inspect and verify before writing anything. Adoption never repairs an
        # existing schema and never bypasses verification.
        drift = verify_schema_matches_metadata(engine)
        assert_migration_data_invariants(engine)
        print(f"existing schema verified ({drift.describe()})")

        previous, head = stamp_head_after_verification(engine)
        print(f"adopted existing schema and stamped {previous or '<none>'} -> {head}")
        return 0

    if current is not None:
        raise SchemaManagementError(
            f"Database already records revision {current!r}; use `upgrade` instead "
            "of `bootstrap`."
        )
    if not empty:
        objects = ", ".join(existing_schema_objects(engine)) or "<unknown>"
        raise SchemaManagementError(
            "Database is not empty; refusing to run baseline DDL. Found tables: "
            f"{objects}. Use `bootstrap --adopt-existing` only after confirming the "
            "existing schema is complete and trusted, or restore/empty the database "
            "first. Baseline bootstrap is for genuinely empty databases only."
        )

    print("creating baseline schema with Alembic revision 0001_baseline ...")
    try:
        command.upgrade(alembic_config(), "0001_baseline")
    except Exception:
        print(_recovery_guidance("Baseline creation"), file=sys.stderr)
        raise
    engine.dispose()

    try:
        drift = verify_schema_matches_metadata(engine)
        assert_migration_data_invariants(engine)
    except Exception:
        print(_recovery_guidance("Post-baseline verification"), file=sys.stderr)
        raise
    print(f"baseline schema verified ({drift.describe()})")

    # Bootstrap has just applied 0001_baseline from the current metadata, so the
    # live schema is already current. This dedicated path is the only place that
    # may advance the recorded baseline revision without replaying historical DDL.
    previous, head = stamp_head_after_bootstrap_verification(engine)
    print(f"stamped {previous or '<none>'} -> {head}")
    return 0


_COMMANDS = {
    "status": _status,
    "verify": _verify,
    "upgrade": _upgrade,
    "stamp-head": _stamp_head,
    "bootstrap": _bootstrap,
}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Explicit Alembic schema management for ANVAYA NOVA."
    )
    parser.add_argument("command", choices=sorted(_COMMANDS))
    parser.add_argument(
        "--adopt-existing",
        action="store_true",
        help=(
            "With bootstrap: explicitly adopt a pre-existing, complete schema that "
            "has no Alembic revision. The schema and data are verified first; "
            "nothing is repaired or bypassed."
        ),
    )
    args = parser.parse_args(argv)

    if args.adopt_existing and args.command != "bootstrap":
        parser.error("--adopt-existing is only valid with the bootstrap command")

    try:
        if args.command == "bootstrap":
            return _bootstrap(adopt_existing=args.adopt_existing)
        return _COMMANDS[args.command]()
    except SchemaManagementError as exc:
        print(f"schema error: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:  # noqa: BLE001 - CLI boundary; never swallow failures
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
