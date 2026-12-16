# PERF-05 Remediation — Round 2 Report

**Project:** ANVAYA NOVA — Bio-Quality Agricultural Intelligence & Post-Harvest Decision Core
**Finding:** PERF-05 — Dual schema management: Alembic plus startup `create_all`
**Repository:** `C:\Users\Dell\New project folder`
**Branch:** `phase5-development`
**HEAD at start and end of round 2:** `e4c602b9c7f926e5c10f6426e0a3281d5ff7f2c3`
**Protected tag:** `phase4-acceptance-checkpoint` → `e4c602b9c7f926e5c10f6426e0a3281d5ff7f2c3`
**Report date:** 2026-12-07

---

## 1. Document Control and Scope

### 1.1 Purpose

This report records the second remediation round for PERF-05. It responds only to the findings raised in
`reports/PERF05_INDEPENDENT_ACCEPTANCE_REVIEW.md`, which concluded **NEEDS REMEDIATION** and identified four
material findings (H-01, M-01, M-02, M-03) plus low-severity observations.

It describes each finding, the exact code and test changes, the verification evidence, the Git/database
safety audit, and the residual limitations. It does **not** perform or claim another independent acceptance
review.

### 1.2 In scope

- H-01: make startup fail closed on schema drift at Alembic head.
- M-01: make `manage_db upgrade` reject inconsistent starting states and verify the result.
- M-02: determine and enforce the exact `0019_refresh_token_family` data invariant.
- M-03: stop ordinary `stamp-head` from promoting a known-but-behind revision.
- Where practical: `status` exit code, enum contract, composite primary keys, expression indexes.
- Regression tests for every changed behavior, and updated operational documentation.

### 1.3 Explicitly out of scope

- Re-reviewing or accepting the remediation.
- Modifying historical migrations, including `0002_listing_phase321.py`.
- Modifying the development database `backend/anvaya_nova.db`.
- Committing, pushing, staging, resetting, cleaning, stashing, switching branches, or changing tags.
- Weakening or deleting any pre-existing verification or test.
- Frontend changes (no frontend file is affected).

### 1.4 Preserved baseline

| Item | Value |
|---|---|
| Branch | `phase5-development` |
| HEAD | `e4c602b9c7f926e5c10f6426e0a3281d5ff7f2c3` |
| Protected tag | `phase4-acceptance-checkpoint` at the same commit |
| Staged files | 0 |
| Working-tree entries before this report | 87 (56 modified, 31 untracked) |
| Development DB revision | `0018_market_ingestion_enhancements` |
| Development DB mtime | `2026-11-27T11:49:11.7224928+05:30` (unchanged) |
| `0002_listing_phase321.py` hash | `10ba32b1e64ca51855e7a2abb6713a94562c03c6` (matches HEAD) |

---

## 2. Executive Summary

The independent review found that the first remediation made Alembic authoritative but left four ways for a
structurally or semantically invalid database to be treated as healthy:

1. **H-01** — startup only warned about metadata drift at head, then seeded and ran.
2. **M-01** — `upgrade` printed success for a stamped-but-empty database.
3. **M-02** — the `0019` `family_id` invariant was validated when stamping but not at startup or after `upgrade`.
4. **M-03** — `stamp-head` silently advanced a known-but-behind revision without running migrations.

Round 2 closes all four by making verification a precondition at every entry point:

- **Startup** runs comprehensive schema verification **and** migration-data validation before seeding; any
  failure raises and prevents the API from starting. It never repairs anything.
- **`upgrade`** validates its starting state, runs pending migrations, then performs full schema and data
  verification; it exits nonzero and never prints success unless that verification passes.
- **`family_id`** has a reusable validator for the exact two formats produced by the application and by the
  `0019` backfill; invalid values are rejected at startup, after `upgrade`, when stamping, and during adoption.
- **`stamp-head`** refuses a known-but-behind revision and directs the operator to `upgrade`. Only a dedicated,
  fully verified bootstrap path can advance the baseline revision it just created.

The four low-severity observations that were practical to close were addressed (`status` exit code, composite
PK ordering/name, expression-index handling, and the enum contract as documented). The remaining low-severity
test gaps and documented limitations are listed in Section 13.

---

## 3. Findings and Remediation Summary

| ID | Original finding | Remediation | Status |
|---|---|---|---|
| H-01 | Startup continues after metadata drift at Alembic head | `init_db()` calls `verify_schema_matches_metadata()` and `assert_migration_data_invariants()` before seeding; failures raise and stop startup | **REMEDIATED** |
| M-01 | `upgrade` returns success on stamped-but-empty/incomplete DB | `_upgrade()` validates the starting state, runs migrations, then verifies schema and data; exits nonzero and prints no success on failure | **REMEDIATED** |
| M-02 | `0019` data invariant not enforced at startup/after `upgrade` | Reusable `is_valid_family_id()`; `migration_data_violations()` validates the full format; invoked at startup, after `upgrade`, on stamp and adoption | **REMEDIATED** |
| M-03 | `stamp-head` advances a known-but-behind revision | `stamp_head_after_verification()` rejects known-but-behind revisions; bootstrap uses a separate verified helper | **REMEDIATED** |
| L-01 | `status` exits 0 on drift/violations | `_status()` returns nonzero unless at head, complete, verifiable, and data-clean | **ADDRESSED** |
| L-02 | Enum value sets not verified | Documented as an application-level contract; test asserts `VARCHAR(length)` is the real DB contract | **DOCUMENTED** |
| L-03 | PK comparison checks membership only | Ordered PK column list and PK name are compared | **ADDRESSED** |
| L-04 | Expression-index comparison untested / may false-positive | Signature comparison test; SQLite expression indexes marked unverifiable (fail-closed) | **ADDRESSED** |
| L-05 | Regression suite omits boundary cases | 24 new test cases added, including H-01/M-01/M-02/M-03 and the low-severity items | **PARTIALLY ADDRESSED** |
| L-06 | Working tree includes unrelated Phase 5 changes | No PERF-05 code change; scope is stated explicitly; nothing staged | **SCOPE NOTE** |

No Critical findings remain. No material finding (H-01, M-01, M-02, M-03) remains open.

---

## 4. H-01 — Startup fails closed on schema drift

### 4.1 Original behavior

`backend/app/database/init_db.py` verified only that the recorded revision equalled head, then called
`schema_drift()` and logged a warning when the live schema differed from metadata. It then seeded reference
data, so a database at the correct revision but missing an index, column, or constraint could start.

### 4.2 Remediation

`backend/app/database/init_db.py` → `init_db()` now performs, in order:

1. `initialize_database(target_engine)` — WAL and busy timeout (PERF-04, unchanged).
2. `assert_schema_at_head(target_engine)` — revision must equal head.
3. `verify_schema_matches_metadata(target_engine)` — comprehensive structural verification; raises
   `SchemaVerificationError` on drift or unverifiable schema.
4. `assert_migration_data_invariants(target_engine)` — migration-data validation; raises on violations.
5. Only after 1–4 succeed does it open a session and call `seed_reference_data(db)`.

The warning-only branch and the `schema_drift` import were removed from the startup path. No table is created,
altered, or repaired at startup. The exception propagates through `backend/app/main.py`'s lifespan, which
already re-raises instead of swallowing.

The verification error text now states the remediation explicitly: repair with an explicit reviewed migration
or restore from backup before starting the API. See `schema.py` → `verify_schema_matches_metadata()`.

### 4.3 Regression test

`backend/tests/test_schema_management.py`:

- `test_init_db_rejects_metadata_drift_at_head` — creates a complete schema, stamps head, drops
  `ix_users_email`, monkeypatches `seed_reference_data` to fail if called, asserts `init_db()` raises
  `SchemaVerificationError` mentioning `ix_users_email`, asserts seeding was **not** called, and asserts the
  revision is unchanged. This is the missing-`ix_users_email` regression the review asked for.

### 4.4 Direct evidence

Isolated temporary database at head with `ix_users_email` dropped:

```
H01_RESULT=SchemaVerificationError: Database schema does not match the SQLAlchemy metadata;
refusing to treat it as current. ... missing index: users.ix_users_email
```

Before remediation the same setup logged a warning, seeded, and returned `no_exception`.

---

## 5. M-01 — `upgrade` validates before and after migrating

### 5.1 Original behavior

`backend/scripts/manage_db.py` → `_upgrade()` ran `initialize_database`, `command.upgrade(..., "head")`,
disposed the engine, and printed `upgraded to revision <rev>` with exit 0 — with no verification. A database
containing only `alembic_version = 0019_refresh_token_family` produced a success message and exit 0.

### 5.2 Remediation

`backend/scripts/manage_db.py` → `_upgrade()` now:

1. Reads `current`, `head`, and `known_revisions()`.
2. Rejects, before any migration writes:
   - an empty database (directs the operator to `bootstrap`);
   - a non-empty database with no revision (directs to `bootstrap --adopt-existing` or backup restore);
   - an unknown revision;
   - a database already at head whose schema/data verification fails (stamped-but-empty is caught here);
   - a behind database that is missing application tables (`drift.missing_tables`).
3. Runs `command.upgrade(alembic_config(), "head")` inside `try/finally` (the engine is disposed and
   reconnected).
4. Runs `verify_schema_matches_metadata()` **and** `assert_migration_data_invariants()` after migrating.
5. Asserts the recorded revision now equals head.
6. Prints `upgraded to revision <rev> after comprehensive verification (...)` **only** if all of 4–5 pass.

Any failure raises `SchemaManagementError`, which `main()` converts to a nonzero exit, and no success text is
printed.

Columns and indexes may legitimately be added by pending migrations, so the pre-check rejects only missing
**tables** for a behind database; the strict post-check covers everything.

### 5.3 Regression tests

`backend/tests/test_schema_management.py`:

- `test_upgrade_rejects_stamped_empty_database` — stamped at head, empty schema; exit 1, "missing tables",
  no "upgraded to revision", revision unchanged.
- `test_upgrade_rejects_stamped_behind_empty_database` — stamped `0018`, empty schema; exit 1, "missing
  application tables", revision unchanged.
- `test_upgrade_rejects_unversioned_non_empty_database` — exit 1, guides to `--adopt-existing`, no
  `alembic_version` written.
- `test_upgrade_rejects_empty_database` — exit 1, guides to `bootstrap`.
- `test_upgrade_rejects_stamped_head_with_drift` — head with `ix_users_email` dropped; exit 1, no success,
  revision unchanged.
- `test_upgrade_does_not_report_success_when_post_verification_fails` — a real `0018` upgrade runs but leaves
  `ix_users_email` missing; exit 1, no success text, and the revision did advance (asserting honestly that
  SQLite DDL is not transactional).
- `test_upgrade_rejects_invalid_family_id_at_head` — exit 1 on the M-02 invariant, no success text.

The pre-existing `test_supported_upgrade_preserves_existing_rows` was strengthened: it now builds the complete
metadata schema, drops `family_id` and its index, stamps `0018`, upgrades for real, and asserts both data
preservation and a valid `legacy-1-*` backfill.

### 5.4 Direct evidence

Stamped-but-empty database at `0019_refresh_token_family`:

```
schema error: Database schema does not match the SQLAlchemy metadata; refusing to treat it as current.
missing tables: ai_predictions, audit_logs, ... value_added_products.
M01_EXIT=1
```

No success message was printed.

---

## 6. M-02 — Exact `0019` `family_id` invariant

### 6.1 The invariant

`backend/alembic/versions/0019_refresh_token_family.py` adds `family_id VARCHAR(64)` and backfills it, then
enforces `NOT NULL`. Inspecting the migration and the issuing code establishes exactly two valid formats:

| Source | Format | Example |
|---|---|---|
| `new_refresh_family_id()` (`backend/app/core/security.py`) | `fam_` + 32 lowercase hex | `fam_3f2a…` |
| `0019` backfill (one family per user) | `legacy-<user_id>-` + 32 lowercase hex, where `<user_id>` is the row owner | `legacy-1-9c41…` |

The 32 characters come from `uuid.uuid4().hex` (lowercase). Null, empty, truncated, wrongly prefixed,
uppercase-hex, non-hex, and user-mismatched legacy values are invalid. Because `family_id` is part of refresh
token family semantics, an invalid value is rejected rather than repaired.

### 6.2 Remediation

`backend/app/database/schema.py`:

- `_FAMILY_NEW_RE = re.compile(r"fam_[0-9a-f]{32}")`
- `_FAMILY_LEGACY_RE = re.compile(r"legacy-([0-9]+)-[0-9a-f]{32}")`
- `is_valid_family_id(family_id, user_id)` — reusable pure validator; returns `False` for non-strings, empty
  values, wrong prefixes/lengths, uppercase or non-hex suffixes, and legacy IDs whose embedded user ID does
  not equal the row owner. It never mutates data.
- `migration_data_violations(engine)` — scans `refresh_tokens`, counts every row failing `is_valid_family_id`,
  and reports up to three example IDs. It first checks that `id`, `user_id`, and `family_id` exist, so a
  structurally incomplete table is left to schema verification instead of crashing the data check.

Invocation points (all existing safety paths plus the two the review found missing):

| Path | Function |
|---|---|
| Startup | `init_db()` → `assert_migration_data_invariants()` |
| After `upgrade` | `_upgrade()` → `assert_migration_data_invariants()` |
| At-head `upgrade` | `_upgrade()` → verification branch |
| Stamping | `_stamp_head_after_verification()` |
| Adoption | `_bootstrap(adopt_existing=True)` via stamping/adoption verification |
| `verify` / `status` | `_verify()` / `_status()` (pre-existing) |

### 6.3 Regression tests

`backend/tests/test_schema_management.py`:

- `test_family_id_validator_accepts_contract_formats_and_rejects_others` — accepts both valid formats; rejects
  `None`, empty, short, wrong-owner, uppercase-hex, and over-length values.
- `test_init_db_rejects_invalid_family_id` (4 parametrized cases) — empty, non-hex, wrong-owner legacy,
  uppercase legacy; startup raises, seeding is not called, revision unchanged.
- `test_init_db_accepts_valid_family_id` — a `fam_…` row and a `legacy-1-…` row both start successfully.
- `test_upgrade_rejects_invalid_family_id_at_head` — `upgrade` at head with an invalid ID exits 1.
- `test_adoption_rejects_invalid_family_id_without_stamping` — adoption exits 1 and writes no
  `alembic_version`.
- `test_supported_upgrade_preserves_existing_rows` — the real upgrade produces a valid `legacy-1-*` value,
  asserted with `is_valid_family_id`.

### 6.4 Direct evidence

```
M02_VIOLATIONS=['refresh_tokens.family_id has 1 row(s) without a valid family identifier; ...']
M02_INVALID_RESULT=SchemaVerificationError: Migration-specific data validation failed; ...
M02_VALID_VIOLATIONS=()
M02_VALID_RESULT=startup_ok
```

Before remediation, the empty value started successfully because only null was impossible (`NOT NULL`) and
startup never ran the validator.

---

## 7. M-03 — `stamp-head` cannot skip pending migrations

### 7.1 Original behavior

`schema.py` → `stamp_head_after_verification()` rejected only revisions **not present** in the script
directory. A known revision such as `0001_baseline` was stamped forward to head without replaying
`0002`–`0018`.

### 7.2 Remediation

`backend/app/database/schema.py`:

- `known_revisions()` — returns every revision ID in the migration scripts.
- `_stamp_head_after_verification(engine, *, allow_known_behind)` — shared implementation:
  - verifies schema and data first;
  - rejects an unknown revision;
  - rejects a **known-but-behind** revision unless `allow_known_behind` is set, with an actionable message
    directing the operator to `python -m backend.scripts.manage_db upgrade`;
  - writes `alembic_version` only after all checks pass.
- `stamp_head_after_verification(engine)` — operator path; `allow_known_behind=False`.
- `stamp_head_after_bootstrap_verification(engine)` — bootstrap-only; `allow_known_behind=True`. Bootstrap has
  just applied `0001_baseline` from current metadata, so the live schema is already current; the helper still
  performs full schema and data verification before stamping.

`backend/scripts/manage_db.py` → `_bootstrap()` uses the bootstrap-specific helper. Ordinary `stamp-head`
(`_stamp_head()`) uses the strict helper. Adoption (`bootstrap --adopt-existing`) remains explicit and goes
through full verification before stamping; it does not repair.

### 7.3 Regression tests

`backend/tests/test_schema_management.py`:

- `test_stamp_head_refuses_known_behind_revision` — complete schema stamped `0001_baseline`; API-level
  `SchemaManagementError` mentions `upgrade`; revision stays `0001_baseline`.
- `test_stamp_head_cli_refuses_known_behind_revision` — the CLI exits 1, output directs to `upgrade`, no
  success text, revision unchanged.
- `test_stamp_head_accepts_unversioned_complete_schema` — a complete but unversioned schema is still stamped
  (the legitimate recovery case).
- `test_stamp_refuses_unknown_revision` — pre-existing; unknown revisions still fail.
- `test_adoption_rejects_invalid_family_id_without_stamping` — adoption is separate and verified; failure
  writes no revision.
- `test_adoption_of_complete_existing_schema_succeeds_and_preserves_data` — pre-existing valid-adoption path
  still succeeds.

### 7.4 Direct evidence

```
=== M-03 stamp-head on known-behind ===
schema error: Database records known revision '0001_baseline' but the code head is
'0019_refresh_token_family'. `stamp-head` cannot skip pending migrations; run
`python -m backend.scripts.manage_db upgrade` instead.
M03_EXIT=1
```

Before remediation the same setup printed `stamped 0001_baseline -> 0019_refresh_token_family` and exited 0.

---

## 8. Low-Severity Observations

### L-01 — `status` is now a health gate

`manage_db.py` → `_status()` computes health as `at head AND drift.is_complete AND drift.is_verifiable AND no
data violations`, prints `status: ok` or `status: attention required`, and returns `0` only when healthy.

Tests: `test_status_returns_nonzero_on_drift` (incomplete `users`-only DB → exit 1), and
`test_status_returns_nonzero_below_head` (stamped `0001_baseline` → exit 1, `at head: false`).

### L-02 — Enum contract documented, not changed

Enum columns use `sa.Enum(..., native_enum=False, length=..., create_constraint=False)`, so the database
contract is `VARCHAR(length)` with no CHECK constraint. The verifier compares that actual contract; enum value
sets remain application-enforced. This is documented in the `schema.py` module docstring. Changing the DDL
would be a migration, which is out of scope, and would alter the accepted structural contract.

Test: `test_non_native_enum_columns_follow_string_length_contract` asserts `users.role` is a non-native enum
with `create_constraint is False` and that `_type_signature` is `("string", length)`.

**Residual:** enum value sets are not database-enforced. This is a documented limitation, not a structural
mismatch.

### L-03 — Composite primary keys compared by order and name

`schema.py` → `_compare_columns()` now compares the ordered `constrained_columns` tuple and, when metadata
names the key, the PK constraint name. Single-column PKs remain covered.

Test: `test_composite_primary_key_order_and_name_are_compared` reflects a live `(b, a)` key named `pk_pair`
and compares it against metadata `(a, b)` named `pk_other`, asserting both mismatch messages.

### L-04 — Expression indexes

`schema.py`:

- `_metadata_index_expressions()` / `_db_index_expressions()` return comparable signatures for expression
  indexes.
- `_expression_index_tables()` identifies metadata tables declaring expression indexes.
- `verify_schema_matches_metadata()` marks SQLite **unverifiable** when any such table exists, because
  SQLAlchemy's SQLite inspector silently skips expression indexes. Fail-closed is intentional: an
  unverifiable index must never be treated as present.

Tests: `test_expression_index_signatures_are_compared` (matching vs differing expressions) and
`test_sqlite_expression_index_is_marked_unverifiable` (an expression index makes SQLite drift unverifiable).

**Residual:** if a future metadata change adds an expression index, SQLite startup/stamping will refuse until
the verifier gains a dialect-specific reflection path. No current metadata declares one, so this is a future
risk, not a present gap.

---

## 9. Files and Functions Changed

### 9.1 `backend/app/database/schema.py`

| Function / constant | Change |
|---|---|
| Module docstring | Documents fail-closed startup, known-behind refusal, and the enum contract |
| `_compare_columns` | Ordered composite-PK columns and PK name comparison |
| `_metadata_index_expressions`, `_db_index_expressions` | Expression-index signatures |
| `_expression_index_tables` | Detects metadata tables with expression indexes |
| `verify_schema_matches_metadata` | Marks SQLite expression-index schemas unverifiable; actionable remediation text |
| `_FAMILY_NEW_RE`, `_FAMILY_LEGACY_RE` | Exact `family_id` format patterns |
| `is_valid_family_id` | Reusable validator (new) |
| `migration_data_violations` | Full-format scan with defensive column check and example IDs |
| `known_revisions` | Known revision set (new) |
| `_stamp_head_after_verification` | Shared stamping logic with `allow_known_behind` (new) |
| `stamp_head_after_verification` | Strict operator path; refuses known-but-behind |
| `stamp_head_after_bootstrap_verification` | Bootstrap-only verified path (new) |
| `assert_migration_data_invariants` | Error text updated to "refusing to treat the database as current" |

### 9.2 `backend/app/database/init_db.py`

| Function | Change |
|---|---|
| `init_db` | Imports and runs `verify_schema_matches_metadata` and `assert_migration_data_invariants` before seeding; warning-only drift branch removed; docstring updated |

### 9.3 `backend/scripts/manage_db.py`

| Function | Change |
|---|---|
| Module docstring | Documents upgrade pre/post validation and known-behind refusal |
| `_status` | Returns nonzero unless at head, complete, verifiable, and data-clean |
| `_upgrade` | Starting-state validation, post-migration schema/data verification, no false success |
| `_bootstrap` | Uses `stamp_head_after_bootstrap_verification` |

### 9.4 `backend/tests/test_schema_management.py`

- Imports `is_valid_family_id` and `known_revisions`.
- New helpers `_complete_schema_at_head`, `_insert_user`, `_insert_refresh_token`.
- Updated monkeypatch target in `test_init_db_propagates_unexpected_inspector_failure` from `schema_drift`
  to `verify_schema_matches_metadata`, matching the new startup path.
- Strengthened `test_supported_upgrade_preserves_existing_rows`.
- 21 new test functions (24 cases, one parametrized ×4).

### 9.5 `backend/README.md`

- Startup now documents step 3 (schema/data verification) and fail-closed behavior.
- `upgrade` documents pre- and post-validation and the no-false-success guarantee.
- `stamp-head` documents refusal of known-but-behind revisions and the bootstrap-only exception.
- `status` is documented as a health gate with a nonzero exit.
- Verification scope now mentions the ordered primary key.
- Test coverage summary updated.

### 9.6 Files intentionally untouched

- `backend/alembic/versions/0002_listing_phase321.py` — hash unchanged.
- `backend/anvaya_nova.db` — revision and mtime unchanged.
- All Phase 1–4 code and the existing PERF-05 core.

---

## 10. Regression Tests Added

21 new functions / **24 new cases**, all in `backend/tests/test_schema_management.py`:

| # | Test | Covers |
|---|---|---|
| 1 | `test_init_db_rejects_metadata_drift_at_head` | H-01 (missing `ix_users_email`) |
| 2 | `test_init_db_rejects_invalid_family_id` (×4) | M-02 at startup |
| 3 | `test_init_db_accepts_valid_family_id` | M-02 valid data |
| 4 | `test_family_id_validator_accepts_contract_formats_and_rejects_others` | M-02 validator |
| 5 | `test_upgrade_rejects_stamped_empty_database` | M-01 |
| 6 | `test_upgrade_rejects_stamped_behind_empty_database` | M-01 |
| 7 | `test_upgrade_rejects_unversioned_non_empty_database` | M-01 |
| 8 | `test_upgrade_rejects_empty_database` | M-01 |
| 9 | `test_upgrade_rejects_stamped_head_with_drift` | M-01 |
| 10 | `test_upgrade_does_not_report_success_when_post_verification_fails` | M-01 post-check |
| 11 | `test_upgrade_rejects_invalid_family_id_at_head` | M-02 after upgrade |
| 12 | `test_stamp_head_refuses_known_behind_revision` | M-03 API |
| 13 | `test_stamp_head_cli_refuses_known_behind_revision` | M-03 CLI |
| 14 | `test_stamp_head_accepts_unversioned_complete_schema` | M-03 recovery case |
| 15 | `test_adoption_rejects_invalid_family_id_without_stamping` | M-02/M-03 adoption |
| 16 | `test_status_returns_nonzero_on_drift` | L-01 |
| 17 | `test_status_returns_nonzero_below_head` | L-01 |
| 18 | `test_composite_primary_key_order_and_name_are_compared` | L-03 |
| 19 | `test_expression_index_signatures_are_compared` | L-04 |
| 20 | `test_sqlite_expression_index_is_marked_unverifiable` | L-04 |
| 21 | `test_non_native_enum_columns_follow_string_length_contract` | L-02 |

Suite size: **45 → 69** cases.

---

## 11. Validation Commands and Results

All validation used the project virtual environment (`.venv`), `DEBUG=true`, an explicit test `SECRET_KEY`,
`PYTHONDONTWRITEBYTECODE=1`, no `DATABASE_URL` override for the suite, and isolated pytest temporary databases.
The development database was not opened for writing.

### 11.1 Syntax and import check

```
python -m compileall -q backend/app/database/schema.py \
  backend/app/database/init_db.py backend/scripts/manage_db.py \
  backend/tests/test_schema_management.py
COMPILE_EXIT=0

IMPORT_OK
known= 19
valid_new= True
valid_legacy= True
```

### 11.2 Targeted new tests

```
python -m pytest backend/tests/test_schema_management.py -q -p no:cacheprovider \
  -k "init_db_rejects_metadata_drift or init_db_rejects_invalid_family_id or \
      init_db_accepts_valid_family_id or family_id_validator or \
      upgrade_rejects_... or stamp_head_... or adoption_rejects_invalid_family_id or \
      status_returns_nonzero or composite_primary_key or \
      expression_index_signatures or sqlite_expression_index or non_native_enum"
```

Result: **24 passed, 45 deselected** in 68.52s on the final re-validation run (an earlier run measured
74.97s). Same 24 cases, no failures.

### 11.3 Full PERF-05 schema suite

```
python -m pytest backend/tests/test_schema_management.py -q -p no:cacheprovider
```

Result: **69 passed** in 155.33s on the final re-validation run. Earlier runs produced **69 passed** in
182.69s and 147.91s. The only warnings are the pre-existing Starlette `httpx` deprecation and two expected
SQLAlchemy warnings from the deliberately created expression-index probe table.

### 11.4 Full backend suite

```
python -m pytest backend/tests -q -p no:cacheprovider
```

Result: **578 passed, 1 skipped** in 506.35s on the final re-validation run (earlier runs: 426.31s and
332.32s). The skip is pre-existing.

### 11.5 Frontend / TypeScript / build

Not run. No frontend file was changed, so no frontend behavior is affected, per the task's validation rules.

### 11.6 Direct reproduction evidence (fresh re-validation)

An isolated probe script re-ran each finding against temporary databases:

```
H01=SchemaVerificationError: Database schema does not match the SQLAlchemy metadata;
    refusing to treat it as current. Repair the missing or incorrect objects ...
M02_VIOLATIONS=['refresh_tokens.family_id has 1 row(s) without a valid family identifier; ...']
M02_INVALID=SchemaVerificationError: Migration-specific data validation failed; ...
M02_VALID=startup_ok
M03=SchemaManagementError: Database records known revision '0001_baseline' but the code head is
    '0019_refresh_token_family'. `stamp-head` cannot skip pending migrations; run `... upgrade` ...
M01_EXIT=1
M01_HAS_SUCCESS_TEXT=False
M01_HAS_MISSING_TABLES=True
```

### 11.7 Diff hygiene

```
git --no-pager diff --check
DIFFCHECK=0
```

### 11.8 Test-harness observation (not a product defect)

One earlier run of the full schema suite hit a single subprocess CLI timeout
(`test_stamp_head_cli_refuses_known_behind_revision`; 68 passed, 1 failed, 597.86s). The test passed in
isolation in 8.32s, and every full-suite rerun passed (69/69). No leftover Python processes or lock files were
found. This is recorded as a transient, non-reproduced subprocess-timing observation, not a product defect. It
is not claimed to be fixed; the behavior it tests is independently covered by the API-level test.

---

## 12. Git and Database Safety Audit

Performed after all code changes and before writing this report:

| Check | Result |
|---|---|
| Branch | `phase5-development` |
| HEAD | `e4c602b9c7f926e5c10f6426e0a3281d5ff7f2c3` |
| `phase4-acceptance-checkpoint` | resolves to the same commit |
| Staged files | 0 |
| Working-tree entries | 87 (56 modified, 31 untracked) |
| `git diff --check` | exit 0 |
| Development DB revision | `0018_market_ingestion_enhancements` |
| Development DB mtime | `2026-11-27T11:49:11.7224928+05:30` |
| `0002_listing_phase321.py` working hash | `10ba32b1e64ca51855e7a2abb6713a94562c03c6` |
| `0002_listing_phase321.py` HEAD hash | `10ba32b1e64ca51855e7a2abb6713a94562c03c6` |
| Cache/`__pycache__`/`.pyc` in status | none |

This round-2 report is a new untracked file, so the expected count after its creation is **88 entries
(56 modified, 32 untracked)**. Re-verified after writing it:

```
BRANCH=phase5-development
HEAD=e4c602b9c7f926e5c10f6426e0a3281d5ff7f2c3
TAG=e4c602b9c7f926e5c10f6426e0a3281d5ff7f2c3
STAGED=0
TOTAL=88   MODIFIED=56   UNTRACKED=32
DIFFCHECK=0
DEV_DB_MTIME=2026-11-27T11:49:11.7224928+05:30
DEV_DB_REVISION=0018_market_ingestion_enhancements
0002_HASH=10ba32b1e64ca51855e7a2abb6713a94562c03c6
0002_HEAD_HASH=10ba32b1e64ca51855e7a2abb6713a94562c03c6
```

Round-2 PERF-05 files changed:

```
 M backend/README.md
 M backend/app/database/init_db.py
?? backend/app/database/schema.py
?? backend/scripts/manage_db.py
?? backend/tests/test_schema_management.py
```

`backend/app/database/schema.py`, `backend/scripts/manage_db.py`, and
`backend/tests/test_schema_management.py` are untracked because the entire PERF-05 remediation is still
uncommitted by instruction; they are not new artifacts of this round.

No commit, push, stage, reset, clean, stash, branch switch, or tag change was performed. The development
database was read only for the audit.

---

## 13. Remaining Limitations and Unresolved Findings

### 13.1 Known limitations

1. **SQLite DDL is not transactional.** `upgrade` validates before and after, but if a migration fails or the
   post-check fails, the database may already have changed. The command exits nonzero and never prints
   success; recovery requires a backup or an explicit repair. This is documented and is why backup guidance
   precedes every schema operation.
2. **Expression indexes are unverifiable on SQLite.** If metadata ever declares one, SQLite startup/stamping
   fails closed. A dialect-aware reflection path would be required to accept such a schema on SQLite.
3. **Enum value sets are application-enforced.** The database contract is `VARCHAR(length)` with no CHECK
   constraint. This is the accepted structural contract; no migration was added.
4. **PostgreSQL was not exercised here.** The verifier and defaults normalisation support it, but this
   environment validated SQLite only. A PostgreSQL CI job is still recommended before production acceptance.
5. **The development database is intentionally not migrated or repaired.** It remains at `0018` with its
   pre-existing `delivery_acknowledgements.updated_at` drift. With the new fail-closed startup, the API will
   refuse to start against it until it is explicitly upgraded and repaired or restored. This is the intended
   safe behavior.
6. **`upgrade` on a behind-but-drifted database advances the revision before failing post-verification.**
   This is inherent to non-transactional SQLite DDL and is covered by
   `test_upgrade_does_not_report_success_when_post_verification_fails`.

### 13.2 Unresolved findings

- **H-01, M-01, M-02, M-03:** all remediated with regression tests and direct evidence. None remains open.
- **L-01, L-03, L-04:** addressed with code and tests.
- **L-02:** the structural contract is verified; enum value enforcement remains application-level and is
  documented, not database-enforced.
- **L-05:** partially addressed. Added tests cover H-01 through M-03, `status`, composite PKs, expression
  indexes, and the enum contract. The following low-severity boundary tests suggested by the review are still
  not present and are not claimed: foreign-key `ON DELETE`/`ON UPDATE` action mismatch, a unique index changed
  to non-unique, a partial-index predicate mismatch, and unsupported-dialect refusal. The verifier code
  handles these categories, but the specific boundary cases lack dedicated tests.
- **L-06:** informational scope note only. Unrelated Phase 5 working-tree changes remain present and are not
  part of this remediation; nothing was staged.

No new material defect was discovered during round 2.

---

## 14. Final Status

- **Implementation status: COMPLETE** — H-01, M-01, M-02, and M-03 are remediated in code with regression
  tests and direct evidence; the practical low-severity items are addressed or documented.
- **Automated validation status: PASS** — 24 targeted new cases passed; the full 69-case PERF-05 schema suite
  passed on repeated runs; the full backend suite passed (578 passed, 1 skipped); `git diff --check` exited 0.
- **Independent acceptance status: NOT CLAIMED** — this report records remediation and evidence only. A fresh,
  independent, read-only acceptance review is required before any acceptance is asserted. No acceptance review
  was performed in this round.
