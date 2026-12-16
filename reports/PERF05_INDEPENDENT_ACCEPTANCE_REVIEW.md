# PERF-05 Independent Acceptance Review

**Project:** ANVAYA NOVA — Bio-Quality Agricultural Intelligence & Post-Harvest Decision Core
**Review target:** PERF-05 — Dual schema management: Alembic plus startup `create_all`
**Repository:** `C:\Users\Dell\New project folder`
**Branch:** `phase5-development`
**HEAD:** `e4c602b9c7f926e5c10f6426e0a3281d5ff7f2c3`
**Protected tag:** `phase4-acceptance-checkpoint` → `e4c602b9c7f926e5c10f6426e0a3281d5ff7f2c3`
**Review date:** 2026-12-07
**Review mode:** Independent, read-only implementation review. No implementation, test, migration, database, or Git state was changed. The only repository file created is this review report.

---

## 1. Executive Summary

The remediation substantially improves schema management. Alembic is now the production schema authority, startup no longer calls `Base.metadata.create_all()`, stamping is guarded by comprehensive structural and data checks, `bootstrap` is restricted to empty databases, `--adopt-existing` is explicit and non-repairing, and the 45 focused tests plus the full backend suite pass.

However, the implementation does not fully meet the stated startup and inconsistency-handling criteria:

1. **High — startup still proceeds after metadata drift at Alembic head.** A missing index, column, or other required object is logged as a warning, then startup continues and seeds data. This directly conflicts with “Startup must fail safely on schema … failures.”
2. **Medium — `manage_db upgrade` reports success on a stamped-but-empty/incomplete database.** It returns exit 0 and prints “upgraded” even when every application table is missing. `verify` catches the same database, but the documented upgrade path does not.
3. **Medium — the `0019_refresh_token_family` data invariant is not enforced at startup or after `upgrade`.** A database at head with `refresh_tokens.family_id = ''` starts successfully, even though the validator reports a violation.

The core stamping, bootstrap, adoption, and migration-backfill logic is sound and well tested. The failures are at the boundaries: what startup tolerates, what `upgrade` reports, and when data invariants are checked. These are material because they can leave an operator or process believing a database is safe when it is not.

**Recommendation: NEEDS REMEDIATION** (detailed in Section 11).

---

## 2. Scope, Method, and Safety

### 2.1 What was reviewed

- The implementation report at `reports/PERF05_REMEDIATION_IMPLEMENTATION_REPORT.md`.
- Actual source code, migrations, tests, README, and the working-tree diff.
- Git, branch, tag, staging, development database, and migration-hash state.
- Isolated temporary SQLite databases for behavioral reproduction.

### 2.2 Method

- Static inspection of every changed PERF-05 file and the relevant unchanged integration points.
- Focused behavioral reproduction in disposable temporary databases outside the repository.
- Independent execution of the 45 focused schema tests and the full backend suite.
- No migrations, bootstrap, or writes were run against `backend/anvaya_nova.db`.

### 2.3 Safety rules honored

- No implementation file, test file, migration, or database in the repository was modified.
- No staging, commit, push, reset, clean, stash, checkout, or branch switch.
- No tag change.
- Temporary databases were created only under `C:\Users\Dell\AppData\Local\Temp\opencode\perf05-review`.
- Test runs used `-p no:cacheprovider` and `PYTHONDONTWRITEBYTECODE=1`; no repository cache files were intentionally written.

---

## 3. Repository and Database Safety Verification

Verified before and after the review:

| Check | Result |
|---|---|
| Branch | `phase5-development` |
| HEAD | `e4c602b9c7f926e5c10f6426e0a3281d5ff7f2c3` |
| Protected tag | Same commit |
| Staged changes | 0 |
| Working-tree entries before this report | 86 (56 modified, 30 untracked) |
| Development DB revision | `0018_market_ingestion_enhancements` |
| Development DB mtime | `2026-11-27T11:49:11.7224928+05:30` (unchanged) |
| `0002_listing_phase321.py` hash | `10ba32b1e64ca51855e7a2abb6713a94562c03c6` |
| `0002` hash at HEAD | Same hash |
| `git diff --check` | Exit 0 |

This review created only:
`reports/PERF05_INDEPENDENT_ACCEPTANCE_REVIEW.md`

The working-tree count after creating this report is expected to be 87 (56 modified, 31 untracked). No staged changes, commits, or database writes were introduced.

---

## 4. Files and Functions Inspected

### 4.1 PERF-05 implementation

| File | Functions / areas inspected |
|---|---|
| `backend/app/database/schema.py` | `SchemaDrift`, `MigrationDataViolation`, `_type_signature`, `_server_default_signature`, `_compare_columns`, `_compare_indexes`, `_compare_unique_constraints`, `_compare_foreign_keys`, `_compare_check_constraints`, `schema_drift`, `verify_schema_matches_metadata`, `migration_data_violations`, `assert_migration_data_invariants`, `database_is_empty`, `stamp_head_after_verification`, `assert_schema_at_head` |
| `backend/scripts/manage_db.py` | `_status`, `_verify`, `_upgrade`, `_stamp_head`, `_bootstrap`, `main` |
| `backend/app/main.py` | `lifespan` and exception propagation |
| `backend/app/database/init_db.py` | WAL initialization, head check, drift warning, seeding |
| `backend/app/database/engine.py` | `create_database_engine`, `initialize_database`, WAL/busy-timeout behavior |
| `backend/tests/test_schema_management.py` | All 45 tests |
| `backend/tests/conftest.py` | Temporary-database isolation and test-only schema creation |
| `backend/alembic/versions/0019_refresh_token_family.py` | Additive column, backfill, NOT NULL, index |
| `backend/alembic/versions/0001_baseline.py` | Baseline `create_all`, additive column backfill |
| `backend/alembic/versions/0002_listing_phase321.py` | Unchanged historical migration |
| `backend/README.md` | Fresh install, upgrade, adoption, stamping, recovery, development DB |
| `reports/PERF05_REMEDIATION_IMPLEMENTATION_REPORT.md` | Claims and evidence reviewed against the code |

### 4.2 Integration points

| File | Reason inspected |
|---|---|
| `backend/app/routes/health.py` | Whether schema drift is surfaced through health |
| `backend/app/database/session.py` | Global engine construction and lazy-connection behavior |
| `backend/app/database/domain/*.py` | Actual types, keys, indexes, constraints, and enums |
| `backend/app/database/domain/enums.py` | Non-native enum configuration and CHECK behavior |
| `backend/alembic/env.py` | Whether Alembic uses the same `DATABASE_URL` as the CLI |
| `pytest.ini`, `.env` | Test environment and absence of a configured `DATABASE_URL` |

---

## 5. Findings

### 5.1 Severity summary

| ID | Finding | Severity | Reproducible |
|---|---|---|---|
| H-01 | Startup continues after metadata drift at Alembic head | **High** | Yes |
| M-01 | `upgrade` returns success on a stamped-but-empty/incomplete database | **Medium** | Yes |
| M-02 | `0019` data invariant is not enforced at startup or after `upgrade` | **Medium** | Yes |
| M-03 | `stamp-head` advances a known-but-behind revision without running migrations | **Medium** | Yes |
| L-01 | `status` exits 0 even when drift/violations exist | **Low** | Yes |
| L-02 | Enum value sets are not verified; no enum CHECK constraints exist | **Low** | Yes (inspection) |
| L-03 | Primary-key comparison checks membership only, not ordering/name | **Low** | No current impact |
| L-04 | Expression-index comparison is untested and may false-positive | **Low** | No current impact |
| L-05 | Regression suite omits several boundary cases | **Medium** | Yes (coverage inspection) |
| L-06 | Working tree includes unrelated Phase 5 changes | **Low** | Yes |

No **Critical** findings were identified.

---

### H-01 — Startup continues after metadata drift at Alembic head

**Severity:** High
**Reproducible:** Yes

**Evidence**

- `backend/app/database/init_db.py:44-55`:
  - `initialize_database(target_engine)` (WAL),
  - `assert_schema_at_head(target_engine)`,
  - `drift = schema_drift(target_engine)`,
  - if `not drift.is_complete`, only `logger.warning(...)`.
- `backend/app/main.py:51-64` re-raises exceptions from `init_db()`, but the drift path does not raise.
- `backend/README.md:166` documents the warning-only behavior.
- `reports/PERF05_REMEDIATION_IMPLEMENTATION_REPORT.md` Section 12.4 also states that drift at head is only a warning.

**Reproduction**

In an isolated temporary database:

1. Create the complete metadata schema.
2. Stamp the verified head.
3. Drop `ix_users_email`.
4. Call `init_db()` with an explicit engine and session factory.

Observed result:

```
WARNING:anvaya_nova_db:Database is at Alembic head but differs from model metadata: missing index: users.ix_users_email
INFO:anvaya_nova_seed:... Reference seeding summary ...
INIT_DB_RESULT=no_exception
```

**Impact**

A database that is at the correct Alembic revision but structurally incomplete can start. Missing columns can cause request-time SQL errors; missing indexes can cause performance regressions; missing constraints can allow invalid data. This directly conflicts with the review criterion:

> Startup must fail safely on schema, WAL, seeding, and unexpected initialization failures.

The behavior is documented, but documentation does not make the startup fail-safe.

**Required remediation**

- Fail startup when `drift.is_complete` is false (for example, call `verify_schema_matches_metadata()` rather than only `schema_drift()`).
- Also fail or refuse startup when `drift.is_verifiable` is false (unsupported dialect or uninspectable category).
- If the development database’s pre-existing drift must remain runnable, use an explicit opt-out environment setting with a loud warning, not the default behavior. Add a regression test that asserts the chosen fail-closed behavior.

---

### M-01 — `upgrade` returns success on a stamped-but-empty/incomplete database

**Severity:** Medium
**Reproducible:** Yes

**Evidence**

- `backend/scripts/manage_db.py:94-99`:

```python
def _upgrade() -> int:
    initialize_database(engine)
    command.upgrade(alembic_config(), "head")
    engine.dispose()
    print(f"upgraded to revision {current_revision(engine)}")
    return 0
```

- No `verify_schema_matches_metadata()` or `assert_migration_data_invariants()` call follows the upgrade.

**Reproduction**

1. Create an isolated SQLite database containing only:
   - `alembic_version` with `version_num = '0019_refresh_token_family'`.
2. Run `python -m backend.scripts.manage_db upgrade` with `DATABASE_URL` pointing at that database.

Observed result:

```
upgraded to revision 0019_refresh_token_family
UPGRADE_EXIT=0
TABLES=['alembic_version']
```

Running `manage_db verify` against the same database correctly returns:

```
schema error: ... missing tables: ai_predictions, audit_logs, ...
VERIFY_EXIT=1
```

**Impact**

An operator following the documented “existing installation upgrade” path can receive a success exit code for a database that has no application schema. Startup will fail later during seeding, but the CLI’s success is misleading and violates the requirement that inconsistent revisions be handled safely.

**Required remediation**

- After `command.upgrade`, run comprehensive schema verification and migration-data validation.
- Return nonzero for a missing/incomplete schema.
- Because the development database has pre-existing drift (`delivery_acknowledgements.updated_at`), distinguish “migration chain completed” from “schema verified” in the output and exit code, or add an explicit `--strict`/`verify` step. Do not silently report success for a structurally empty database.

---

### M-02 — `0019` data invariant is not enforced at startup or after `upgrade`

**Severity:** Medium
**Reproducible:** Yes

**Evidence**

- The validator exists: `backend/app/database/schema.py:697-740` (`migration_data_violations`, `assert_migration_data_invariants`).
- It is called by:
  - `stamp_head_after_verification` (`schema.py:816`),
  - `manage_db _verify` (`manage_db.py:87-91`),
  - `manage_db _bootstrap` adoption (`manage_db.py:129-130`),
  - `manage_db _status` (`manage_db.py:68`).
- It is **not** called by `backend/app/database/init_db.py:44-62` or `manage_db _upgrade` (`manage_db.py:94-99`).

**Reproduction**

In an isolated database at verified head:

1. Insert a user and a refresh token with `family_id = ''`.
2. Call `migration_data_violations()` — it reports the `0019` violation.
3. Call `init_db()`.

Observed result:

```
VIOLATIONS=[('0019_refresh_token_family', 'refresh_tokens.family_id has 1 row(s) without a family identifier; the 0019 backfill has not been applied')]
INIT_DB_RESULT=no_exception
```

**Impact**

The `0019` invariant is enforced when stamping, adopting, or explicitly verifying, but not when the application starts or when the documented `upgrade` command runs. `0019`’s `NOT NULL` constraint prevents nulls, but empty strings remain possible (for example, manual data or an unusual legacy value). A database with empty family IDs can start, weakening refresh-token family semantics.

**Required remediation**

- Call `assert_migration_data_invariants()` in `init_db()` before seeding, or add a startup/health gate.
- Call it after `command.upgrade()` in `manage_db _upgrade`.
- Add regression tests for both paths.

---

### M-03 — `stamp-head` advances a known-but-behind revision without running migrations

**Severity:** Medium
**Reproducible:** Yes

**Evidence**

- `backend/app/database/schema.py:825-836`:

```python
known_revisions = {revision.revision for revision in script.walk_revisions()}
...
if previous is not None and previous not in known_revisions:
    raise SchemaManagementError(...)
if previous != head:
    context.stamp(script, head)
```

- Only **unknown** revisions are rejected. A known revision that is behind head is stamped forward.
- `backend/scripts/manage_db.py:102-105` exposes this through `stamp-head`.
- `backend/README.md:154` documents that an older revision whose schema matches metadata can use `verify` then `stamp-head`.

**Reproduction**

1. Create the complete metadata schema.
2. Stamp `0001_baseline`.
3. Run `manage_db stamp-head`.

Observed result:

```
BEFORE=0001_baseline
stamped 0001_baseline -> 0019_refresh_token_family after comprehensive verification
STAMP_EXIT=0
AFTER=('0019_refresh_token_family',)
```

**Impact**

The command records head without running migrations `0002`–`0018`. In this repository, the only data backfill is `0019` (verified by inspecting the migration chain), and `0019`’s invariant is validated, so the immediate data-loss risk is limited. The design still weakens the distinction between “recover a missing revision row” and “advance a known older revision,” and future data migrations would require new validators or could be skipped.

**Required remediation**

- Reject `previous` values that are known but not equal to head, and direct the operator to `upgrade`.
- Or require an explicit `--force-behind` flag that runs all known data validators and documents the skipped migrations.
- Add a regression test for the chosen behavior.

---

### L-01 — `status` exits 0 even when drift/violations exist

**Severity:** Low
**Reproducible:** Yes

**Evidence**

- `backend/scripts/manage_db.py:64-84` prints the revision, drift, and data invariants, then returns `0` unconditionally.

**Reproduction**

An isolated database with only a `users` table produced 36 missing tables and multiple missing columns/indexes; `status` still exited `0`:

```
schema: missing tables: ai_predictions, ...
STATUS_EXIT=0
```

**Impact**

Scripts or operators may treat `status` as a health gate. `verify` is the strict gate, but the exit code is inconsistent with the reported condition.

**Required remediation**

Return nonzero when `not drift.is_complete` or data violations exist, or explicitly document `status` as informational and reserve exit codes for `verify`.

---

### L-02 — Enum value sets are not verified; no enum CHECK constraints exist

**Severity:** Low
**Reproducible:** Yes (inspection)

**Evidence**

- `backend/app/database/schema.py:152-158` maps any non-native `sa.Enum` to `("string", length)`.
- `backend/app/database/domain/enums.py:22-31` constructs `sa.Enum(... native_enum=False, length=...)` without `create_constraint=True`.
- Introspection shows `create_constraint=False` for every enum column and no CHECK constraints on `users`:
  - `users.role`: `native=False`, `length=16`, `create_constraint=False`
  - `CHECK CONSTRAINTS (users, refresh_tokens, buyer_offers): users: []`

**Impact**

A plain `VARCHAR(16)` would satisfy the type signature for `users.role`. Because the current DDL is already `VARCHAR(16)` without a CHECK, this is a semantic gap rather than a structural difference. Enum values are enforced only by application code.

**Required remediation**

Compare `Enum` names/values where available, or enable `create_constraint=True` and verify the generated CHECK. Document the limitation if neither is desired.

---

### L-03 — Primary-key comparison checks membership only, not ordering/name

**Severity:** Low
**Reproducible:** No current impact

**Evidence**

- `backend/app/database/schema.py:317-348` builds a **set** of primary-key columns and compares each metadata column’s `primary_key` flag against set membership.
- It does not compare the PK constraint name or the ordered column list.
- The current metadata has only single-column `id` primary keys (verified by searching `primary_key=True` in `backend/app/database/domain/*.py`), so no composite PK is currently affected.

**Impact**

A future composite primary key with the same columns in a different order or with a different name would pass verification.

**Required remediation**

Compare `inspector.get_pk_constraint(table)` name and ordered `constrained_columns` against the metadata PK. Add a composite-PK regression test when one is introduced.

---

### L-04 — Expression-index comparison is untested and may false-positive

**Severity:** Low
**Reproducible:** No current impact

**Evidence**

- `backend/app/database/schema.py:385-393` (`_db_index_expressions`) falls back to `""` for `None` column names when the inspector does not expose expression SQL.
- No expression indexes exist in the current metadata; only partial unique indexes exist (`uq_offer_active_pending`, `uq_offer_accepted` in `backend/app/database/domain/commerce.py:142-153`).
- The partial-predicate comparison itself was independently verified: changing `WHERE status = 'pending'` to `WHERE status = 'cancelled'` produced an `index definition mismatch` with both predicates shown.

**Impact**

Future expression indexes could be refused as mismatches on dialects that do not expose expressions, or compared weakly. No current schema has this feature.

**Required remediation**

Add a dialect-aware expression-index test, or explicitly mark expression indexes as unverifiable on dialects that cannot expose them.

---

### L-05 — Regression suite omits several boundary cases

**Severity:** Medium
**Reproducible:** Yes (coverage inspection)

**Evidence**

The 45 tests in `backend/tests/test_schema_management.py` cover the main structural and stamping scenarios, but do not cover:

- startup behavior when the database is at head **with drift** (`test_production_startup_does_not_call_create_all`, lines 160-176, uses a complete schema);
- `upgrade` on a stamped-but-empty/incomplete database (the behavior in M-01);
- `0019` data validation during `init_db`/`upgrade` (the behavior in M-02);
- `stamp-head` on a known-but-behind revision (M-03);
- foreign-key action mismatch (`ON DELETE`/`ON UPDATE`);
- a unique index changed to non-unique;
- a partial-index predicate mismatch (independently verified manually, but not in the suite);
- enum value/CHECK drift;
- unsupported-dialect refusal.

**Impact**

The suite proves the covered safeguards but allowed H-01, M-01, and M-02 to pass. It is strong evidence for the implemented core, not sufficient evidence for the full acceptance criteria.

**Required remediation**

Add the missing tests, at minimum for H-01, M-01, M-02, and M-03, and assert the documented behavior explicitly.

---

### L-06 — Working tree includes unrelated Phase 5 changes

**Severity:** Low
**Reproducible:** Yes

**Evidence**

- The working tree contains 56 modified and 30 untracked entries before this report.
- `backend/app/main.py:77-80` contains an `UploadSizeLimitMiddleware` addition unrelated to PERF-05.
- `.env.example` carries unrelated configuration changes.
- The implementation report acknowledges that these are pre-existing working-tree changes.

**Impact**

Acceptance must be scoped to PERF-05 files and behavior. Unrelated changes could confound review or make a future commit unsafe if staged indiscriminately.

**Required remediation**

No PERF-05 code change is required. Ensure the independent acceptance record clearly identifies the PERF-05 files and does not imply that unrelated working-tree changes were reviewed or accepted.

---

## 6. Assessment of the 45 Regression Tests

### 6.1 Test design

- Isolated temporary SQLite databases under pytest `tmp_path`.
- Test-only `Base.metadata.create_all()` in `backend/tests/conftest.py:41-45`; production startup never uses it.
- CLI behavior exercised through subprocesses with an explicit `DATABASE_URL`.
- Schema mutations applied to reflected temporary tables.
- Startup propagation tested via the real `main_module.lifespan` using `asyncio.run`, avoiding a second `TestClient`.

### 6.2 Coverage summary

| Area | Tests | Result |
|---|---|---|
| Production startup / Alembic authority / status | 13 | Pass |
| Structural drift detection (table, column, index, unique, FK, CHECK, type, nullability, default, composite index, extra objects) | 12 | Pass |
| Stamping refusal and data invariants | 7 | Pass |
| Bootstrap and adoption safety | 7 | Pass |
| Startup failure propagation | 6 | Pass |
| **Total** | **45** | **Pass** |

Independent result:

```
45 passed, 1 warning in 105.87s
```

The warning is the pre-existing `StarletteDeprecationWarning` about `httpx` with `starlette.testclient`.

### 6.3 What the tests prove

- Production startup does not call `create_all`/`drop_all`.
- Alembic head is authoritative for the tested fixture.
- Missing tables, columns, indexes, unique constraints, foreign keys, CHECK constraints, types, nullability, and defaults are detected.
- Stamping refuses incomplete schemas, unknown revisions, and failed data invariants, and leaves `alembic_version` unchanged on failure.
- Default `bootstrap` refuses non-empty databases and pre-validates before DDL.
- `--adopt-existing` refuses incomplete schemas and does not repair them.
- Startup re-raises schema, WAL, seeding, and unexpected initialization exceptions.

### 6.4 What the tests do not prove

- That startup fails on metadata drift at head (H-01). The startup test uses a complete schema.
- That `upgrade` refuses a stamped-but-empty/incomplete database (M-01).
- That the `0019` invariant is enforced at startup or after `upgrade` (M-02).
- That `stamp-head` refuses a known-but-behind revision (M-03).
- FK action, unique-uniqueness, partial-predicate, and enum-value drift.
- Unsupported-dialect refusal.

An exploratory background run with an explicit external `DATABASE_URL` timed out; reruns with the documented environment (no `DATABASE_URL`) and targeted startup tests with an explicit `DATABASE_URL` passed. I did not classify this as a product finding because it was not reproducible under the documented command, but it is a test-harness observation worth tracking.

---

## 7. Full-Suite Evidence

Independent execution:

| Check | Command | Result |
|---|---|---|
| Focused schema tests | `pytest backend/tests/test_schema_management.py -q -p no:cacheprovider` | **45 passed** in 105.87s |
| Focused first group | 13 authority/startup tests | **13 passed** in 40.18s |
| Focused startup group | 6 startup tests, with explicit `DATABASE_URL` | **6 passed** in 16.04s |
| Full backend suite | `pytest backend/tests -q -p no:cacheprovider` | **554 passed, 1 skipped** in 323.54s |

The full-suite result matches the implementation report’s claim (554 passed, 1 skipped). One pre-existing deprecation warning was observed. No backend regression was found.

The frontend suite, TypeScript check, and production build were not rerun because PERF-05 changes are backend-only and those results do not affect this finding set. The implementation report’s frontend/build evidence was inspected but not independently reproduced.

---

## 8. Migration and Data Integrity

### 8.1 `0018 → 0019`

- `backend/alembic/versions/0019_refresh_token_family.py` has `down_revision = "0018_market_ingestion_enhancements"`.
- It adds `family_id` only when absent, backfills every `NULL` per user, enforces `NOT NULL`, and creates `ix_refresh_tokens_family_id` when absent.
- `test_supported_upgrade_preserves_existing_rows` creates a legacy `0018` row and verifies that `id`, `user_id`, `jti`, and `token_fingerprint` survive, and that `family_id` starts with `legacy-1-`.
- The migration chain was inspected for data operations: only `0019` performs a data backfill. Other migrations are DDL/additive.

### 8.2 `0002`

- `git hash-object` for `backend/alembic/versions/0002_listing_phase321.py` equals the HEAD blob hash.
- `git diff` for the file is empty.
- The pre-existing `CircularDependencyError` is surfaced by `manage_db upgrade` and is not concealed.

### 8.3 Revision handling

| State | Behavior | Assessment |
|---|---|---|
| Unknown revision | Stamping refuses; `status` reports it | Correct |
| No revision | Startup fails with actionable bootstrap/adopt/upgrade guidance | Correct |
| Behind head | Startup fails; `upgrade` is the documented path | Correct |
| Stamped head, incomplete schema | `verify` fails, startup only warns | **H-01/M-01 gap** |
| Known-but-behind, complete schema | `stamp-head` advances to head | **M-03 risk** |
| Head with empty `family_id` | Startup proceeds | **M-02 gap** |

---

## 9. Startup and Schema Authority

### 9.1 What works

- `backend/app/database/init_db.py:44-45` calls `initialize_database` and `assert_schema_at_head` before seeding.
- Production startup does not call `Base.metadata.create_all()`; the test `test_production_startup_does_not_call_create_all` asserts this by source inspection and monkeypatching.
- Startup never stamps or migrates.
- `backend/app/main.py:51-64` re-raises initialization exceptions with the original traceback.
- WAL and busy timeout are preserved (`test_perf04_wal_initialization_still_runs`).
- Alembic env uses the same `settings.DATABASE_URL` (`backend/alembic/env.py:32`), so pre-validation and DDL target the same database.

### 9.2 What does not

- `init_db.py:47-55` treats structural drift at head as a warning. This is the H-01 failure.
- `init_db.py:44-62` does not validate migration data invariants. This is the M-02 failure.
- `health.py:18-28` only checks `SELECT 1`; it does not report schema drift. A drift-warning startup therefore appears “healthy” at `/api/v1/health`.

---

## 10. Limitations and Residual Risks

| Limitation / risk | Assessment |
|---|---|
| PostgreSQL runtime not exercised | The verifier supports `sqlite` and `postgresql`, and normalizes PostgreSQL casts, but only SQLite was executed. Autoincrement and some inspector behaviors remain unverified. |
| SQLite DDL is non-transactional | A mid-bootstrap failure can leave a partial database. Recovery is documented; no automatic rollback exists. |
| Enum semantics | Enum values are not verified and no enum CHECK constraints exist (L-02). |
| Composite PK ordering | Not compared (L-03); no current composite PK. |
| Expression indexes | Not exercised (L-04); no current expression index. |
| Dev database drift | `backend/anvaya_nova.db` remains at `0018` with pre-existing drift; it was not modified. |
| `0002` fresh-install limitation | `alembic upgrade head` cannot build a fresh SQLite database from zero; `bootstrap` is the documented path. |
| No CI workflow change | The checks are reproducible manually but not enforced by a pipeline in this change. |
| Unrelated working-tree changes | 56 modified / 30 untracked before this report; PERF-05 acceptance must be scoped. |
| Startup fail-open on drift | The main residual risk; see H-01. |
| `upgrade` false success | The main CLI residual risk; see M-01. |

---

## 11. Recommendation

The core remediation is well designed and the 45 focused tests plus the full backend suite pass. The stamping, bootstrap, adoption, and `0019` backfill logic are sound.

The material findings are boundary failures:

- startup tolerates schema drift at head (H-01);
- `upgrade` reports success on a stamped-but-empty/incomplete database (M-01);
- the `0019` data invariant is not enforced at startup or after `upgrade` (M-02).

These should be fixed before independent acceptance. They are not cosmetic: they allow an operator or process to proceed with a database that the acceptance criteria say must fail or be reported as unhealthy.

**NEEDS REMEDIATION**
