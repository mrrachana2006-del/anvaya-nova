# PERF-05 Remediation — Round 3 Report

## 1. Document Control and Scope

### 1.1 Purpose

This report documents remediation of the single blocking finding from the round-2
independent acceptance review:

> **F-01 (High)** — `manage_db upgrade` refuses a legitimate database whose
> recorded revision is behind head, because it validates that database against the
> schema expected at **head** instead of the schema expected at its **current**
> revision.

The goal is that a database legitimately at `0016`, `0017`, `0018` (or an older
revision whose migration chain can replay) validates against its own revision,
then migrates normally to head with full post-migration verification.

### 1.2 In scope

- Revision-aware pre-upgrade validation.
- Isolated trial application of pending migrations before the live database is
  modified.
- Migration/metadata reconciliation needed for a genuinely upgraded database to
  pass full head verification.
- Regression tests for the nine mandatory scenarios.
- Re-validation of the full backend suite and the SEC/PERF regression files.
- Safety audit of Git state, the development database, and protected migration
  `0002_listing_phase321.py`.

### 1.3 Explicitly out of scope

- Independent acceptance. This report does not perform or claim one.
- Migrating, repairing, stamping, or otherwise touching the development database.
- Changing the accepted Phase 1–4 / Phase 5 behavior beyond what F-01 requires.
- Rewriting migration `0002_listing_phase321.py` or the historical chain itself.
- Fixing the pre-existing `0011_settlements_phase3225` batch-DDL limitation for
  databases at `0010` or earlier (documented in §9).

### 1.4 Preserved baseline

- Branch: `phase5-development`
- HEAD: `e4c602b9c7f926e5c10f6426e0a3281d5ff7f2c3`
- Protected tag: `phase4-acceptance-checkpoint` (still present, unchanged)
- Development database: `backend/anvaya_nova.db` at
  `0018_market_ingestion_enhancements`, mtime
  `2026-11-27T11:49:11.722493+05:30` — unchanged
- `0002_listing_phase321.py` hash:
  `10ba32b1e64ca51855e7a2abb6713a94562c03c6` — unchanged
- All migration probing and testing used isolated temporary databases only.

## 2. Executive Summary

F-01 was reproduced and is remediated.

The old pre-upgrade check compared a behind-revision database against the complete
head SQLAlchemy metadata. That is wrong for a behind database: revisions `0010`,
`0015`, `0016` and `0017` create tables, and `0018`/`0019` add columns and
indexes. A database correctly stamped at `0016` therefore looked like it had
"missing tables" even though it was exactly what `0016` should be.

The fix has three parts:

1. **Revision-aware expected schema.** The pending migration scripts are parsed
   (AST, `upgrade()` bodies only) to derive the exact objects that pending
   migrations will create or redefine. Those objects are suppressed from the
   pre-upgrade drift result. Every other missing or altered object is still
   genuine drift and still refuses the upgrade.
2. **Isolated trial migration.** On SQLite, the pending migrations are replayed
   through normal Alembic on a read-only-sourced backup copy, then fully verified
   (head schema, data invariants, revision). A failure leaves the live database
   and its revision untouched.
3. **Migration/metadata reconciliation.** Four historical migrations were aligned
   with the model metadata so that a database which actually migrates through
   them passes full head verification (`0010`, `0015`, `0016`, `0017`).

Evidence: faithful `0016→0019`, `0017→0019`, `0018→0019` and `0015→0019`
upgrades all exit `0` and reach `0019_refresh_token_family`. Genuine drift,
missing existing tables, and unknown revisions are refused with the database and
revision unchanged. The full backend suite and targeted SEC/PERF regressions pass.
The round-2 reviewer's synthetic "0016" database — which is not actually a valid
`0016` state — is now safely refused by the trial without changing the live
database.

## 3. F-01 — Root Cause and Reproduction

### 3.1 Original behavior

`backend/scripts/manage_db.py::_upgrade` did, for any behind-head revision:

```python
drift = schema_drift(engine)          # full head metadata
if drift.missing_tables:
    raise SchemaManagementError("... missing application tables ...")
command.upgrade(alembic_config(), "head")
```

`schema_drift(engine)` always compares the live database against
`Base.metadata`, i.e. the head schema. A correct `0016` database is missing the
`provenance_metadata` table (`0017`), the `market_*` columns (`0018`), and
`refresh_tokens.family_id` plus its index (`0019`). Those are not defects; they
are pending migration work. The pre-check treated them as missing tables and
refused with:

> `Database records revision '0016_farmer_storage_records' but is missing
> application tables: provenance_metadata`

That is F-01.

### 3.2 Why replay-from-empty and downgrade shadows were not used

- **Forward replay from an empty database is not viable.** `alembic upgrade
  <target>` from empty fails at `0002_listing_phase321` with the pre-existing
  `CircularDependencyError`. This is the same historical batch-DDL limitation
  already documented for `bootstrap`.
- **Downgrade-from-head is not viable.** Running
  `alembic downgrade 0016_farmer_storage_records` on a metadata shadow fails at
  `no such index: ix_market_records_market`; the historical downgrade path does
  not match the metadata-built schema.

The historical chain therefore cannot be used to reconstruct the expected
`0016`/`0017`/`0018` schema. The expected objects must be derived from the
pending migration scripts themselves, which is what the implementation does.

### 3.3 The reviewer's synthetic database is not valid at `0016`

The round-2 review built a database from full head metadata, dropped only
`provenance_metadata`, and stamped it `0016`. That database already contains the
`0018` columns (`requested_records`, `retrieved_at`, …) and the `0019`
`family_id` column. It is not a legitimate `0016` state. Replaying `0018` on it
fails with `duplicate column name: requested_records`.

Round 3 handles this case safely rather than silently accepting or half-migrating
it: extra objects remain tolerated by the comprehensive verifier (unchanged
policy), so the pre-check passes, but the isolated trial detects that the pending
migrations cannot apply and refuses before the live database is touched. Direct
evidence is in §7.7.

## 4. Design

### 4.1 `PendingSchemaChanges` — expected objects from pending migrations

`backend/app/database/schema.py` now defines:

```python
@dataclass(frozen=True)
class PendingSchemaChanges:
    created_tables: frozenset[str]
    added_columns: Mapping[str, frozenset[str]]
    created_indexes: Mapping[str, frozenset[str]]
    altered_columns: Mapping[str, frozenset[str]]
    created_foreign_keys: frozenset[str]
    created_check_constraints: Mapping[str, frozenset[str]]
```

`pending_schema_changes(current)`:

- resolves the migration script directory through the normal Alembic
  `ScriptDirectory`;
- walks revisions newest-first and selects every revision *after* `current`
  (`_pending_migration_paths`);
- parses each pending file with `ast.parse(..., encoding="utf-8-sig")` (some
  migrations have a UTF-8 BOM);
- inspects **only** the `upgrade()` function body;
- resolves module-level string/list constants used as arguments;
- understands `op.*` calls and `op.batch_alter_table(...)` bodies (including a
  named batch variable);
- records `create_table`, `add_column`, `create_index`, `alter_column`,
  `create_foreign_key`, `create_check_constraint`;
- deliberately ignores `drop_*`, `execute`, `get_bind`, `get_context`,
  `inline_literal` and non-`op` calls;
- **fails closed** with `_UnresolvedMigration` / `SchemaManagementError` if an
  `op`/`batch_op` call cannot be resolved statically.

An incomplete record can therefore never widen what pre-upgrade verification
accepts.

### 4.2 Pending-aware `schema_drift`

`schema_drift(engine, *, pending=None)` keeps the original comprehensive
comparison and then applies `_suppress_pending_changes` only when `pending` is
supplied:

- missing tables that a pending migration creates are removed;
- missing columns that a pending migration adds are removed;
- missing indexes that a pending migration creates are removed;
- column type/nullability mismatches on columns a pending migration alters are
  removed;
- missing foreign keys and CHECK constraints that a pending migration creates are
  removed.

Everything else is preserved: missing existing tables, missing existing columns,
missing existing indexes, altered existing columns, unique constraints, foreign
keys, CHECK constraints, unexpected objects and unverifiable categories.

`schema_drift(engine)` with no `pending` is unchanged and remains the full-head
verification used at startup, by `verify`, by `stamp-head`, and after an upgrade.

### 4.3 Isolated trial upgrade

`backend/scripts/manage_db.py` adds:

- `_sqlite_database_path(engine)` — file-backed SQLite only;
- `_copy_sqlite_database(source, destination)` — opens the source read-only with
  `mode=ro` and uses the `sqlite3` backup API, which is safe while a WAL file is
  present and cannot write the live database;
- `_validate_upgrade_against_trial(engine)` — copies the database to a temporary
  directory, creates an engine on the copy, injects that connection into Alembic,
  runs `command.upgrade(config, "head")`, then requires:
  - `verify_schema_matches_metadata(trial_engine)` (full head schema),
  - `assert_migration_data_invariants(trial_engine)`,
  - trial revision equal to head.

  Any failure is wrapped in `SchemaManagementError` stating that the live
  database and its revision were not modified. The temporary directory and engine
  are always cleaned up.

`backend/alembic/env.py` now honors `config.attributes["connection"]` so the trial
can run the real Alembic environment against the copy without changing global
`DATABASE_URL` behavior. The normal online path (no injected connection) is
unchanged.

### 4.4 Live upgrade sequence

`_upgrade` now performs, in order:

1. empty/unstamped/unknown-revision refusal (unchanged);
2. at head: full verification (unchanged);
3. behind head:
   - `pending = pending_schema_changes(current)`;
   - `drift = schema_drift(engine, pending=pending)`;
   - refuse if unverifiable;
   - refuse genuine missing tables with the existing
     `"missing application tables"` message;
   - refuse any remaining drift with
     `"does not match the schema expected at that revision"`;
   - run the isolated trial;
4. `command.upgrade(alembic_config(), "head")`;
5. full head schema verification + migration-data invariants + revision check;
6. print success **only** after step 5 passes.

Any failure in steps 3–5 exits nonzero and never prints
`upgraded to revision ... after comprehensive verification`.

### 4.5 Migration/metadata reconciliation

A genuinely upgraded database must pass full head verification. Four historical
migrations diverged from the model metadata and were aligned:

| Revision | Divergence | Change |
| --- | --- | --- |
| `0010_delivery_acknowledgements` | Missing `updated_at`; wrong composite index and no per-column indexes | Added `updated_at`; indexes now `ix_delivery_acknowledgements_delivery_id`, `..._actor_user_id`, `..._created_at` |
| `0015_b2c_direct_selling` | Short index names, incomplete index coverage, `listing_id` unique constraint instead of unique index | Index names/coverage aligned; `ix_b2c_selling_plans_listing_id` created unique; retail indexes completed |
| `0016_farmer_storage_records` | Short index names, missing `created_at` indexes, `record_code` unique constraint instead of unique index, `crop_id` FK with `ON DELETE CASCADE` where metadata has none | Index names/coverage aligned; `record_code` unique index; FK action aligned |
| `0017_provenance_metadata` | Index names did not match metadata; `created_at` index missing | Index names aligned; `ix_provenance_metadata_created_at` added |

These edits only affect databases that have **not yet applied** those revisions.
The development database is already at `0018` and its schema was not changed.
Migration `0002_listing_phase321.py` was not modified.

## 5. Files and Functions Changed

### 5.1 `backend/app/database/schema.py`

- `PendingSchemaChanges` (new dataclass).
- `pending_schema_changes(current)` (new).
- `_pending_migration_paths(current)` (new).
- `_collect_pending_operations(...)` (new AST walker).
- `_module_constants`, `_literal`, `_string`, `_string_list`, `_column_name`,
  `_attribute_name` (new helpers).
- `_UnresolvedMigration` (new fail-closed error).
- `schema_drift(engine, *, pending=None)` (extended; default behavior unchanged).
- `_suppress_pending_changes`, `_pending_column_mismatch`,
  `_pending_check_mismatch` (new).
- `_foreign_key_description` (extracted so pending-created FKs and drift
  descriptions use the same canonical text).
- `ast` import added.

### 5.2 `backend/scripts/manage_db.py`

- Imports `shutil`, `sqlite3`, `tempfile`, `Path`, `settings`,
  `create_database_engine`, `pending_schema_changes`.
- `_sqlite_database_path`, `_copy_sqlite_database`,
  `_validate_upgrade_against_trial` (new).
- `_upgrade` now uses revision-aware drift and the trial before the real
  migration; post-migration verification unchanged.
- Module docstring updated.

### 5.3 `backend/alembic/env.py`

- `run_migrations_online` honors an injected `config.attributes["connection"]`.
- Normal engine path unchanged.

### 5.4 Migrations

- `0010_delivery_acknowledgements.py`
- `0015_b2c_direct_selling.py`
- `0016_farmer_storage_records.py`
- `0017_provenance_metadata.py`

Only DDL that creates objects for databases replaying these revisions changed;
`upgrade()`/`downgrade()` remain paired and additive for existing data.

### 5.5 `backend/tests/test_schema_management.py`

- `_COLUMNS_ADDED_BY_0018`, `_build_legacy_database` helper.
- 10 new test functions (11 cases with the drift parametrization) in §18.
- Existing `test_upgrade_does_not_report_success_when_post_verification_fails`
  updated: genuine drift is now caught before the upgrade, so the revision stays
  at `0018` and no success message is printed.

### 5.6 `backend/README.md`

- Upgrade documentation now describes revision-aware validation, the isolated
  SQLite trial, and the `0010`/`0011` limitation.

## 6. Regression Tests and Scenario Mapping

| # | Mandatory scenario | Test |
| --- | --- | --- |
| 1 | `0016` legitimate database upgrades successfully | `test_upgrade_from_0016_missing_only_pending_0017_table_succeeds` |
| 2 | `0017` progresses through remaining migrations | `test_upgrade_from_0017_proceeds_through_remaining_migrations` |
| 3 | `0018 → 0019` and existing rows preserved | `test_upgrade_from_0018_to_0019_preserves_existing_rows` |
| 4 | `0016` genuinely missing existing table rejected | `test_upgrade_from_0016_rejects_genuinely_missing_existing_table` |
| 5 | `0016` modified column rejected | `test_upgrade_from_0016_rejects_genuine_drift[modified_column]` |
| 6 | `0016` missing existing index rejected | `test_upgrade_from_0016_rejects_genuine_drift[missing_index]` |
| 7 | Failed pre-validation writes nothing | `test_failed_pre_validation_leaves_database_and_revision_untouched` (plus before/after assertions in tests 4–6) |
| 8 | Successful upgrade verifies full head schema + data invariants | `test_successful_upgrade_verifies_head_schema_and_data_invariants` |
| 9 | Repeated upgrade at head is idempotent | `test_repeated_upgrade_at_head_is_idempotent` |

Additional tests:

- `test_pending_schema_changes_are_derived_from_migration_scripts` — proves the
  derived objects come from the scripts and are empty at head.
- Updated
  `test_upgrade_does_not_report_success_when_post_verification_fails` — proves
  genuine drift is refused before the revision advances.

The legacy databases are built from metadata and then stripped of the objects
that later revisions introduce (`provenance_metadata`, the `0018` columns, and
`refresh_tokens.family_id`/its index). They are isolated in pytest `tmp_path`;
the development database is never used.

## 7. Validation Evidence

### 7.1 Targeted new F-01 tests

Command:

```powershell
python -m pytest backend/tests/test_schema_management.py -k "pending_schema_changes or upgrade_from_0016 or upgrade_from_0017 or upgrade_from_0018 or unknown_revision or successful_upgrade_verifies or repeated_upgrade_at_head" -q
```

Result: **11 passed, 69 deselected in 68.38s**.

### 7.2 Full PERF-05 schema suite

```powershell
python -m pytest backend/tests/test_schema_management.py -q
```

Result: **80 passed in 212.11s** (3 pre-existing warnings: Starlette
`httpx` deprecation and two expression-index reflection warnings).

### 7.3 Full backend suite

```powershell
python -m pytest backend/tests -q
```

Result: **589 passed, 1 skipped in 471.87s** (3 pre-existing warnings: Starlette
`httpx` deprecation and two expression-index reflection warnings).

### 7.4 Targeted SEC/PERF regressions

```powershell
python -m pytest backend/tests/test_config_security.py backend/tests/test_auth.py `
  backend/tests/test_refresh_token_family.py backend/tests/test_market_query_optimization.py `
  backend/tests/test_perf02_pagination.py backend/tests/test_sqlite_concurrency.py `
  backend/tests/test_upload_limit.py backend/tests/test_vision_auth.py `
  backend/tests/test_vision.py backend/tests/test_market_ingestion.py -q
```

Result: **173 passed, 1 skipped in 62.14s**.

This covers SEC-01/02/04/06 behavior (config hardening, auth, refresh-token
family, vision auth, upload limits) and PERF-01/02/04/06 behavior (market query
indexes, pagination, SQLite concurrency, market ingestion).

### 7.5 Direct upgrade probes (isolated temporary databases)

| Starting revision | Result | Final revision | Notes |
| --- | --- | --- | --- |
| `0015_b2c_direct_selling` | exit `0` | `0019_refresh_token_family` | Legitimate behind-revision upgrade |
| `0016_farmer_storage_records` | exit `0` | `0019_refresh_token_family` | F-01 primary case |
| `0017_provenance_metadata` | exit `0` | `0019_refresh_token_family` | Continues through `0018`/`0019` |
| `0018_market_ingestion_enhancements` | exit `0` | `0019_refresh_token_family` | Normal upgrade |
| `0010_delivery_acknowledgements` | exit `1` | unchanged at `0010` | Pre-existing `0011` batch `CircularDependencyError`; trial refuses safely |
| `0009_deliveries_phase3224_ack` | exit `1` | unchanged at `0009` | Same `0011` limitation; trial refuses safely |

Probes ran under `%TEMP%\perf05_round3_probe_*` and
`%TEMP%\perf05_round3_old_*`. None referenced `backend/anvaya_nova.db`.

### 7.6 Reviewer reproduction (synthetic, invalid `0016`)

A database built from full head metadata with only `provenance_metadata`
dropped and stamped `0016` was passed to `manage_db upgrade`:

- exit code: `1`
- revision before/after: `0016_farmer_storage_records` / `0016_farmer_storage_records`
- `sqlite_master` before/after: **unchanged**
- refusal came from the isolated trial (`duplicate column name:
  requested_records`), not from a partial live migration

This is the correct safe outcome for a database that is not actually a valid
`0016` state: it is refused without any live write.

### 7.7 Diff hygiene

```powershell
git diff --check
```

Exit code `0`. The reconciled migrations were normalized to LF where they had
mixed line endings; `0016`/`0017` retain their original UTF-8 BOM.

## 8. Git and Database Safety Audit

| Check | Result |
| --- | --- |
| Branch | `phase5-development` (unchanged) |
| HEAD | `e4c602b9c7f926e5c10f6426e0a3281d5ff7f2c3` (unchanged) |
| Protected tag | `phase4-acceptance-checkpoint` present; annotated tag object `0dc5ef0c02cb930392bdda9246ae8f7b57e9d2b0`, resolving to commit `e4c602b9c7f926e5c10f6426e0a3281d5ff7f2c3` |
| Staged files | 0 |
| Working-tree entries | 93 before this report (56 modified, 37 untracked); 94 after this report |
| `git diff --check` | exit `0` |
| `0002_listing_phase321.py` hash | `10ba32b1e64ca51855e7a2abb6713a94562c03c6` (unchanged) |
| Development DB revision | `0018_market_ingestion_enhancements` (unchanged) |
| Development DB mtime | `2026-11-27T11:49:11.722493+05:30` (unchanged) |
| Commit / push / reset / clean / stash / branch switch / tag change | None |
| Migration tests | Isolated temporary databases only |

The development database was read only for revision and mtime confirmation. Its
pre-existing `delivery_acknowledgements.updated_at` drift was not repaired, as
required; the API's fail-closed startup behavior for it is unchanged.

## 9. Remaining Limitations

1. **Upgrades from `0010` or earlier still cannot replay the historical chain.**
   `0011_settlements_phase3225` hits the pre-existing Alembic/SQLite
   `batch_alter_table` `CircularDependencyError` (`updated_at`,
   `created_by_user_id`, `created_at`). This is a historical batch-DDL limitation
   of the same class as `0002`, not an acceptance of schema drift. The isolated
   trial refuses the upgrade and the live database/revision remain unchanged.
   Fixing it would require a separate migration-chain remediation; it is outside
   F-01 and is not claimed.
2. **The isolated trial is SQLite-specific.** Non-SQLite file databases rely on
   the revision-aware pre-check; PostgreSQL DDL is transactional, so a failed
   real migration rolls back at the database level. PostgreSQL was not exercised
   in this environment.
3. **Pending-operation extraction is intentionally conservative.** It understands
   the statically resolvable `op`/`batch_op` operations used by the current
   migrations and fails closed on anything else. A future migration with
   dynamic operations would make `upgrade` refuse rather than guess. `drop_*`
   operations are ignored; because extra objects are tolerated, this is
   conservative rather than permissive.
4. **Historical migrations were edited.** This only affects databases that have
   not yet applied those revisions; already-upgraded databases (including the
   development database) are untouched. The alternative — leaving them divergent
   — would make a genuinely upgraded database fail full head verification.
5. **Extra objects remain tolerated by the comprehensive verifier.** This
   unchanged policy is why the reviewer's synthetic database reaches the trial;
   the trial then safely refuses it because the pending DDL cannot apply.
6. **The development database is still not migrated or repaired.** It remains at
   `0018` with its pre-existing drift, exactly as required.
7. **No independent acceptance was performed.** This is a remediation report only.

## 10. F-01 Disposition

**F-01 is remediated** for legitimate behind-revision databases:

- the pre-check is now revision-aware and derived from the pending migration
  scripts;
- genuine drift is still rejected;
- the isolated trial prevents partial live migrations;
- successful upgrades are verified against full head schema and data invariants;
- `0016`, `0017`, `0018` (and `0015`) upgrades succeed, preserve data, and are
  idempotent at head.

The `0010`-and-earlier batch-DDL limitation is documented as a separate
pre-existing chain issue and is not represented as fixed.

---

## 11. Final Status

- **Implementation status: COMPLETE** — F-01 is remediated in code with
  revision-aware validation, an isolated trial upgrade, reconciled migrations,
  and regression coverage for all nine mandatory scenarios.
- **Automated validation status: PASS** — the full backend suite passed (589
  passed, 1 skipped); the full PERF-05 schema suite passed (80 passed); targeted
  SEC/PERF regressions passed (173 passed, 1 skipped); `git diff --check` exited
  0.
- **Independent acceptance status: NOT CLAIMED** — this report records
  remediation and evidence only. No independent acceptance review was performed
  in this round.
