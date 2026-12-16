# PERF-05 Round 2 — Independent Acceptance Review

**Review type:** Independent, read-only acceptance review (round 2)
**Project:** ANVAYA NOVA — `C:\Users\Dell\New project folder`
**Branch:** `phase5-development`
**HEAD:** `e4c602b9c7f926e5c10f6426e0a3281d5ff7f2c3`
**Date:** 2026-12-07
**Reviewer posture:** No implementation, test, migration, or database was modified. All executable probes ran against isolated temporary SQLite databases under `%TEMP%`. No staging, commit, push, reset, clean, stash, branch switch, or tag change was performed.

---

## 1. Executive Summary

The four findings from the prior independent review — **H-01, M-01, M-02, M-03** — are genuinely remediated. I reproduced each one against isolated databases by exercising the real code paths (`init_db`, `manage_db upgrade`, `stamp_head_after_verification`, `bootstrap --adopt-existing`) rather than trusting the implementation reports:

| Prior finding | Independent result | Status |
|---|---|---|
| **H-01** startup tolerates drift at head | `init_db` raises `SchemaVerificationError` naming `ix_users_email`; seeding is **not** reached; revision unchanged | **REMEDIATED** |
| **M-01** `upgrade` falsely reports success | stamped-empty, stamped-behind, empty, and head-with-drift all exit `1` with **no** success text; a real `0018 → 0019` upgrade exits `0`, verifies, and backfills a valid `legacy-1-*` family | **REMEDIATED** (with a new boundary defect, below) |
| **M-02** `0019` family invariant unenforced | validator accepts `fam_<32hex>` / `legacy-<uid>-<32hex>` and rejects null/empty/malformed/wrong-owner/uppercase; startup, upgrade, stamp, and adoption all enforce it | **REMEDIATED** |
| **M-03** unsafe `stamp-head` | known-behind and unknown revisions refused with revision unchanged; unversioned drift fails with no `alembic_version`; unversioned valid schema and adoption stamp only after full verification | **REMEDIATED** |

The additional verification categories required by the review (composite primary-key order/name, expression indexes, enum VARCHAR contract, unique constraints, foreign-key actions, partial-index predicates, defaults/nullability, unsupported dialect) are implemented and behave correctly in isolated probes. The documented limitations are mostly acceptable, with one stale docstring and an unexercised PostgreSQL path.

However, the round-2 `upgrade` pre-check introduces **one new material defect**. A database stamped at a legitimate below-head revision whose pending migrations create tables (any revision ≤ `0016_farmer_storage_records`) is refused because the pre-check compares the live schema against **full head metadata** and rejects *any* missing table. The tables `provenance_metadata` (created by `0017`), `farmer_storage_records`/`storage_protocols` (created by `0016`), the B2C tables (created by `0015`), and delivery acknowledgements (created by `0010`) are exactly the tables that do **not** exist yet at those revisions. The result is that the documented `manage_db upgrade` recovery path is unusable for a broad revision range, and the error message misdirects the operator to "restore it from backup or rebuild it."

This defect is fail-safe (no writes, no data loss) but it is a functional regression of the very command being remediated, and it contradicts the README and the module docstring.

**Regression evidence:** the 69-case PERF-05 schema suite passes, and the full backend suite reconciles to **578 passed, 1 skipped** across per-file batches. SEC-01/02/04/06 and PERF-01/02/04/06 suites pass.

### Final recommendation

**NEEDS REMEDIATION**

The prior findings are closed, but the new `upgrade` pre-check defect is a material boundary failure in the schema-management authority under review. It should be corrected (and covered by a regression test) before independent acceptance.

---

## 2. Repository and Database Safety Verification

Verified before the review and re-verified after all probes were executed:

| Check | Observed | Expected | Result |
|---|---|---|---|
| Branch | `phase5-development` | `phase5-development` | ✅ |
| HEAD | `e4c602b9c7f926e5c10f6426e0a3281d5ff7f2c3` | unchanged | ✅ |
| Protected tag `phase4-acceptance-checkpoint` | `e4c602b9c7f926e5c10f6426e0a3281d5ff7f2c3` | matches HEAD | ✅ |
| Staged changes | `0` | `0` | ✅ |
| Working-tree entries | `88` (56 modified, 32 untracked) | round-2 claim: 88 (56/32) | ✅ |
| Development DB revision | `0018_market_ingestion_enhancements` | unchanged | ✅ |
| Development DB mtime | `2026-11-27T11:49:11.7224928+05:30` | unchanged | ✅ |
| `0002_listing_phase321.py` working hash | `10ba32b1e64ca51855e7a2abb6713a94562c03c6` | matches HEAD | ✅ |
| `0002_listing_phase321.py` HEAD hash | `10ba32b1e64ca51855e7a2abb6713a94562c03c6` | — | ✅ |
| `git diff --check` | exit `0` | exit `0` | ✅ |

The development database was opened **read-only** (`file:backend/anvaya_nova.db?mode=ro`) only to read its revision. No bootstrap, adoption, upgrade, or stamping command was run against it. All probes used fresh databases under `%TEMP%\perf05_*`.

> The review report itself is a new untracked file, so the working tree becomes 89 entries (56 modified, 33 untracked) after this report is written; this is expected and is not a source change.

---

## 3. Files and Functions Inspected

### Schema authority and startup
- `backend/app/database/schema.py` — `SchemaDrift` (`missing_tables`, `is_complete`, `is_verifiable`, `describe`), `schema_drift`, `_compare_columns`, `_compare_indexes`, `_compare_unique_constraints`, `_compare_foreign_keys`, `_compare_check_constraints`, `_type_signature`, `_fk_signature`, `_normalize_fk_action`, `is_valid_family_id`, `migration_data_violations`, `assert_migration_data_invariants`, `_stamp_head_after_verification`, `stamp_head_after_verification`, `stamp_head_after_bootstrap_verification`, `current_revision`, `head_revision`, `known_revisions`, `database_is_empty`.
- `backend/app/database/init_db.py` — `init_db` (WAL activation → schema verification → seeding), fail-closed error propagation.
- `backend/app/database/engine.py` — `create_database_engine`, `initialize_database` (WAL serialization across threads/processes, busy timeout, retry).
- `backend/app/main.py` — `lifespan` re-raises initialization failure.
- `backend/scripts/manage_db.py` — `_upgrade`, `_status`, `_verify`, `_bootstrap`, `main`.

### Migration and domain contracts
- `backend/alembic/versions/0001_baseline.py` (`Base.metadata.create_all` baseline), `0002_listing_phase321.py` (hash-verified), `0010_delivery_acknowledgements.py`, `0015_b2c_direct_selling.py`, `0016_farmer_storage_records.py`, `0017_provenance_metadata.py`, `0018_market_ingestion_enhancements.py`, `0019_refresh_token_family.py`.
- `backend/app/database/domain/identity.py` — `RefreshToken.family_id` (`String(64)`, `nullable=False`).
- `backend/app/database/domain/enums.py` — `enum_col` (`native_enum=False`, `validate_strings=True`).
- `backend/app/core/security.py` — `new_refresh_family_id`, `create_refresh_token`.
- `backend/app/services/auth_service.py` — `_family_for_refresh`, rotation, replay rejection.

### Tests and documentation
- `backend/tests/test_schema_management.py` (66 test functions, 69 collected cases), `test_refresh_token_family.py`, `test_config_security.py`, `test_sqlite_concurrency.py`, `test_upload_limit.py`, `test_vision_auth.py`, `test_settlements.py`, `test_market_query_optimization.py`, `test_perf02_pagination.py`, `test_phase4_acceptance_audit.py`, `conftest.py`.
- `backend/README.md` (schema-management operations), `reports/PERF05_INDEPENDENT_ACCEPTANCE_REVIEW.md`, `reports/PERF05_REMEDIATION_IMPLEMENTATION_REPORT.md`, `reports/PERF05_REMEDIATION_ROUND2_REPORT.md`.

---

## 4. Reproduction Evidence

All probes were run with the project virtualenv against isolated temporary databases. The harnesses are at:
- `%TEMP%\opencode\perf05-review\acceptance_probe.py`
- `%TEMP%\opencode\perf05-review\extra_probe.py`
- `%TEMP%\opencode\perf05-review\upgrade_precheck_probe.py`

### 4.1 H-01 — startup drift fails closed

Dropped `ix_users_email` on a complete head database, then called the real `init_db` with a sentinel replacing `seed_reference_data`:

```
H01=SchemaVerificationError
H01_MENTIONS_INDEX=True
H01_SEED_CALLED=False
H01_REVISION_UNCHANGED=True
```

Startup raises before seeding and does not advance the revision. Additional startup paths were also checked: below-head refusal, unstamped refusal, WAL failure propagation, inspector failure propagation, and seeding-failure propagation are all covered by passing tests.

### 4.2 M-02 — family invariant

```
M02_VALID_FAM=True
M02_VALID_LEGACY=True
M02_NULL=False
M02_EMPTY=False
M02_MALFORMED=False
M02_WRONG_OWNER=False
M02_UPPERCASE=False
M02_STARTUP_EMPTY=SchemaVerificationError
M02_VIOLATIONS_EMPTY=True
M02_STARTUP_MALFORMED=SchemaVerificationError
M02_VIOLATIONS_MALFORMED=True
M02_STARTUP_VALID=ok
M02_VALID_VIOLATIONS=()
M02_UPGRADE_EXIT=1
M02_UPGRADE_NO_SUCCESS=True
```

`legacy-<uid>-<32 hex>` and `fam_<32 hex>` are accepted; null, empty, malformed, wrong-owner, and uppercase forms are rejected. Startup and upgrade enforce the same contract. The SEC-04 refresh-token suite passes independently.

### 4.3 M-03 — stamping and adoption

```
M03_KNOWN_BEHIND=refused
M03_KNOWN_BEHIND_REV=0001_baseline
M03_UNKNOWN=refused
M03_UNKNOWN_REV=9999_future
M03_UNVERSIONED_VALID_EXIT=0
M03_UNVERSIONED_VALID_REV=0019_refresh_token_family
M03_UNVERSIONED_DRIFT_EXIT=1
M03_UNVERSIONED_DRIFT_NO_VERSION_TABLE=True
M03_ADOPT_VALID_EXIT=0
M03_ADOPT_VALID_REV=0019_refresh_token_family
M03_ADOPT_VALID_DATA=user42@example.com
M03_ADOPT_BAD_EXIT=1
M03_ADOPT_BAD_NO_VERSION_TABLE=True
```

A known-but-behind or unknown revision is refused with the revision unchanged. Ordinary `stamp-head` cannot skip pending migrations. Unversioned drift fails without writing `alembic_version`. Valid adoption stamps head only after full verification and preserves data.

### 4.4 M-01 — upgrade validation

```
M01_STAMPED_EMPTY_EXIT=1
M01_STAMPED_EMPTY_NO_SUCCESS=True
M01_STAMPED_EMPTY_MISSING_TABLES=True
M01_STAMPED_BEHIND_EXIT=1
M01_HEAD_DRIFT_EXIT=1
M01_HEAD_DRIFT_NO_SUCCESS=True
M01_EMPTY_EXIT=1
M01_VALID_UPGRADE_EXIT=0
M01_VALID_UPGRADE_SUCCESS=True
M01_VALID_UPGRADE_REV=0019_refresh_token_family
M01_VALID_UPGRADE_FAMILY_VALID=True
```

The false-success behavior of the original finding is gone, and a genuine `0018 → 0019` upgrade succeeds and backfills a valid legacy family.

### 4.5 Additional verification categories

```
PK_ORDER_DETECTED=True
PK_NAME_DETECTED=True
PARTIAL_PREDICATE_DETECTED=True
FK_ACTION_DETECTED=True
MISSING_UNIQUE_DETECTED=True
NULLABILITY_DETECTED=True
DEFAULT_DETECTED=True
ENUM_NATIVE=False
ENUM_CREATE_CONSTRAINT=False
ENUM_SIGNATURE=('string', 16)
USERS_CHECK_CONSTRAINTS=0
EXPR_INDEX_UNVERIFIABLE=True
EXPR_UNSUPPORTED_CHECKS=["dialect 'sqlite' cannot expose expression indexes; table 'expr' declares one and cannot be verified"]
UNSUPPORTED_DIALECT_UNVERIFIABLE=True
```

Composite primary-key order and name, partial-index predicate, foreign-key `ON DELETE`, missing unique constraints, nullability, and server defaults are all detected. SQLite expression indexes are fail-closed, and an unsupported dialect is fail-closed. The enum column is a non-native `VARCHAR(16)` with no database CHECK constraint (confirmed: `users` has zero CHECK constraints).

### 4.6 New finding — `upgrade` pre-check over-rejects a legitimate below-head database

Constructed a database with the full head schema **minus `provenance_metadata`** (the table created by migration `0017`), stamped at `0016_farmer_storage_records`, then ran the real CLI:

```
$ python -m backend.scripts.manage_db upgrade
EXIT=1
REVISION_AFTER=0016_farmer_storage_records
PROVENANCE_TABLE_PRESENT_AFTER=False
REFUSED_MISSING_TABLES=True
REFUSED_PROVENANCE=True
PRINTED_SUCCESS=False

schema error: Database records revision '0016_farmer_storage_records' but is missing
application tables: provenance_metadata. Refusing to upgrade an inconsistent database;
restore it from backup or rebuild it.
```

A real database stamped at `0016` legitimately lacks `provenance_metadata`; migration `0017` is precisely the pending migration that creates it. The command refuses before running it and advises restoring or rebuilding a perfectly consistent database.

---

## 5. Findings

Severity scale: **Critical** (data loss / corruption / security bypass), **High** (documented safety-critical behavior broken), **Medium** (incorrect behavior with a safe failure or workaround), **Low** (documentation, latent, or cosmetic).

### F-01 — High — `upgrade` pre-check refuses legitimate databases whose pending migrations create tables

**Location:** `backend/scripts/manage_db.py` → `_upgrade()`:

```python
drift = schema_drift(engine)
if not drift.is_verifiable:
    ...
if drift.missing_tables:
    raise SchemaManagementError(
        f"Database records revision {current!r} but is missing application "
        f"tables: {', '.join(drift.missing_tables)}. Refusing to upgrade an "
        "inconsistent database; restore it from backup or rebuild it."
    )
```

`schema_drift` computes `missing_tables = metadata_tables - db_tables` against the **full head metadata** (`backend/app/database/schema.py:644`). It has no notion of the schema expected at `current`.

**Why it is wrong:** the comment above the check says "Columns and indexes may legitimately be added by pending migrations, so only missing tables are rejected here." But tables are *also* legitimately created by pending migrations:

- `0010_delivery_acknowledgements` → `op.create_table(...)`
- `0015_b2c_direct_selling` → two `op.create_table(...)`
- `0016_farmer_storage_records` → two `op.create_table(...)`
- `0017_provenance_metadata` → `op.create_table(...)`

Any database stamped before the revision that creates one of these tables is refused. The last such table is created by `0017`, so **every legitimate database stamped at `0016` or earlier is blocked**. The dev database is at `0018`, which is why the current checkout does not surface the bug in day-to-day operation; the defect appears the moment a database from a prior release (or an intermediate Revision) is upgraded.

**Impact:** the documented recovery path — "Databases that already record a known revision below head must use `manage_db upgrade`" (`backend/README.md`) — is unavailable for that range. The error text actively recommends destructive recovery ("restore it from backup or rebuild it") for a consistent database. This is a regression introduced by the round-2 pre-check, not a pre-existing limitation, and it is not disclosed in Section 13 of the round-2 report.

**Why not Critical:** the failure is fail-safe. No migration runs, the revision is unchanged, and no data is touched. Practical exposure is limited to databases created by releases at or below `0016`; the current development database is at `0018`.

**Suggested remediation (not implemented by this review):** make the pre-check revision-aware — reject only missing tables that should already exist at `current` (i.e., whose creating revision is an ancestor of `current`), or drop the table pre-check and rely on the mandatory post-migration verification, which already rejects a truly empty/inconsistent database. Add a regression test that stamps a complete `0016`-shaped schema and asserts `upgrade` succeeds and creates `provenance_metadata`.

**Test gap that allowed it:** `test_upgrade_rejects_stamped_behind_empty_database` uses a completely empty schema stamped at `0018` (genuinely inconsistent). No test covers a legitimate below-head schema whose only "missing" tables are created by pending migrations.

### L-A — Low — `enums.py` docstring claims a CHECK constraint that does not exist

`backend/app/database/domain/enums.py` states that enums are stored in a portable VARCHAR with a CHECK constraint. Introspection shows `native_enum=False`, `create_constraint=False`, `VARCHAR(16)`, and **zero** CHECK constraints on `users`. The round-2 report correctly documents the real contract (application-enforced VARCHAR), but the source docstring is stale and misleading. Documentation-only; no behavior change requested.

### L-B — Low — Latent `legacy-<uid>` fallback does not satisfy the validator

`auth_service._family_for_refresh` returns `f"legacy-{record.user_id}"` when `stored is None`. That string lacks the `-<32 hex>` suffix required by `is_valid_family_id` and would fail post-migration validation. It is unreachable at head because `refresh_tokens.family_id` is `NOT NULL` (`identity.py`), and a pre-`0019` database cannot start (schema verification fails). Latent only; worth aligning for defense in depth.

### L-C — Low — One monolithic full-suite run timed out once, but did not reproduce

One monolithic `pytest backend/tests` run exceeded the 1800 s limit with buffered output and left no orphaned Python processes. Per-file batches completed normally and reconciled exactly to the reported totals. A verbose monolithic re-run then completed cleanly: **578 passed, 1 skipped, 3 warnings in 440.06 s (7:20), exit 0** (Section 6.4). The timeout therefore did not reproduce and is treated as a transient test-harness/timing anomaly, not a product defect. The subprocess-spawning CLI tests are the plausible trigger; a CI watchdog is advisable but not an acceptance blocker.

---

## 6. Regression Assessment

### 6.1 PERF-05 suite

`backend/tests/test_schema_management.py` contains 66 test functions collected as **69 cases**, covering real CLI subprocesses and real databases rather than helper-only unit tests. Representative failure-path coverage:

- startup: `test_init_db_rejects_metadata_drift_at_head`, `test_init_db_rejects_unstamped_database`, `test_lifespan_propagates_schema_verification_error`, `test_init_db_propagates_seeding_failure`, `test_init_db_propagates_wal_initialization_failure`;
- drift detection: missing/extra table, missing column, wrong type, wrong nullability, missing server default, missing/composite index, missing unique constraint, missing FK, missing CHECK, composite PK order/name, expression-index signatures;
- stamping/adoption: known-behind refusal, unknown revision, unversioned drift, complete adoption, adoption refusal without repair, revision-unchanged-on-failure;
- upgrade: stamped-empty, stamped-behind-empty, unversioned non-empty, empty, head-with-drift, post-verification failure without false success, invalid family at head;
- data invariant: null/invalid family rejection and valid acceptance.

Result: **69 passed** in 180.76 s.

### 6.2 Full backend suite (per-file batches, reconciled)

| Batch | Files | Result |
|---|---|---|
| PERF-05 | `test_schema_management.py` | 69 passed |
| SEC/PERF critical | `test_refresh_token_family`, `test_config_security`, `test_sqlite_concurrency`, `test_upload_limit`, `test_vision_auth`, `test_settlements`, `test_market_query_optimization`, `test_phase4_acceptance_audit` | 157 passed, 1 skipped |
| Backend B | `test_api`, `test_auth`, `test_b2c`, `test_buyer_approval`, `test_comparison`, `test_contracts`, `test_crop_knowledge`, `test_decision`, `test_decision_support`, `test_deliveries` | 182 passed |
| Backend C | `test_industries`, `test_listings`, `test_market_ingestion`, `test_offers`, `test_perf02_pagination`, `test_post_harvest`, `test_procurement`, `test_provenance`, `test_quality_persistence`, `test_value_addition`, `test_vision` | 170 passed |
| **Total** | | **578 passed, 1 skipped** |

The batch total reconciles exactly to the reported `578 passed, 1 skipped`. The single skip is the platform-dependent dev-secret file-permission test in `test_config_security.py`.

### 6.4 Monolithic full-suite re-run (reproducibility check)

A single verbose `pytest backend/tests -v` run was executed to determine whether the earlier 1800 s timeout was reproducible:

```
=========== 578 passed, 1 skipped, 3 warnings in 440.06s (0:07:20) ============
FULL_EXIT=0
```

The monolithic run completed in 7:20 with the same `578 passed, 1 skipped` total and exited `0`. The earlier timeout did **not** reproduce; per-file batches and the monolithic run agree exactly. This supports treating the timeout as a transient harness/timing anomaly rather than a product or test-correctness defect, though it remains an unresolved CI-reliability observation.

### 6.3 Previously accepted features

| Area | Covering suite(s) | Result |
|---|---|---|
| SEC-01 (vision authn/authz) | `test_vision_auth.py` | pass |
| SEC-02 (settlement payment separation) | `test_settlements.py` | pass |
| SEC-04 (refresh-token families/rotation/replay) | `test_refresh_token_family.py` | pass |
| SEC-06 (DEBUG parsing, production SECRET_KEY) | `test_config_security.py` | pass |
| PERF-01 (market query optimization) | `test_market_query_optimization.py` | pass |
| PERF-02 (pagination) | `test_perf02_pagination.py` | pass |
| PERF-04 (SQLite WAL / concurrency) | `test_sqlite_concurrency.py`, `test_perf04_wal_initialization_still_runs` | pass |
| PERF-06 (upload limit) | `test_upload_limit.py` | pass |
| PERF-03 (frontend code splitting) | frontend/build concern; outside this backend change surface | not affected |

No regression was observed in the accepted backend features. The `0019` migration is additive and the SEC-04 suite independently exercises legacy-token acceptance, family binding, rotation, replay detection, and the backfill.

---

## 7. Assessment of Documented Limitations (Round 2, Section 13)

| Limitation | Assessment |
|---|---|
| SQLite DDL is not transactional | **Acceptable.** Inherent to SQLite; `upgrade` validates before/after, exits nonzero, and never prints success. Documented and tested. |
| Expression indexes unverifiable on SQLite | **Acceptable.** Fail-closed; no expression index exists in current metadata. |
| Enum value sets application-enforced | **Acceptable as a structural contract**, but see **L-A**: the `enums.py` docstring still claims a CHECK constraint. |
| PostgreSQL not exercised | **Acceptable only as an explicit limitation.** The verifier supports it, but only SQLite was validated. A PostgreSQL CI job is recommended before production acceptance. |
| Dev DB intentionally at `0018` with pre-existing drift | **Acceptable.** Verified unchanged (revision and mtime). Fail-closed startup is the intended behavior; the DB must be explicitly upgraded/repaired. |
| Behind-but-drifted `upgrade` advances revision before failing post-check | **Acceptable.** Consequence of non-transactional DDL; documented and covered by a test. |
| Missing boundary tests for FK actions, unique→non-unique, partial predicates, unsupported dialect | **Acceptable gap**, and this review independently verified the verifier code handles these categories. Tests would still be desirable. |

The documented limitations are reasonable, with the exception that they do not disclose **F-01**, which is a defect rather than an accepted limitation.

---

## 8. Remaining Limitations

1. **F-01 remains open** and is the blocking item: `manage_db upgrade` refuses legitimate below-head databases whose pending migrations create tables (revisions ≤ `0016`).
2. PostgreSQL verification is unexercised; SQLite is the only validated dialect.
3. The enum `CHECK`-constraint docstring (L-A) and the latent `legacy-<uid>` fallback (L-B) are minor and non-blocking.
4. The monolithic full-suite timeout (L-C) is not a product defect but is an unresolved CI reliability observation.
5. The development database remains intentionally at `0018` and will fail closed at startup until explicitly upgraded and repaired.

---

## 9. Final Recommendation

**NEEDS REMEDIATION**

The round-2 remediation genuinely closes H-01, M-01, M-02, and M-03, and the regression evidence is strong (69/69 PERF-05 cases; 578 passed / 1 skipped across the backend). The additional verification categories are correctly implemented and fail closed where appropriate.

Acceptance is nevertheless withheld because the round-2 `upgrade` pre-check introduces **F-01**, a material, undisclosed defect: it rejects consistent databases stamped at `0016` or earlier because it compares them against full head metadata, ignoring tables that pending migrations are supposed to create. This defeats the documented upgrade recovery path and advises destructive recovery for a healthy database. It is fail-safe and has limited day-to-day exposure (the dev DB is at `0018`), but it is a functional regression in the exact schema-management authority under review.

Correcting the pre-check to be revision-aware (or deferring to the mandatory post-migration verification) and adding a regression test for a legitimate `0016`-shaped upgrade should be sufficient to close the finding.
