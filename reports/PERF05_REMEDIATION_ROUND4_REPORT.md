# PERF-05 Round 4 — Remediation Report

**Project:** ANVAYA NOVA — `C:\Users\Dell\New project folder`
**Branch:** `phase5-development`
**HEAD:** `e4c602b9c7f926e5c10f6426e0a3281d5ff7f2c3` (unchanged)
**Protected tag:** `phase4-acceptance-checkpoint` → annotated object `0dc5ef0c02cb930392bdda9246ae8f7b57e9d2b0` (unchanged)
**Date:** 2026-12-08
**Scope:** Round 4 remediation of the Round-3 independent review findings **F-01**, **F-02**, **F-03**, **F-04** and the associated safety gaps.
**Posture:** No commit, no push, no tag change, no staging, no reset/clean/checkout/switch, and no write to the development database. All destructive probes ran on isolated temporary byte-copies.

> This report describes a remediation. It is **not** a PERF-05 acceptance statement and does not claim acceptance. Independent review against real databases is still required.

---

## 1. Executive Summary

Round 3 accepted the earlier fixes but found that the central promise of PERF-05 — that a **real, migration-built database** can be upgraded reliably — did not hold. Its baseline evidence was:

- the real development database (`0018`, built by the historical chain) was **refused** by `manage_db upgrade`;
- a realistic `0017` derived from it was refused;
- the edited `0010` migration could not execute because it created the same index twice;
- historical downgrades failed once the historical migrations had been edited;
- a live upgrade failure after a successful trial could still leave partial DDL, and a URI-style SQLite URL silently skipped the trial/backup.

Round 4 addresses each of these without rewriting any already-applied historical migration:

| Finding | Round-4 disposition |
|---|---|
| **F-01** real migration compatibility | **Fixed** with a new forward-only reconciliation migration `0020_reconcile_schema_history`; real `0016`/`0017`/`0018` databases and a byte-copy of the development database now upgrade to `0020` with all rows and stable-column digests preserved. |
| **F-02** `0010` duplicate index | **Fixed**: `0010` is back at Git HEAD (the applied shape) and creates exactly three unique indexes. |
| **F-03** historical downgrade safety | **Fixed**: historical migrations are back at Git HEAD; `0016 ↔ 0017` downgrade works again; `0020` refuses downgrade deliberately (forward-only) and leaves the revision unchanged. |
| **F-04** backup/restore on live failure | **Implemented and tested**: a verified SQLite snapshot is taken before the live upgrade and restored automatically if the live migration raises; corrupt backups, locked live files and partial DDL are handled explicitly. |
| Safety gap: dynamic SQL | **Fixed**: `*.execute(...)` in pending migrations fails closed for non-DML/unresolvable SQL. |
| Safety gap: FK parsing | **Fixed**: positional, keyword and inline `sa.ForeignKey` forms are parsed. |
| Safety gap: SQLite URI | **Fixed**: `file:` URIs are resolved; in-memory/unsupported/missing targets are rejected explicitly instead of skipping. |
| Safety gap: read-only WAL inspection | **Fixed**: sidecars are staged and checkpointed in a temp dir; the live directory is never opened by SQLite during inspection. |
| Safety gap: invalid legacy family-ID fallback | **Fixed**: `_family_for_refresh` never fabricates a `legacy-<uid>` identity; invalid/ mismatched IDs are rejected and not "repaired". |

**Verification (summary):**

- Full backend suite: **610 passed, 1 skipped, 0 failed** (`463.09s`).
- Schema + refresh-token family suites in full-suite order: **113 passed**.
- SQLite concurrency module: **33 passed**.
- Multiprocess WAL-init probe: **96/96 worker initializations succeeded** across 32 rounds.
- Genuine databases: real `0010` backup forwarded to `0016`/`0017`/`0018` and upgraded to `0020` (`rc=0`, data preserved); real `0002`→`0010` yields exactly 3 unique indexes; development-database byte-copy `0018`→`0020` (`rc=0`, data preserved).
- Development database SHA-256 unchanged: `65803191b118da098b917a9996f151f0cef81d510601430d7d516b507b337370`.

One **pre-existing, out-of-scope** intermittent failure exists in the untracked `backend/app/database/engine.py` WAL-init lock (it predates Round 4 and was not modified). It did not recur in the final full run and is documented in §10.3.

---

## 2. Git and Database Safety Verification

Verified after all implementation, tests and probes:

| Check | Observed | Expected | Result |
|---|---|---|---|
| Branch | `phase5-development` | `phase5-development` | ✅ |
| HEAD | `e4c602b9c7f926e5c10f6426e0a3281d5ff7f2c3` | unchanged | ✅ |
| Protected tag object | `0dc5ef0c02cb930392bdda9246ae8f7b57e9d2b0` | unchanged | ✅ |
| Staged files | `0` | `0` | ✅ |
| `git diff --check` | exit `0` | exit `0` | ✅ |
| `0010`, `0015`, `0016`, `0017` diff vs HEAD | empty | empty | ✅ |
| Development DB revision (read from a copy) | `0018_market_ingestion_enhancements` | unchanged | ✅ |
| Development DB size | `2846720` | unchanged | ✅ |
| Development DB mtime (UTC) | `2026-11-27T06:19:11.7224928Z` | unchanged | ✅ |
| Development DB SHA-256 | `65803191b118da098b917a9996f151f0cef81d510601430d7d516b507b337370` | unchanged | ✅ |
| SQLite sidecars beside development DB | `0` | none | ✅ |
| Development DB journal mode (copy) | `delete` | non-WAL | ✅ |

The development database was never opened by SQLite. Its revision was read from a **byte-copy** in `%TEMP%`, and every upgrade probe used a temporary copy. Hash and mtime are identical before and after the work.

No commit, push, staging, tag change, reset/clean/checkout, or branch switch was performed. The protected `phase4-acceptance-checkpoint` tag was not touched.

**Untracked/mostly-untracked working files touched in Round 4** (state as observed):

```
 M backend/README.md
 M backend/app/database/domain/agriculture.py
 M backend/app/services/auth_service.py
?? backend/alembic/versions/0019_refresh_token_family.py   (from an earlier round)
?? backend/alembic/versions/0020_reconcile_schema_history.py (new in Round 4)
?? backend/app/database/schema.py            (earlier-phase file, edited in Round 4)
?? backend/scripts/manage_db.py              (earlier-phase file, edited in Round 4)
?? backend/tests/test_refresh_token_family.py (earlier-phase file, edited in Round 4)
?? backend/tests/test_schema_management.py    (earlier-phase file, edited in Round 4)
```

Because several of these files were created in earlier phases and are not yet tracked, `git diff --stat HEAD` under-reports Round 4: it only shows the three tracked files (README, `agriculture.py`, `auth_service.py`). The diff for `auth_service.py` and `README.md` is cumulative across rounds, not solely Round 4.

---

## 3. F-01 — Real Migration Compatibility

### 3.1 Root cause

Historical migrations created tables with a physical shape that never matched the current ORM metadata:

- `delivery_acknowledgements` was created by `0010` **without** `updated_at`, although `TimestampMixin` requires it and the ORM declares it `NOT NULL`.
- `produce_listings.unit` was added as **nullable** and later tightened to `NOT NULL` in the model, but no migration enforced it.
- Several `index=True` columns acquired ad-hoc index names (e.g. `ix_provenance_entity_type`) while the metadata canonical name is `ix_<table>_<column>`; the canonical indexes were never created.
- `farmer_storage_records.crop_id` was declared in metadata without the `ON DELETE CASCADE` that the deployed `0016` migration and the real database actually use.

Round 3 nevertheless tried to fix this by editing the **historical** migrations (`0010`, `0015`, `0016`, `0017`). That approach cannot help a database that has **already applied** those revisions: its recorded revision is unchanged, so the edit is never re-run, and the drift persists. It also broke execution and downgrade of those migrations.

### 3.2 Remediation strategy

1. **Restore every historical migration to Git HEAD** (its applied shape). This was done by writing the HEAD contents back; **no `git checkout`/`reset`/`switch` was used**. `git diff HEAD` for `0010`, `0015`, `0016`, `0017` is empty.
2. **Add a new forward-only migration**, `0020_reconcile_schema_history` (`down_revision = 0019_refresh_token_family`), that brings an already-migrated database to the metadata shape:
   - adds `delivery_acknowledgements.updated_at` if absent, then backfills it from `created_at` and tightens it to `NOT NULL`;
   - backfills `produce_listings.unit = 'kg'` where null and tightens it to `NOT NULL` (with its existing `kg` server default);
   - creates the missing canonical `ix_<table>_<column>` indexes.
3. **Never rewrite an already-applied object.** `0020` only *adds* what is missing and never drops or renames the older ad-hoc indexes (they are redundant but harmless; dropping them adds destructive risk for no verification benefit).
4. **Guarded and idempotent.** Every block checks table/column/index existence first, so a fresh bootstrap schema or a second run is unaffected.
5. **Correct the incorrect metadata** for `farmer_storage_records.crop_id`: the FK is declared `ondelete="CASCADE"` to match the deployed `0016` and the real database, avoiding a table rebuild.

The pre-upgrade verifier is unchanged in strength: genuinely missing tables/columns/indexes still refuse the upgrade. `0020`'s table-existence guards only make the migration safe on minimal isolated-test databases; they are **not** a way to bypass integrity checks, because pre-upgrade verification runs first and rejects real missing tables.

### 3.3 Why this is safe for both database populations

- **Fresh installs** are built from metadata and already match head; `0020` is a no-op (all guards see the objects present).
- **Databases built by the historical chain** receive exactly the missing objects, in place, without altering recorded history.
- **Already-reconciled databases** are unchanged on a repeat upgrade.

---

## 4. Compatibility Results — Genuine Databases

All probes used temporary copies. `backend/anvaya_nova.db` was only hashed and copied, never opened by SQLite.

### 4.1 Real backup forwarded through the historical chain, then upgraded

Source: repository backup `backend/backups/anvaya_nova_pre_phase3225_20261117_204401.db` (real revision `0010_delivery_acknowledgements`). Each copy was advanced with the **real Alembic chain** to the target revision, then upgraded with the **real CLI** `python -m backend.scripts.manage_db upgrade`.

| Built revision | Build reached target | `manage_db upgrade` rc | Final revision | Row counts preserved | Stable-column digests preserved |
|---|---:|---:|---|---:|---:|
| `0016_farmer_storage_records` | True | 0 | `0020_reconcile_schema_history` | True | True |
| `0017_provenance_metadata` | True | 0 | `0020_reconcile_schema_history` | True | True |
| `0018_market_ingestion_enhancements` | True | 0 | `0020_reconcile_schema_history` | True | True |

Representative preserved counts (identical before/after): `audit_logs=67`, `buyer_offers=3`, `buyer_profiles=1`, `crops=11`, `farmer_crops=2`, `farmer_profiles=2`, `grading_standards=3`, `industries=1`, `market_records=50`, `procurement_requests=4`, `produce_listings=1`, `refresh_tokens=55`, `system_settings=4`, `users=4`.

### 4.2 Real backup `0002 → 0010` (F-02)

Source: repository backup `backend/backups/pre_321b.db` (real revision `0002_listing_phase321`), advanced with the real chain to `0010_delivery_acknowledgements`:

- `build_rc=0`, final revision `0010_delivery_acknowledgements`
- `delivery_acknowledgements` index count: **3**, unique: **3**

### 4.3 Real development-database byte-copy (`0018` drift → `0020`)

| Field | Value |
|---|---|
| Copy revision before | `0018_market_ingestion_enhancements` |
| Copy revision after | `0020_reconcile_schema_history` |
| `manage_db upgrade` exit | `0` |
| Row counts preserved | True |
| Stable-column digests preserved | True |
| Development DB SHA unchanged | True |

This is precisely the case Round 3 reported as refused. It now succeeds with all data intact.

### 4.4 Evidence location

Full textual evidence (41 lines): `C:\Users\Dell\AppData\Local\Temp\perf05_r4_evidence_n41txe9m\genuine_evidence.txt`

---

## 5. F-02 — `0010` Duplicate Index

**Root cause:** the Round-3-edited `0010` combined `index=True` on the column with an explicit `op.create_index` for the same index, so applying it raised `index ix_delivery_acknowledgements_delivery_id already exists`.

**Remediation:** `0010` was restored to Git HEAD (its applied shape). It now creates exactly three indexes on `delivery_acknowledgements`, each once.

**Verification:**

- New regression `test_migration_0010_creates_each_index_once` applies `0010` to a minimal `0009` database and asserts the exact three index names and that no index name repeats.
- Genuine `0002 → 0010` probe (real backup) yields `index_count=3 unique_count=3`.

---

## 6. F-03 — Historical Downgrade Safety

**Root causes in Round 3:** editing `0016`/`0017` made their downgrades reference indexes that never existed in the applied shape (`no such index: ix_provenance_metadata_created_at`), so an already-applied database could no longer be downgraded.

**Remediation:**

- Historical `0015`/`0016`/`0017` are back at Git HEAD, so their upgrade/downgrade pair is internally consistent again.
- `0020` is intentionally **forward-only**. `downgrade()` raises before any destructive work:

  > `0020_reconcile_schema_history is forward-only. Reverting it would reintroduce the schema drift it removes and SQLite cannot safely rebuild these tables back to their historical shape. Restore the verified pre-upgrade backup instead.`

  This is deliberate: reverting the physical reconciliation would reintroduce the drift, and SQLite's table-rebuild semantics make a faithful reverse transformation unsafe.

**Verification:**

- `test_historical_0016_to_0017_downgrade_preserves_rows`: builds a genuine `0016`, upgrades to `0017`, downgrades to `0016`, drops `provenance_metadata`, keeps `users` rows, and confirms revision `0016`.
- `test_0020_downgrade_refuses_and_keeps_head_revision`: on a head database, `alembic downgrade 0019` raises `RuntimeError("forward-only")`, the revision stays `0020`, the user row survives, and `sqlite_master` objects are unchanged.
- The refresh-token migration test is pinned to upgrade/downgrade `0019_refresh_token_family` (the migration it exercises), rather than `head`, because `0020` is deliberately non-reversible.

**Recovery model:** to move a reconciled database "back", restore the verified pre-upgrade backup produced by `manage_db upgrade` (path printed on success; also used by automatic recovery), not `alembic downgrade`.

---

## 7. F-04 — Backup / Restore on Live Upgrade Failure

**What was implemented in `backend/scripts/manage_db.py`:**

1. **Verified pre-upgrade snapshot.** After the isolated trial passes, `_create_verified_backup(engine, current)` produces a consistent snapshot via the SQLite backup API and verifies `PRAGMA integrity_check = ok` and the recorded revision.
2. **Automatic restore on live failure.** If `command.upgrade(...)` raises, the engine is disposed, `_recover_after_failed_upgrade(...)` restores the verified snapshot (atomic `os.replace` after proving no other process holds the live file), re-verifies it, and the original failure is surfaced as a `SchemaManagementError` that names the recovery outcome and the preserved backup path.
3. **Corrupt/truncated backup refusal.** `_verify_sqlite_backup` catches `sqlite3.DatabaseError` and raises `SchemaManagementError("... is not a readable SQLite database ...")`; it never treats an unreadable file as a recovery point.
4. **Locked-live-file refusal.** `_assert_sqlite_not_locked` takes `BEGIN EXCLUSIVE` with a short timeout; if another process holds the database it refuses to overwrite and instructs the operator to stop the app and restore manually.
5. **Retained backup on success.** The verified snapshot path is printed after a successful upgrade.
6. **No silent skip.** PostgreSQL (and any non-SQLite backend) returns `None` and the message explains that automatic backup/restore applies to SQLite only; operators must back up separately. Memory/unsupported SQLite targets are rejected explicitly rather than skipped (see §8.3).

**Verification:**

- `test_live_upgrade_failure_restores_verified_backup` monkeypatches the *live* `command.upgrade` to create a `partial_marker` table and then raise. It asserts the error mentions restoration from the verified backup and the injected failure, that `partial_marker` is gone, that a user row survives, that `integrity_check=ok`, and that the revision is back at `0019`.
- `test_restore_replaces_partial_ddl_and_preserves_data` proves a partial-DDL marker is removed and data preserved.
- `test_recovery_refuses_locked_live_database` proves a held `BEGIN EXCLUSIVE` causes a `locked` refusal and the live DB is not replaced.
- `test_corrupted_backup_is_rejected` proves a non-SQLite file raises `not a readable SQLite database`.
- `test_verified_backup_records_expected_revision` proves revision mismatch is refused and the matching revision passes.

---

## 8. Safety Gaps Addressed

### 8.1 Fail-closed dynamic SQL parsing

`_collect_pending_operations` now inspects every `*.execute(...)` call:

- no argument → refuse;
- SQL that is **not** provably data-only (`SELECT`/`INSERT`/`UPDATE`/`DELETE`/`REPLACE`/`WITH`) → refuse with a `non-DML` error;
- SQL that cannot be resolved statically (f-strings, dynamic names) → refuse.

Previously such calls were silently ignored, so a pending migration could hide a `CREATE`/`DROP`/`ALTER`/`PRAGMA` and the pre-upgrade verifier would not suppress (or account for) it.

Tests: `test_pending_parser_fails_closed_on_ddl_in_execute`, `test_pending_parser_fails_closed_on_unresolvable_execute`, `test_pending_parser_accepts_provably_safe_dml_execute`.

### 8.2 Positional / keyword / inline batch foreign keys

`_batch_foreign_key_description` resolves Alembic's batch signature in both forms:

- positional `(constraint_name, referent_table, local_cols, remote_cols, ...)`;
- keyword form where `constraint_name=` is supplied and positional args shift by one.

Inline `sa.ForeignKey(...)` inside `op.add_column(...)` / `batch_op.add_column(...)` is parsed into the same canonical "missing foreign key" description.

Tests: `test_pending_parser_detects_inline_foreign_key_on_add_column`, `test_pending_parser_detects_positional_batch_foreign_key`, `test_pending_parser_detects_keyword_batch_foreign_key`.

### 8.3 SQLite URI configuration

`_sqlite_uri_database_path` / `_sqlite_database_path`:

- resolve `file:` URIs (including `?uri=true&mode=ro`) to a real filesystem path;
- strip any query portion from the path;
- **reject** in-memory URIs (`file::memory:`, empty target) explicitly;
- **reject** a file that cannot be located on disk.

Previously a URI-style URL silently skipped trial validation and backup — a fail-open gap.

Tests: `test_sqlite_uri_database_path_resolves_and_rejects_memory`, `test_sqlite_database_path_rejects_in_memory_and_missing_files`, `test_sqlite_database_path_resolves_file_uri_engine`.

### 8.4 Read-only WAL inspection

`_copy_sqlite_database`:

- for a quiescent rollback-journal database, reads with `mode=ro&immutable=1` (no locks, no sidecars created beside the live file);
- when a `-wal` or hot `-journal` exists, copies the main file *and* the sidecar into a temporary staging directory, checkpoints the WAL there (`journal_mode=DELETE`, `wal_checkpoint(TRUNCATE)`), integrity-checks it, and only then copies the staged single-file snapshot out.

The live directory is never opened by SQLite during inspection, so read-only probing cannot create sidecars or corrupt the original; a torn snapshot is refused by the integrity check.

Test: `test_copy_sqlite_database_includes_committed_wal_writes` (committed WAL writes survive; result is a single `delete`-journal file with `integrity_check=ok`).

### 8.5 Invalid legacy family-ID fallback

`auth_service._family_for_refresh` previously fabricated `legacy-<uid>` for some rows. It now:

- validates the stored value with `is_valid_family_id(stored, record.user_id)` (accepts only `fam_<32 hex>` and `legacy-<owner uid>-<32 hex>`);
- returns `None` for missing, malformed, non-canonical or wrong-owner values;
- allows a missing `fam` claim **only** for a genuine `legacy-` backfilled family;
- never repairs or fabricates an identity, so a corrupt row cannot later fail the `0019` data invariant.

Startup's `0019` data-invariant check is unchanged and still rejects invalid family rows.

Tests: `test_legacy_family_naming_another_user_is_rejected_not_repaired`, `test_malformed_legacy_family_is_rejected_not_repaired` (both assert 401 `refresh_family_mismatch`, the stored value is unchanged, and `revoked_at` stays null).

---

## 9. Files Changed (Round 4)

| File | Nature | Round-4 change |
|---|---|---|
| `backend/alembic/versions/0020_reconcile_schema_history.py` | **new** | Forward-only reconciliation of `updated_at`, `unit` nullability and canonical indexes; guarded/idempotent; downgrade refuses. |
| `backend/app/database/schema.py` | edited (untracked file) | Fail-closed `execute(...)` parsing; positional/keyword batch FK; inline FK; comment correction. |
| `backend/scripts/manage_db.py` | edited (untracked file) | Verified pre-upgrade backup + automatic restore; URI path resolution/rejection; WAL-safe staging; corrupted-backup rejection; locked-file refusal. |
| `backend/app/services/auth_service.py` | edited (tracked) | `_family_for_refresh` validates and never fabricates; removed `legacy-<uid>` fallback. |
| `backend/app/database/domain/agriculture.py` | edited (tracked) | `FarmerStorageRecord.crop_id` FK `ondelete="CASCADE"` to match deployed `0016`. |
| `backend/alembic/versions/0010/0015/0016/0017` | **restored to HEAD** | No diff vs HEAD; applied shape reinstated. |
| `backend/tests/test_schema_management.py` | edited (untracked file) | New Round-4 section: 19 tests (parser, URI/WAL, `0010`, realistic `0018`, downgrade, backup/restore). |
| `backend/tests/test_refresh_token_family.py` | edited (untracked file) | Pinned migration test to `0019`; added wrong-owner and malformed-family tests with shared-DB cleanup. |
| `backend/README.md` | edited (tracked) | Documents automatic backup/restore, WAL staging, URI limits, `0020` behavior and downgrade refusal, `0003`–`0020`. |

Note: `schema.py`, `manage_db.py` and both test modules were created in earlier phases and remain untracked, so their Round-4 edits do not appear in `git diff HEAD`. `auth_service.py`/`README.md` diffs vs HEAD are cumulative across rounds.

---

## 10. Test Results

### 10.1 Full backend suite

Command (repository root, isolated SQLite URL, no bytecode):

```
python -m pytest backend/tests -q --no-header -p no:cacheprovider -rf
```

| Run | Result |
|---|---|
| Run 1 (before the pollution fix) | `2 failed, 608 passed, 1 skipped` |
| Run 2 (after the pollution fix) | **`610 passed, 1 skipped, 3 warnings`** in `463.09s (0:07:43)` |

Run 1 exposed an **order-dependent test-pollution defect introduced by Round 4's own new tests**: two new refresh-token tests committed deliberately-invalid `refresh_tokens.family_id` rows into the **session-scoped** shared test database. Because `test_refresh_token_family.py` runs before `test_schema_management.py`, `init_db(engine=temp_engine, ...)` in two startup tests then (correctly) failed the `0019` family invariant:

```
Migration-specific data validation failed ... 0019_refresh_token_family:
refresh_tokens.family_id has 2 row(s) without a valid family identifier ...
example ids: 480, 482
```

Fix: the two tests now purge their invalid row in a `finally` block (`db.rollback(); ...delete(); db.commit()`), so the shared database is left invariant-clean. This is a **test hygiene fix**, not a weakening of the invariant — the invariant still rejects such rows. After the fix, the full suite is clean.

The single skip is the pre-existing Windows-only skip in `test_config_security.py` (`POSIX permission bits are not applicable here`).

### 10.2 Focused suites

| Suite | Result |
|---|---|
| `test_refresh_token_family.py` + `test_schema_management.py` (full-suite order) | **113 passed** (`253.40s`) |
| `test_sqlite_concurrency.py` (whole module) | **33 passed** (`15.51s`) |

### 10.3 Multiprocess WAL-init probe (out-of-scope flake)

The suite's `test_multiprocess_first_initialization` (in untracked `backend/tests/test_sqlite_concurrency.py`) intermittently reports one spawned worker failing with `PermissionError: [Errno 13] Permission denied`. Round 3/4 did **not** modify `backend/app/database/engine.py` (untracked, mtime `2026-12-03`, predates Round 4) or the test.

Investigation for this report:

- An isolated probe that spawns four workers exactly like the test ran **32 rounds / 96 worker initializations** with `0` failures, using (a) a fresh temp dir, (b) `C:\WINDOWS\Temp`, and (c) the default user temp dir that holds **1453** accumulated `anvaya-sqlite-wal-init-*.lock` files. All passed.
- The whole concurrency module passed `33/33` on its own.
- The failure therefore appears to be a **rare race in the cross-process lock path** (the lock file is opened, a one-byte write races with `msvcrt.locking`/byte-range locking on Windows), not stale lock files and not a Round-4 change. The 1453 accumulated lock files are a symptom of many test runs, not the cause.
- The final full-suite run did **not** hit it.

This item is recorded as **out of scope / pre-existing**, not fixed. Fixing it would require changing the untracked WAL-init engine, which is outside the PERF-05 migration scope and would add unrelated risk.

### 10.4 New regression tests (Round 4)

`backend/tests/test_schema_management.py` (section 19):

- `test_pending_parser_fails_closed_on_ddl_in_execute`
- `test_pending_parser_fails_closed_on_unresolvable_execute`
- `test_pending_parser_accepts_provably_safe_dml_execute`
- `test_pending_parser_detects_inline_foreign_key_on_add_column`
- `test_pending_parser_detects_positional_batch_foreign_key`
- `test_pending_parser_detects_keyword_batch_foreign_key`
- `test_sqlite_uri_database_path_resolves_and_rejects_memory`
- `test_sqlite_database_path_rejects_in_memory_and_missing_files`
- `test_sqlite_database_path_resolves_file_uri_engine`
- `test_migration_0010_creates_each_index_once`
- `test_realistic_0018_drift_upgrades_and_preserves_rows`
- `test_historical_0016_to_0017_downgrade_preserves_rows`
- `test_0020_downgrade_refuses_and_keeps_head_revision`
- `test_copy_sqlite_database_includes_committed_wal_writes`
- `test_verified_backup_records_expected_revision`
- `test_corrupted_backup_is_rejected`
- `test_restore_replaces_partial_ddl_and_preserves_data`
- `test_recovery_refuses_locked_live_database`
- `test_live_upgrade_failure_restores_verified_backup`

`backend/tests/test_refresh_token_family.py`:

- `test_legacy_family_naming_another_user_is_rejected_not_repaired`
- `test_malformed_legacy_family_is_rejected_not_repaired`
- migration test pinned to `0019_refresh_token_family` (since `0020` is forward-only)

---

## 11. Data Preservation

Genuine-database evidence shows preserved row counts **and** stable-column digests before/after upgrade for:

- real `0016`, `0017`, `0018` built from the real `0010` backup → `0020`;
- real `0018` development-database byte-copy → `0020`.

The realistic `0018` regression test additionally proves the two backfills preserve values:

- an existing `delivery_acknowledgements` row keeps `received_kg` and gains `updated_at = created_at`;
- an existing `produce_listings` row with `unit = NULL` becomes `unit = 'kg'`.

No row was dropped, renumbered or rewritten by `0020`.

---

## 12. Recovery Evidence

- Injected live failure → automatic restore: `partial_marker` removed, user row intact, `integrity_check=ok`, revision back at `0019`, message names restoration from the verified backup and the injected failure.
- Partial-DDL restore: marker removed, data preserved.
- Locked live database: restore refused with `locked`; live file untouched and still at head.
- Corrupt backup: refused with `not a readable SQLite database`.
- WAL snapshot: committed WAL write captured; snapshot is a single `delete`-journal file with `integrity_check=ok`.
- Verified-backup revision check: mismatched revision refused; matching revision accepted.

---

## 13. Limitations, Not Tested, Deferred

### Not tested

- **PostgreSQL** upgrade path end-to-end. Automatic pre-upgrade backup/restore is SQLite-only; PostgreSQL relies on the operator's own backup. The fail-closed pre-check and post-verification logic is backend-agnostic, but the automatic restore was not exercised on PostgreSQL.
- **Concurrent real writes during a live upgrade.** Trial validation and the locked-file restore check cover the single-writer/controlled-deployment case; a live upgrade while other application processes actively write is not supported and is explicitly guarded (restore refuses if the file is locked).
- **A broad matrix of arbitrary historical drift.** `0020` reconciles the *known* drift from the historical chain; other, unknown drift still fails closed at pre-upgrade verification (by design).
- **The multiprocess WAL-init race** in §10.3 was not reproduced deterministically, so no fix was attempted.

### Deferred

- **`0020` reversibility.** Deliberately deferred/refused; recovery is via verified backup.
- **Cleaning up the 1453 accumulated `anvaya-sqlite-wal-init-*.lock` files** in the user temp directory. They are inert (1 byte each) and unrelated to the failure; deleting user temp files is not part of this remediation.
- **Fixing the pre-existing WAL-init lock race.** Out of PERF-05 scope; would touch untracked `engine.py`.

### Blocked

- None.

---

## 14. Risks

1. **`0020` performs physical DDL on real data.** It is guarded and backfills before tightening nullability, and it is trialled on a copy first, but on SQLite DDL is not transactional. Mitigation: verified pre-upgrade backup + automatic restore (F-04).
2. **Forward-only `0020`.** Reverting requires restoring the pre-upgrade backup, not `alembic downgrade`. Operators expecting reversible migrations must be told this explicitly (README documents it).
3. **Redundant ad-hoc indexes are retained**, so a reconciled database can carry both `ix_provenance_entity_type` and `ix_provenance_metadata_entity_type`. This is harmless for correctness and verification; it is not cleaned up to avoid destructive risk.
4. **Test-order sensitivity of the shared session database.** Round 4's pollution defect was fixed at the source, but the fixture design (one session-scoped DB, tests that `commit`) remains a latent footgun for future tests that persist deliberately-invalid data. This is a test-infrastructure observation, not a production risk.
5. **Pre-existing WAL-init race** can make the multiprocess test flaky on Windows. It is unrelated to migrations and did not recur in the final run.

---

## 15. Status Matrix

| Item | Implemented | Tested | Notes |
|---|---:|---:|---|
| F-01 real-DB upgrade via `0020` | ✅ | ✅ | Real `0016`/`0017`/`0018` + dev copy → `0020`, data preserved |
| Historical migrations restored to HEAD | ✅ | ✅ | `git diff HEAD` empty for `0010/0015/0016/0017` |
| F-02 `0010` single index creation | ✅ | ✅ | Regression test + real `0002→0010` (3 unique) |
| F-03 historical downgrade | ✅ | ✅ | `0016↔0017` works; `0020` refuses by design |
| F-04 verified backup + auto restore | ✅ | ✅ | Injected failure restores; corrupt/locked refused |
| Fail-closed `execute` parsing | ✅ | ✅ | DDL/dynamic → refuse; data-only → allow |
| Positional/keyword/inline batch FK | ✅ | ✅ | Three dedicated tests |
| SQLite URI resolution/rejection | ✅ | ✅ | In-memory/missing refused |
| WAL-safe read-only snapshot | ✅ | ✅ | Committed WAL captured; no live sidecars |
| Family-ID validation (no fabrication) | ✅ | ✅ | Wrong-owner/malformed rejected |
| Corrected `crop_id` FK metadata | ✅ | ✅ | Matches deployed `0016`; no rebuild |
| PostgreSQL automatic backup/restore | ❌ | ❌ | **Deferred** (operator backup) |
| `0020` downgrade | ❌ (refused) | ✅ | **Deferred by design**; restore backup |
| Multiprocess WAL-init race | ❌ | ⚠️ flaky | **Deferred/out of scope**; pre-existing |
| PERF-05 acceptance | — | — | **Not claimed**; independent review required |

---

## 16. Review Instructions

1. **Confirm Git safety:** branch `phase5-development`, HEAD `e4c602b9c7f926e5c10f6426e0a3281d5ff7f2c3`, tag object `0dc5ef0c02cb930392bdda9246ae8f7b57e9d2b0`, `0` staged, `git diff --check` exit `0`, and `git diff HEAD -- 0010/0015/0016/0017` empty.
2. **Confirm the development DB is untouched:** size `2846720`, mtime `2026-11-27T06:19:11.7224928Z`, SHA-256 `65803191b118da098b917a9996f151f0cef81d510601430d7d516b507b337370`, no sidecars; revision `0018` read from a copy.
3. **Re-run the focused suites:** `pytest backend/tests/test_schema_management.py backend/tests/test_refresh_token_family.py` (expect 113 passed) and the full suite (`610 passed, 1 skipped` on this environment).
4. **Re-run the genuine-DB probe:** `python C:\Users\Dell\AppData\Local\Temp\opencode\perf05-round4\verify_genuine_dbs.py`; compare with `genuine_evidence.txt` (`build_reached_target=True`, `manage_upgrade_rc=0`, `final_revision=0020_reconcile_schema_history`, `row_counts_preserved=True`, `stable_column_digests_preserved=True`, `dev_sha_unchanged=True`).
5. **Independently attempt to break F-01:** take `backend/anvaya_nova.db`, copy it, and run `manage_db upgrade` against the copy (never the live file). Expected: `rc=0`, revision `0020`, data preserved, dev SHA unchanged.
6. **Attempt to break F-04:** simulate a live failure after a successful trial (as `test_live_upgrade_failure_restores_verified_backup` does) and confirm restore + preserved backup path; attempt restore under an exclusive lock and confirm refusal.
7. **Confirm `0020` refuses downgrade** and leaves the revision unchanged.
8. **Decide the residual items in §13** (PostgreSQL path, concurrent-write upgrade, WAL-init race) are acceptable deferrals for this round.

**Explicit non-claims:** this round does not assert PERF-05 acceptance, does not modify the protected tag, and does not provide automatic backup/restore for PostgreSQL.
