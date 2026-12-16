# PERF-05 Remediation — Implementation Report

**Project:** ANVAYA NOVA — Bio-Quality Agricultural Intelligence & Post-Harvest Decision Core
**Finding:** PERF-05 — Dual schema management: Alembic plus startup `create_all`
**Repository:** `C:\Users\Dell\New project folder`
**Branch:** `phase5-development`
**HEAD at start and end of remediation:** `e4c602b9c7f926e5c10f6426e0a3281d5ff7f2c3`
**Protected tag:** `phase4-acceptance-checkpoint` → `e4c602b9c7f926e5c10f6426e0a3281d5ff7f2c3`
**Report date:** 2026-12-05

---

## 1. Document Control and Scope

### 1.1 Purpose

This report records the implementation of the PERF-05 remediation and the evidence needed for an independent acceptance review. It describes the original finding, root causes, the design and code changes, the verification and data-safety guarantees, the regression coverage, the validation results, and the residual limitations.

### 1.2 In scope

- Make Alembic the single authoritative schema manager.
- Remove schema creation from production startup.
- Add comprehensive schema verification with actionable drift output.
- Make head-stamping safe: no write to `alembic_version` unless verification and data validation succeed.
- Restrict `bootstrap` to genuinely empty databases and add explicit `--adopt-existing`.
- Pre-validate the database before baseline DDL.
- Validate the `0019_refresh_token_family` data invariant.
- Fail startup on schema, WAL, seeding, and unexpected initialization failures.
- Add regression tests, documentation, and this report.

### 1.3 Explicitly out of scope

- Modifying historical migrations, including `0002_listing_phase321.py`.
- Fixing the pre-existing SQLite `CircularDependencyError` in `0002`.
- Changing Phase 1–4 behavior or PERF-04 WAL semantics.
- Upgrading or mutating the development database `backend/anvaya_nova.db`.
- Committing, staging, pushing, resetting, cleaning, stashing, switching branches, or changing tags.
- Claiming independent PERF-05 acceptance.

### 1.4 Preserved state

| Item | Value |
|---|---|
| Branch | `phase5-development` |
| HEAD | `e4c602b9c7f926e5c10f6426e0a3281d5ff7f2c3` |
| Protected tag | `phase4-acceptance-checkpoint` at the same commit |
| Staged files | 0 |
| Working-tree entries before report | 85 (56 modified, 29 untracked) |
| Working-tree entries after report | 86 (56 modified, 30 untracked) |
| Development DB revision | `0018_market_ingestion_enhancements` |
| Development DB mtime | `2026-11-27T11:49:11.7224928+05:30` (unchanged) |
| `0002_listing_phase321.py` hash | `10ba32b1e64ca51855e7a2abb6713a94562c03c6` (matches HEAD) |

---

## 2. Executive Summary

The original PERF-05 finding was correct: production startup called `Base.metadata.create_all()` and the separate Alembic chain could disagree with the live schema. The remediation replaces that dual authority with one explicit model:

1. **Alembic is the only schema authority.** Production startup never creates or alters tables.
2. **Startup verifies, then seeds.** It activates WAL, requires the database to be at the current Alembic head, warns on metadata drift, and seeds reference data. Any failure fails startup and re-raises the original exception.
3. **Fresh installs use `bootstrap`, and only on an empty database.** `bootstrap` refuses any database that contains a table, view, or `alembic_version` row, pre-validates emptiness before DDL, applies `0001_baseline`, verifies the result, and only then stamps head.
4. **Existing complete schemas use explicit adoption.** `bootstrap --adopt-existing` requires a non-empty, unstamped database, verifies the full schema and migration data, never repairs anything, and stamps only after every check passes.
5. **Stamping is verified and safe.** `stamp-head` and adoption reject unknown revisions, incomplete schemas, missing indexes/constraints, incorrect definitions, and failed data invariants before writing `alembic_version`.
6. **Verification is comprehensive and actionable.** It compares tables, columns, types, lengths, precision/scale, nullability, primary-key membership, server defaults, autoincrement, indexes (name, columns, order, uniqueness, expressions, partial predicates), unique constraints, foreign keys (targets and actions), and CHECK constraints.
7. **Migration data is validated explicitly.** The `0019_refresh_token_family` invariant (`refresh_tokens.family_id` must be non-null and non-empty) is checked before any stamp.

All automated validation passed: **45** schema-management tests, **554 passed / 1 skipped** full backend suite, **82** frontend tests, TypeScript exit 0, production build exit 0, and `git diff --check` exit 0. No Git or database state was changed. Independent PERF-05 acceptance is **not** claimed.

---

## 3. Original PERF-05 Findings

The read-only audit recorded the following.

| # | Finding | Severity | Consequence |
|---|---|---|---|
| F1 | Lifespan called `init_db()`, which ran `Base.metadata.create_all()` | Medium | Startup could create a schema that did not correspond to any Alembic revision |
| F2 | Alembic migrations were maintained separately from metadata creation | Medium | Fresh and upgraded databases could diverge |
| F3 | `create_all()` never applies ALTER-style migrations | Medium | Existing databases could silently miss columns, indexes, or constraints |
| F4 | Initialization failures were logged and swallowed | Low | The API could serve traffic against a broken, stale, or unseeded database |
| F5 | No checked verification step tied metadata, migration history, and the live schema together | Medium | Schema drift could go undetected until a request failed |

The audit explicitly required that migrations not be modified during the remediation and that a checked migration-verification step be introduced.

### 3.1 Reproduction before the fix

The following pre-fix behaviors were reproduced against isolated temporary databases:

- Dropping `ix_users_email` still passed the old verification and allowed the database to be stamped at head.
- `bootstrap` stamped an existing incomplete database.
- A partially initialized database was left at `0001_baseline`.
- Empty-database bootstrap worked.
- Repeated bootstrap refused.
- An unknown recorded revision was refused.

These reproductions became the basis for the new regression tests.

---

## 4. Root Cause Analysis

| Root cause | Explanation |
|---|---|
| Two schema authorities | `Base.metadata.create_all()` and Alembic both claimed to define the schema, with no arbitration rule |
| Verification was name-based | The old check looked for tables/columns but not indexes, constraints, types, defaults, or predicates |
| Stamping trusted the caller | A revision could be written without proving the schema and data matched |
| Bootstrap had no emptiness contract | An existing database could be mistaken for a fresh one |
| Startup treated initialization as best-effort | Exceptions were logged but not propagated |
| Data backfills were invisible to metadata comparison | A schema could match metadata while a migration-specific data invariant was still unsatisfied |

The central design error was treating "the tables exist" as equivalent to "the database is current." Schema readiness must be a conjunction of revision, structural definition, and migration-specific data invariants.

---

## 5. Remediation Design and Invariants

### 5.1 Invariants enforced

1. **Single authority.** Only Alembic creates or alters the production schema.
2. **No silent stamping.** `alembic_version` is written only after comprehensive schema verification and data validation succeed.
3. **No destructive repair.** Adoption and stamping never add, drop, or alter schema objects or data.
4. **Fail closed.** Unsupported dialects, uninspectable categories, missing objects, and incorrect definitions are fatal for stamping.
5. **Fail loudly at startup.** WAL, revision, and seeding failures propagate with the original exception.
6. **Preserve history.** No historical migration is modified; `0018 → 0019` remains linear.
7. **Preserve the development database.** No test or command in this remediation writes to `backend/anvaya_nova.db`.

### 5.2 Decision flow

```
startup ──► initialize WAL ──► revision == head? ──no──► fail with remediation
                                   │yes
                                   ▼
                          metadata drift? ──yes──► warn (revision remains authority)
                                   │no/after warning
                                   ▼
                          seed reference data ──failure──► fail with original exception

fresh install ──► database empty? ──no──► refuse (use --adopt-existing / upgrade)
                                   │yes
                                   ▼
                          pre-validate ──► 0001_baseline ──► verify schema+data ──► stamp head

existing complete schema ──► non-empty and unstamped? ──no──► refuse
                                   │yes
                                   ▼
                          verify schema+data ──failure──► refuse, leave untouched
                                   │pass
                                   ▼
                          stamp head (no repair)

stamp-head ──► verify schema+data ──► known revision? ──► stamp head
```

---

## 6. Comprehensive Schema Verification

Implemented in `backend/app/database/schema.py` using SQLAlchemy's inspector plus SQLAlchemy metadata comparison, with dialect-aware normalization to avoid false positives.

### 6.1 Coverage matrix

| Category | What is compared | Failure behavior |
|---|---|---|
| Tables | Metadata tables vs live tables | Missing table is fatal |
| Columns | Names present per table | Missing column is fatal |
| Types | Dialect-neutral signature: string length, text, boolean, datetime, date, time, float, numeric precision/scale, integer, binary length, enum | Incorrect type is fatal |
| Nullability | `nullable` on both sides | Incorrect nullability is fatal |
| Primary key | Per-column PK membership | Mismatch is fatal |
| Server defaults | Normalized defaults, including PostgreSQL casts and string quoting | Missing/incorrect default is fatal |
| Autoincrement | Compared on non-SQLite dialects | Missing autoincrement is fatal |
| Indexes | Name, column order, uniqueness, expressions, partial predicates (`sqlite_where` / `postgresql_where`) | Missing or mismatched index is fatal |
| Unique constraints | Column tuple and name | Missing constraint is fatal; name-only differences are notes |
| Foreign keys | Local columns, referred table/columns, `ON DELETE`, `ON UPDATE` | Missing or mismatched FK is fatal |
| CHECK constraints | Normalized SQL text and name | Missing or incorrect CHECK is fatal |
| Unsupported categories | `NotImplementedError` from the inspector | Database is unverifiable and stamping is refused |
| Dialect | Only `sqlite` and `postgresql` are comprehensively supported | Any other dialect is refused |
| Extra objects | Extra tables/columns/indexes/FKs/CHECKs | Reported as notes and tolerated, never dropped |

### 6.2 Design rationale for tolerating extra objects

Extra objects may be owned by an extension, a later unrelated feature, or a manual operator index. Dropping or failing on them would be destructive or would block safe adoption. They are therefore reported in `SchemaDrift.notes` while all missing or incorrect required objects remain fatal.

### 6.3 Actionable drift output

`SchemaDrift.describe()` produces a single semicolon-separated diagnostic, for example:

```
missing tables: crops; missing columns: users(email); missing index: users.ix_users_email;
incorrect column type: offers.quantity (metadata numeric(12,3), database float);
missing foreign key: offers.listing_id -> listings(id) ON DELETE CASCADE;
missing CHECK constraint: offers.ck_offers_positive_quantity
```

`verify_schema_matches_metadata()` raises `SchemaVerificationError` when the schema is incomplete or unverifiable. `schema_drift()` remains available for non-fatal reporting (`status`, startup warning).

### 6.4 Normalization details

- Whitespace is collapsed; trailing semicolons and redundant balanced outer parentheses are removed.
- PostgreSQL type casts (for example `'INR'::character varying`) are stripped before comparison.
- String-literal quoting is normalized.
- `NULL` defaults are treated as absent.
- `NO ACTION` foreign-key actions are treated as the default.
- `Enum(native_enum=False)` is compared as a string of the same length; native enums are compared by name.
- SQLite's lack of a separate `INTEGER PRIMARY KEY` autoincrement flag is handled explicitly.

---

## 7. Safe Stamping and Revision Integrity

Implemented by `stamp_head_after_verification(engine)`.

### 7.1 Ordering guarantee

1. Run comprehensive schema verification.
2. Run migration-aware data validation.
3. Resolve the Alembic script head and the set of known revisions.
4. Open the write transaction.
5. Read the previous revision.
6. Reject an unknown previous revision.
7. Stamp the head only if it differs.
8. Commit.

Verification and data validation complete **before** the `engine.begin()` block. A verification failure therefore cannot modify `alembic_version`.

### 7.2 Rejections

| Condition | Result |
|---|---|
| Missing table/column/index/constraint | `SchemaVerificationError`, no write |
| Incorrect type/nullability/default/PK | `SchemaVerificationError`, no write |
| Unsupported dialect or uninspectable category | `SchemaVerificationError`, no write |
| Failed migration data invariant | `SchemaVerificationError`, no write |
| Recorded revision is not in the script history | `SchemaManagementError`, no write |
| No Alembic head exists | `SchemaManagementError`, no write |

### 7.3 Known limitation

`stamp_head_after_verification()` is intentionally the only path that writes `alembic_version` without running migrations. It is not exposed automatically; `stamp-head` and adoption call it only after their own explicit pre-checks.

---

## 8. Bootstrap: Empty-Database Only

Implemented in `backend/scripts/manage_db.py::_bootstrap`.

### 8.1 Behavior

1. Initialize the engine (including WAL for file-backed SQLite).
2. Read the current revision and emptiness.
3. If a revision is recorded, refuse and direct the operator to `upgrade`.
4. If any application table, view, or `alembic_version` table exists, refuse and list the objects.
5. Pre-validate emptiness **before** any DDL.
6. Apply `0001_baseline`.
7. Run comprehensive schema verification and data validation.
8. Stamp head only after verification passes.

`database_is_empty()` ignores SQLite internal objects (`sqlite_sequence`, etc.) but treats `alembic_version` as a non-empty table. A database containing only `alembic_version` is therefore not eligible for baseline bootstrap.

### 8.2 Failure recovery

SQLite DDL is not transactional. If baseline creation or post-baseline verification fails, the CLI prints recovery guidance and re-raises:

> Restore the pre-bootstrap backup, or delete the SQLite file and retry bootstrap. Never stamp a partially initialised database.

This limitation is documented in `backend/README.md`.

---

## 9. Explicit Adoption: `--adopt-existing`

### 9.1 Preconditions

- The database must be **non-empty**.
- The database must have **no recorded Alembic revision**.
- The operator must pass `--adopt-existing` explicitly; it is rejected for every command other than `bootstrap`.

### 9.2 Procedure

1. Initialize the engine.
2. Verify the database is non-empty and unstamped.
3. Inspect the full schema and run comprehensive verification.
4. Validate migration-specific data invariants.
5. Refuse adoption on any failure, leaving the database untouched.
6. Stamp the head revision only after every check passes.

### 9.3 No automatic repair

Adoption never adds a missing table, column, index, constraint, type, default, or data value. This is deliberate: automatic repair could produce a database that looks current while containing fabricated or incomplete structure. Operators must repair manually or restore a backup, then re-run verification.

### 9.4 Why adoption is separate from bootstrap

`bootstrap` answers "build a new database." `--adopt-existing` answers "trust and register an existing complete database." Merging the two would let an existing incomplete database be mistaken for a fresh install, which was one of the original defects.

---

## 10. Pre-Validation Before Baseline DDL

The original failure mode was that a non-empty database could reach `0001_baseline` and be left partially migrated. The remediation moves all eligibility checks ahead of DDL:

- revision check;
- emptiness check (tables, views, and `alembic_version`);
- explicit refusal with the list of existing objects;
- only then `command.upgrade(..., "0001_baseline")`.

If pre-validation fails, no DDL has run, so the database is unchanged. This is covered by `test_incomplete_database_unchanged_after_prevalidation`.

---

## 11. Migration-Specific Data Validation (0019)

Metadata comparison cannot detect whether a data backfill ran. The remediation adds an explicit, migration-aware validator:

- `migration_data_violations(engine)` returns structured violations.
- `assert_migration_data_invariants(engine)` raises `SchemaVerificationError` with the revision and description.

### 11.1 `0019_refresh_token_family` invariant

`0019_refresh_token_family` backfills every legacy refresh-token row with a generated family identifier and then enforces `NOT NULL`. Adoption or stamping must therefore prove:

- `refresh_tokens.family_id` exists (schema verification also enforces this);
- no row has `family_id IS NULL`;
- no row has `family_id = ''`.

The validator queries:

```sql
SELECT COUNT(*) FROM refresh_tokens
WHERE family_id IS NULL OR family_id = ''
```

Any non-zero count is a violation and blocks stamping. The validator is intentionally conservative: it only runs when the table and column exist, and missing structure is already fatal in schema verification.

### 11.2 Extensibility

The validator is a list of known migration-specific invariants. Future data migrations must add their own check here; the design does not assume that schema equality implies data equality.

---

## 12. Startup Failure Semantics

### 12.1 Before

```python
try:
    init_db()
    logger.info("Database and reference tables successfully initialized.")
except Exception as ex:
    logger.error(f"Error during database initialization: {ex}", exc_info=True)
```

Startup continued after any failure.

### 12.2 After

```python
try:
    init_db()
except Exception:
    logger.exception(
        "Database initialization failed; refusing to start with an "
        "uninitialised, stale, or partially seeded database."
    )
    raise
logger.info("Database and reference tables successfully initialized.")
```

### 12.3 What fails startup

| Failure | Behavior |
|---|---|
| WAL activation failure | Re-raised |
| Database below head / unstamped | `SchemaNotAtHeadError` re-raised |
| Missing/invalid schema revision | Re-raised |
| Reference seeding failure | Re-raised |
| Unexpected inspector/database error | Re-raised |

### 12.4 What does not fail startup

At the head revision, metadata drift is logged as a warning but does not fail startup. This preserves the pre-existing development-database behavior where historical drift predates the migration chain. The Alembic revision remains the authority; startup never creates or repairs the missing object.

### 12.5 Exception context

The `except Exception:` block uses `logger.exception(...)` and bare `raise`, preserving the original exception type, message, traceback, and chaining context.

---

## 13. Migration Compatibility and Historical Limitations

### 13.1 `0002_listing_phase321`

`0002_listing_phase321.py` raises `CircularDependencyError` on a brand-new SQLite database. This is pre-existing and intentionally not modified. The file is byte-identical to HEAD (`10ba32b1e64ca51855e7a2abb6713a94562c03c6`). The remediation does not conceal or work around the error; it documents it.

### 13.2 Consequences

- `alembic upgrade head` cannot build a fresh SQLite database from revision zero.
- `0003`–`0019` depend linearly on `0002`.
- Fresh installs use `manage_db bootstrap` (baseline from current metadata + verified head stamp).
- Databases already at `0018` or later use `manage_db upgrade`.
- Databases at an older revision whose schema already matches metadata use `verify` then `stamp-head`.

### 13.3 `0018 → 0019` preservation

`0019_refresh_token_family.py` remains the single head, with `down_revision = "0018_market_ingestion_enhancements"`. No migration was reordered, renamed, or rewritten.

### 13.4 Baseline caveat

`0001_baseline` creates the schema from the current SQLAlchemy metadata. If a future model change is made without a new migration, a fresh baseline will be ahead of the stamped head. This is documented in `backend/README.md`; the remediation does not introduce a new migration for it.

---

## 14. Files Changed and Responsibilities

### 14.1 PERF-05 files

| File | Status | Responsibility |
|---|---|---|
| `backend/app/database/schema.py` | New | Comprehensive verification, drift model, data invariants, revision helpers, safe stamping |
| `backend/scripts/manage_db.py` | New | `status`, `verify`, `upgrade`, `stamp-head`, `bootstrap`, `bootstrap --adopt-existing`, pre-validation, recovery guidance |
| `backend/app/main.py` | Modified | Lifespan re-raises every initialization failure with original context |
| `backend/tests/test_schema_management.py` | New | 45 isolated regression tests |
| `backend/README.md` | Modified | Fresh install, upgrade, adoption, verification coverage, stamp-head restrictions, backup/recovery, development DB |
| `reports/PERF05_REMEDIATION_IMPLEMENTATION_REPORT.md` | New | This report |

### 14.2 Unchanged but central

| File | Role |
|---|---|
| `backend/app/database/init_db.py` | WAL initialization, head check, drift warning, reference seeding; no `create_all` |
| `backend/app/database/engine.py` | `create_database_engine`, `initialize_database`, WAL/busy-timeout setup |
| `backend/app/database/domain/base.py` | Mixins and types used by metadata comparison |
| `backend/alembic/versions/0019_refresh_token_family.py` | Head migration and `family_id` backfill/index |
| `backend/alembic/versions/0002_listing_phase321.py` | Pre-existing `CircularDependencyError`; untouched |
| `backend/tests/conftest.py` | Isolated temp DB, test-only `create_all`, verified head stamp |
| `.env.example` | Pre-existing working-tree change; not modified by this remediation |

### 14.3 Pre-existing working-tree changes

The working tree contains 56 modified and 30 untracked entries after this report. These include prior Phase 5 work and pre-existing changes unrelated to PERF-05 (for example the upload-size middleware already present in `main.py` and configuration additions in `.env.example`). This remediation did not revert, stage, or commit them.

---

## 15. Regression Test Coverage

### 15.1 Test design

- Every test uses an isolated temporary SQLite database under pytest's `tmp_path`.
- The shared development database is never opened for writing.
- CLI behavior is exercised through `python -m backend.scripts.manage_db` in a subprocess with an explicit `DATABASE_URL`.
- Schema mutations (drop index, rebuild table, remove constraint) are applied to reflected temporary tables.
- Startup failure propagation is tested by calling the real `lifespan` via `asyncio.run`, not by creating a second `TestClient` on the already-running global app.

### 15.2 Suite composition (45 tests)

| Area | Count | Tests |
|---|---|---|
| Authority, startup, upgrade, status | 13 | `test_production_startup_does_not_call_create_all`, `test_alembic_head_is_authoritative`, `test_shared_test_fixtures_initialize_at_head`, `test_fresh_database_bootstrap_follows_documented_procedure`, `test_incomplete_schema_is_not_stamped`, `test_stamp_refuses_unknown_revision`, `test_startup_refuses_database_below_head`, `test_uninitialised_database_raises_actionable_error`, `test_upgrade_failure_is_surfaced_not_swallowed`, `test_perf04_wal_initialization_still_runs`, `test_supported_upgrade_preserves_existing_rows`, `test_verify_reports_drift_without_stamping`, `test_status_reports_head_and_current` |
| Structural drift detection | 12 | `test_missing_table_is_detected`, `test_missing_column_is_detected`, `test_missing_unique_index_is_detected`, `test_missing_normal_index_is_detected`, `test_missing_foreign_key_is_detected`, `test_missing_check_constraint_is_detected`, `test_missing_unique_constraint_is_detected`, `test_incorrect_column_type_is_detected`, `test_incorrect_nullability_is_detected`, `test_missing_server_default_is_detected`, `test_composite_index_mismatch_is_detected`, `test_unexpected_schema_objects_are_tolerated_and_reported` |
| Stamping refusal and data invariants | 7 | `test_complete_schema_can_be_stamped`, `test_missing_index_prevents_stamping`, `test_missing_constraint_prevents_stamping`, `test_incorrect_type_prevents_stamping`, `test_failed_verification_leaves_revision_unchanged`, `test_data_backfill_violation_prevents_stamping`, `test_null_family_id_is_detected_by_data_validation` |
| Bootstrap and adoption | 7 | `test_existing_database_without_revision_refuses_default_bootstrap`, `test_adoption_refuses_missing_index`, `test_adoption_refuses_missing_constraints`, `test_incomplete_database_unchanged_after_prevalidation`, `test_adoption_of_complete_existing_schema_succeeds_and_preserves_data`, `test_adoption_does_not_repair_missing_schema`, `test_database_is_empty_treats_alembic_version_as_non_empty` |
| Startup failure propagation | 6 | `test_init_db_rejects_unstamped_database`, `test_lifespan_propagates_schema_verification_error`, `test_lifespan_propagates_unexpected_initialization_error`, `test_init_db_propagates_seeding_failure`, `test_init_db_propagates_wal_initialization_failure`, `test_init_db_propagates_unexpected_inspector_failure` |

The suite covers the required 34 scenario themes; several themes are exercised by more than one test, and the additional cases harden startup propagation and safety.

### 15.3 Key assertions

- A missing index, constraint, type, or default prevents stamping.
- A failed verification leaves `alembic_version` unchanged.
- A null or empty `family_id` prevents stamping.
- An existing database without a revision cannot use default `bootstrap`.
- Adoption refuses an incomplete schema and does not repair it.
- Adoption of a complete schema succeeds and preserves rows.
- An `alembic_version`-only database is treated as non-empty.
- Startup re-raises schema, WAL, seeding, and unexpected errors.

### 15.4 Test-infrastructure fix

The first full-suite attempt hung because a test created a second `TestClient` on the global app while the session-scoped `client` fixture was already running its lifespan. The test was changed to invoke `main_module.lifespan` directly through `asyncio.run`. The full suite then completed normally.

---

## 16. Validation Results

All commands were run from `C:\Users\Dell\New project folder` with the project virtual environment and test environment variables.

| Check | Command | Result |
|---|---|---|
| Focused schema tests | `pytest backend/tests/test_schema_management.py -q` | **45 passed** in 90.54s |
| Backend excluding schema tests | `pytest backend/tests --ignore=backend/tests/test_schema_management.py -q` | **509 passed, 1 skipped** in 198.26s |
| Full backend suite | `pytest backend/tests -q` | **554 passed, 1 skipped** in 283.64s |
| Frontend tests | `npm test` | **82 passed** across 17 files |
| TypeScript | `npx tsc --noEmit` | exit 0 |
| Production build | `npm run build` | exit 0 |
| Whitespace/conflict check | `git diff --check` | exit 0 |

### 16.1 Warning observed

The backend suite emits a pre-existing `StarletteDeprecationWarning` about `httpx` with `starlette.testclient`. It does not affect results and was not introduced by this remediation.

### 16.2 What the results mean

- The schema-management tests prove the new behavior in isolation.
- The full backend suite proves the new startup and schema authority did not regress existing APIs.
- The frontend and build checks prove no client-side or type-level regression.
- `git diff --check` proves no whitespace errors or conflict markers were introduced.

---

## 17. Git, Branch, Tag, and Database Safety

### 17.1 Git audit after the implementation, before this report

| Check | Result |
|---|---|
| Current branch | `phase5-development` |
| HEAD | `e4c602b9c7f926e5c10f6426e0a3281d5ff7f2c3` |
| Protected tag | Same commit |
| Staged files | 0 |
| Working-tree entries | 85 (56 modified, 29 untracked) |
| `git diff --check` | exit 0 |
| Migration directory changes | Only the expected untracked `0019_refresh_token_family.py` |
| `0002` hash vs HEAD | Match |
| Development DB revision | `0018_market_ingestion_enhancements` |
| Development DB mtime | Unchanged from `2026-11-27T11:49:11.7224928+05:30` |

### 17.2 Operations not performed

- No commit.
- No push.
- No `git add` or staging.
- No reset, clean, checkout, or restore.
- No stash.
- No branch switch.
- No tag creation, movement, or deletion.
- No modification of `backend/anvaya_nova.db`.
- No modification of `0002_listing_phase321.py`.

### 17.3 Post-report audit

Adding this report increased the working-tree count to 86 (56 modified, 30 untracked). The final audit after writing the report returned:

| Check | Result |
|---|---|
| Branch | `phase5-development` |
| HEAD | `e4c602b9c7f926e5c10f6426e0a3281d5ff7f2c3` |
| Protected tag | Same commit |
| Staged files | 0 |
| Working-tree entries | 86 (56 modified, 30 untracked) |
| `git diff --check` | exit 0 |
| Development DB revision | `0018_market_ingestion_enhancements` |
| Development DB mtime | Unchanged |
| `0002` hash vs HEAD | Match |
| Report status | Untracked, 451 lines |

### 17.4 Development database caveat

The development database remains at `0018_market_ingestion_enhancements` and is missing `refresh_tokens.family_id` (0019) plus a pre-existing `delivery_acknowledgements.updated_at` drift. It was deliberately not upgraded or repaired. To bring it to head, an operator should back it up and run:

```bash
python -m backend.scripts.manage_db status
python -m backend.scripts.manage_db upgrade
```

---

## 18. Limitations, Residual Risks, and Out-of-Scope Items

### 18.1 Limitations

| Limitation | Impact | Mitigation |
|---|---|---|
| Comprehensive verification was executed on SQLite only | PostgreSQL normalization is implemented but not exercised against a live PostgreSQL instance in this environment | Normalization handles PostgreSQL casts; a PostgreSQL CI run is recommended before production |
| `0002` still cannot build a fresh SQLite database from revision zero | `alembic upgrade head` remains unusable for fresh SQLite installs | Documented; fresh installs use `bootstrap` |
| Baseline is generated from current metadata | A future model change without a new migration makes a fresh baseline ahead of the stamped head | Documented; authors must add a migration |
| Adoption trusts an operator-supplied database | A complete but semantically wrong database could be adopted if it matches metadata and known data invariants | Explicit opt-in, full verification, no repair; operators must still validate provenance |
| Data invariants are enumerated manually | A future data migration without a validator would not be caught | Extend `migration_data_violations()` with each new data migration |
| Extra objects are tolerated | Unexpected objects are reported but not removed | Deliberate non-destructive choice; review `status` notes |
| SQLite DDL is non-transactional | A mid-bootstrap failure can leave a partial database | Backup and recovery guidance; never stamp partial databases |
| No CI workflow was added | The checks are reproducible but not automatically enforced by a pipeline in this change | Run the documented commands in CI |

### 18.2 Residual risks

- **PostgreSQL runtime gap.** The code path is dialect-aware, but only SQLite was executed here.
- **Metadata drift at head.** Startup warns rather than fails, preserving development behavior but allowing drift to persist until an operator acts.
- **Development database drift.** The repository database remains at `0018`; it is not a statement about production.
- **Future data migrations.** The validator must be extended; the design cannot infer unknown invariants.

### 18.3 Out-of-scope items

- Fixing `0002`'s `CircularDependencyError`.
- Upgrading the development database.
- Adding a CI pipeline.
- Changing dependency versions.
- Changing frontend code.
- Committing or publishing the work.
- Declaring independent acceptance.

---

## 19. Independent Acceptance Review Checklist and Final Status

### 19.1 Reviewer checklist

| # | Check | Evidence |
|---|---|---|
| 1 | Production startup never calls `create_all` | `test_production_startup_does_not_call_create_all`; `init_db.py` |
| 2 | Alembic head is authoritative | `test_alembic_head_is_authoritative`; `assert_schema_at_head` |
| 3 | Missing table/column/index/constraint is detected | Drift tests; `schema_drift` |
| 4 | Incorrect type/nullability/default/PK is detected | Drift tests; `_compare_columns` |
| 5 | Index uniqueness, order, expressions, and predicates are compared | `_compare_indexes`; composite/partial tests |
| 6 | Foreign-key targets and actions are compared | `_compare_foreign_keys` |
| 7 | CHECK constraints are compared | `_compare_check_constraints` |
| 8 | Unsupported dialect/category refuses stamping | `SchemaDrift.is_verifiable`; `verify_schema_matches_metadata` |
| 9 | Failed verification leaves `alembic_version` unchanged | `test_failed_verification_leaves_revision_unchanged` |
| 10 | Unknown revision is refused | `test_stamp_refuses_unknown_revision` |
| 11 | `0019` `family_id` invariant is enforced | `migration_data_violations`; `test_null_family_id_is_detected_by_data_validation` |
| 12 | Default `bootstrap` refuses non-empty databases | `test_existing_database_without_revision_refuses_default_bootstrap` |
| 13 | Adoption requires explicit intent and never repairs | `test_adoption_refuses_missing_index`, `test_adoption_does_not_repair_missing_schema` |
| 14 | Pre-validation occurs before baseline DDL | `test_incomplete_database_unchanged_after_prevalidation` |
| 15 | Startup fails on schema/WAL/seeding/unexpected errors | Four propagation tests; lifespan code |
| 16 | PERF-04 WAL behavior is preserved | `test_perf04_wal_initialization_still_runs` |
| 17 | `0002` is unchanged and `0018 → 0019` is preserved | Hash comparison; migration files |
| 18 | Development database is untouched | Revision and mtime audit |
| 19 | Full validation passes | Section 16 |
| 20 | No Git state was changed | Section 17 |

### 19.2 Reviewer notes

- The working tree is intentionally uncommitted and unstaged.
- The report itself is an untracked file.
- The development database is intentionally left at `0018`.
- The pre-existing `0002` limitation is documented, not hidden.
- PostgreSQL verification should be exercised in a PostgreSQL CI job before production acceptance.

### 19.3 Final status

- **Implementation status: COMPLETE**
- **Automated validation: PASS**
- **Independent PERF-05 acceptance: NOT CLAIMED**
