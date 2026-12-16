# PERF-05 Round 3 — Independent Acceptance Review

**Review type:** Independent, read-only acceptance review (round 3)
**Project:** ANVAYA NOVA — `C:\Users\Dell\New project folder`
**Branch:** `phase5-development`
**HEAD:** `e4c602b9c7f926e5c10f6426e0a3281d5ff7f2c3`
**Date:** 2026-12-08
**Reviewer posture:** No implementation, test, migration, or database was modified. All executable probes used isolated temporary SQLite databases. The development database was opened read-only for inspection only.

---

## 1. Executive Summary

The round-3 remediation genuinely closes the original round-2 findings **H-01**, **M-01** (false success), **M-02**, and **M-03**. I reproduced each against the real code paths and isolated databases:

- `init_db` fails closed before seeding on drift at head, and refuses a below-head database.
- The refresh-token family validator accepts only `fam_<32 hex>` and `legacy-<uid>-<32 hex>`, rejects malformed/null/wrong-owner values, and startup enforces it.
- `stamp-head` refuses known-behind and unknown revisions without changing the recorded revision.
- Failed upgrades do not print a success message.

The regression evidence also reproduces: **589 passed, 1 skipped** for the full backend suite; **80 passed** for the PERF-05 schema suite; **173 passed, 1 skipped** for the targeted SEC/PERF files.

However, the central F-01 boundary defect is **not fixed for real, migration-built databases**:

- The round-3 success cases (`0015`/`0016`/`0017`/`0018` → head) are built from **head metadata** and then stripped of later objects. They are not databases produced by the historical migration chain.
- The actual development database — a real `0018` database produced by the historical chain — is **refused** by `manage_db upgrade`: exit `1`, revision unchanged at `0018`, with 25 non-pending missing indexes, a missing `updated_at`, a wrong `produce_listings.unit` nullability, and a missing/changed `farmer_storage_records.crop_id` foreign key.
- A realistic `0017` copy produced by downgrading the real development database to `0017` is also refused.
- The migration edits only change what a database that has **not yet applied** those revisions will create. No forward reconciliation migration exists for databases that already applied the old revisions.
- The edited `0010` migration is itself not executable: `op.create_table` with `index=True` plus an explicit `op.create_index` produces `index ix_delivery_acknowledgements_delivery_id already exists`.
- Downgrading an already-applied database now fails in the edited historical downgrades (`no such index: ix_provenance_metadata_created_at`).

These are fail-safe failures (no data loss, no silent revision advance), but they leave the documented upgrade path unusable for the real development database and for any database built by the historical migrations.

The trial-database design is a meaningful safety improvement, but it is not a guarantee: a live failure after a successful trial can still leave partial DDL, and a URI-style SQLite URL silently skips the trial.

I do **not** accept PERF-05 in its current state. The final recommendation is at the end of this report.

---

## 2. Repository and Database Safety Verification

Verified after all probes and regression runs:

| Check | Observed | Expected | Result |
|---|---|---|---|
| Branch | `phase5-development` | `phase5-development` | ✅ |
| HEAD | `e4c602b9c7f926e5c10f6426e0a3281d5ff7f2c3` | unchanged | ✅ |
| Protected tag `phase4-acceptance-checkpoint` | annotated object `0dc5ef0c02cb930392bdda9246ae8f7b57e9d2b0`, commit `e4c602b9c7f926e5c10f6426e0a3281d5ff7f2c3` | unchanged | ✅ |
| Staged files | `0` | `0` | ✅ |
| Working-tree entries before this report | `94` | matches remediation baseline | ✅ |
| Development DB revision | `0018_market_ingestion_enhancements` | unchanged | ✅ |
| Development DB size | `2846720` | unchanged | ✅ |
| Development DB mtime | `2026-11-27T11:49:11.722493+05:30` | unchanged | ✅ |
| Development DB SHA-256 | `65803191b118da098b917a9996f151f0cef81d510601430d7d516b507b337370` | unchanged | ✅ |
| `0002_listing_phase321.py` working hash | `10ba32b1e64ca51855e7a2abb6713a94562c03c6` | unchanged | ✅ |
| `git diff --check` | exit `0` | exit `0` | ✅ |
| SQLite sidecars beside development DB | only `anvaya_nova.db` | none | ✅ |
| Commit / push / reset / clean / stash / branch switch / tag change | none | none | ✅ |

The review report is a new untracked file. After it is written the working tree becomes **95 entries**, which is expected and is not a source change. No source, test, migration, or database file was edited by this review.

The development database was copied only through SQLite's read-only backup API (`mode=ro`) into `%TEMP%`; the copies were migrated, never the original. The original SHA-256 and mtime are unchanged after all probes.

---

## 3. Files and Functions Inspected

### Schema authority and startup
- `backend/app/database/schema.py` — `SchemaDrift`, `schema_drift`, `_suppress_pending_changes`, `verify_schema_matches_metadata`, `_compare_columns`, `_compare_indexes`, `_compare_unique_constraints`, `_compare_foreign_keys`, `_compare_check_constraints`, `is_valid_family_id`, `migration_data_violations`, `assert_migration_data_invariants`, `_stamp_head_after_verification`, `stamp_head_after_verification`, `stamp_head_after_bootstrap_verification`, `assert_schema_at_head`, `PendingSchemaChanges`, `pending_schema_changes`, `_pending_migration_paths`, `_collect_pending_operations`, `_literal`, `_string`, `_string_list`, `_column_name`, `_module_constants`.
- `backend/scripts/manage_db.py` — `_status`, `_verify`, `_upgrade`, `_stamp_head`, `_bootstrap`, `_sqlite_database_path`, `_copy_sqlite_database`, `_validate_upgrade_against_trial`.
- `backend/app/database/init_db.py` — `init_db` verification/seeding order.
- `backend/app/database/engine.py` — `create_database_engine`, `initialize_database`.
- `backend/app/main.py` — lifespan re-raise behavior.
- `backend/alembic/env.py` — injected-connection trial path and normal online path.

### Migrations and domain metadata
- `0002_listing_phase321.py` (hash-verified unchanged).
- `0010_delivery_acknowledgements.py`, `0011_settlements_phase3225.py`, `0015_b2c_direct_selling.py`, `0016_farmer_storage_records.py`, `0017_provenance_metadata.py`, `0018_market_ingestion_enhancements.py`, `0019_refresh_token_family.py`.
- `backend/app/database/domain/agriculture.py` (`FarmerStorageRecord`, `StorageInspection`, produce listing `unit`), `domain/b2c.py`, `domain/provenance.py`, `domain/identity.py`.
- `backend/app/core/security.py`, `backend/app/services/auth_service.py`.

### Tests and documentation
- `backend/tests/test_schema_management.py` (including `_build_legacy_database` and the round-3 F-01 tests).
- `backend/tests/conftest.py`.
- `backend/README.md` upgrade/adoption documentation.
- `reports/PERF05_REMEDIATION_ROUND3_REPORT.md`, `reports/PERF05_REMEDIATION_ROUND2_REPORT.md`, `reports/PERF05_ROUND2_INDEPENDENT_ACCEPTANCE_REVIEW.md`.

### Independent probe harnesses (outside the repository)
All under `%TEMP%\opencode\perf05-review\`:
`upgrade_matrix.py`, `dev_drift.py`, `dev_copy_upgrade.py`, `realistic_legacy_probe.py`, `migration_exec_probe.py`, `parser_probe.py`, `trial_probe.py`, `live_failure_probe.py`, `fixed_findings_probe.py`, `inspect_dev.py`, `drop_probe.py`, `inspect_tables.py`, `reconcile_probe.py`.

---

## 4. Reproduced Scenarios and Evidence

### 4.1 Synthetic upgrade matrix (metadata-derived legacy databases)

The round-3 matrix builds each legacy database from head metadata and removes objects introduced after the recorded revision. Results:

| Case | Exit | Final revision | Notes |
|---|---:|---|---|
| `0015` → head | 0 | `0019_refresh_token_family` | Object checks pass |
| `0016` → head | 0 | `0019_refresh_token_family` | F-01 primary case |
| `0017` → head | 0 | `0019_refresh_token_family` | Continues through `0018`/`0019` |
| `0018` → head | 0 | `0019_refresh_token_family` | Normal synthetic upgrade |
| Repeated upgrade at head | 0 / 0 | `0019_refresh_token_family` | Schema unchanged; says already at revision |
| Genuine drift: missing index | 1 | `0016` (unchanged) | Schema unchanged; expected message; no success |
| Genuine drift: missing column | 1 | `0016` (unchanged) | Schema unchanged; expected message; no success |
| Genuine drift: missing table | 1 | `0016` (unchanged) | Schema unchanged; expected message; no success |
| Unknown revision `9999_not_a_revision` | 1 | unchanged | Refused |
| Malformed revision | 1 | unchanged | Refused |
| Empty revision string | 1 | unchanged | Refused |
| Empty database | 1 | — | Directs to `bootstrap` |
| Unstamped non-empty database | 1 | — | Refused; schema unchanged |
| Reviewer synthetic `0016` (head schema minus `provenance_metadata`) | 1 | `0016` (unchanged) | Trial failure; `sqlite_master` unchanged; no success |
| `0010` report model (metadata-derived) | 1 | `0010` (unchanged) | `CircularDependencyError` in trial; live unchanged |
| `0010` faithful (0011–0014 columns removed) | 1 | `0010` (unchanged) | **Pre-check failure**, not circular dependency |
| Data preservation `0018` → `0019` | 0 | `0019_refresh_token_family` | 3 rows preserved; same family per user; distinct users differ; valid legacy format |

The synthetic matrix therefore confirms the intended fail-safe behavior **for metadata-derived databases**.

### 4.2 The real development database is refused (critical counter-evidence)

A read-only backup copy of `backend/anvaya_nova.db` (revision `0018`) was migrated with the real CLI:

```
copy_revision_before = 0018_market_ingestion_enhancements
exit                  = 1
copy_revision_after   = 0018_market_ingestion_enhancements
dev_sha_unchanged     = True
dev_mtime_unchanged   = True
```

The refusal was the pre-upgrade check:

> `Database records revision '0018_market_ingestion_enhancements' but does not match the schema expected at that revision: ... Refusing to upgrade an inconsistent database; restore it from backup or rebuild it.`

A read-only `schema_drift` of the real database shows why. The following are **not** objects that pending `0019` creates, so they are not suppressed:

- missing column: `delivery_acknowledgements.updated_at`
- incorrect nullability: `produce_listings.unit` (metadata `NOT NULL`, database `NULL`)
- missing foreign key: `farmer_storage_records(crop_id) -> crops(crop_id)` (the database has an extra `ON DELETE CASCADE` variant instead)
- 25 missing indexes, all under historical names: `b2c_selling_plans` (3), `delivery_acknowledgements` (1), `farmer_storage_records` (5), `procurement_requests` (1), `provenance_metadata` (4), `retail_price_references` (7), `storage_inspections` (2), `transactions` (2)

The database also has the corresponding old-name indexes (`ix_procurement_buyer_id`, `ix_transactions_created_by`, `ix_retail_price_references_active`, `ix_b2c_selling_plans_farmer`, `ix_farmer_storage_records_crop`, `ix_provenance_entity_type`, etc.). These names were created by the historical migrations, not by manual corruption.

The only pending object (`refresh_tokens.family_id` and its index, created by `0019`) is correctly suppressed. Everything else is genuine pre-existing migration/metadata divergence.

### 4.3 Realistic `0017` path is also refused

A copy of the real `0018` database was downgraded one revision:

```
0018 -> 0017 downgrade: exit 0
0017 -> head upgrade: exit 1
revision after upgrade: 0017_provenance_metadata
```

The refusal lists the same drift (missing `updated_at`, 25 missing indexes, `unit` nullability, storage crop FK). This confirms the failure is not limited to `0018`.

### 4.4 Historical downgrades are incompatible with already-applied databases

On copies of the real `0018` database:

| Attempt | Exit | Revision after | Error |
|---|---:|---|---|
| `downgrade 0017` | 0 | `0017_provenance_metadata` | — |
| `downgrade 0016` | 1 | `0017_provenance_metadata` | `no such index: ix_provenance_metadata_created_at` |
| `downgrade 0015` | 1 | `0017_provenance_metadata` | `no such index: ix_provenance_metadata_created_at` |

The edited `0017` downgrade now drops the **new** index names, but an already-applied database has the **old** names. The downgrade fails after `0018` has already been downgraded, leaving a partially downgraded database at `0017`.

### 4.5 Executing the edited migrations for real

To avoid the metadata-shadow blind spot, a metadata-built `0014` state was stripped of `0015`–`0019` objects and stamped `0014`, then upgraded to head. This executes the edited `0015`, `0016`, and `0017` DDL:

```
FROM_0014_EXIT = 0
FROM_0014_REV  = 0019_refresh_token_family
has 0015 tables = True
has 0016 tables = True
has 0017 table  = True
has family_id   = True
```

So the `0015`/`0016`/`0017` edits are internally consistent when executed from a metadata-shaped `0014`.

The edited `0010` is not. A metadata-shaped `0009` state was created, then `alembic upgrade 0010_delivery_acknowledgements` was executed directly:

```
FROM_0009_TO_0010_EXIT = 1
FROM_0009_REV          = 0009_deliveries_phase3224_ack
FROM_0009_HAS_0010     = True   (partial table left behind)
FROM_0009_INDEXES      = ['ix_delivery_acknowledgements_delivery_id',
                          'ix_delivery_acknowledgements_actor_user_id']
error: index ix_delivery_acknowledgements_delivery_id already exists
```

Alembic's `create_table` implementation creates indexes attached to the table (`alembic/ddl/impl.py::create_table`), so `index=True` on `delivery_id` and `actor_user_id` already creates the indexes that the migration then creates again explicitly.

### 4.6 H-01, M-02 and M-03

```
H01                          = SchemaVerificationError
H01_MENTIONS_INDEX           = True
H01_SEED_CALLED              = False
H01_REVISION                 = 0019_refresh_token_family
H01_BEHIND                   = SchemaNotAtHeadError
H01_BEHIND_SEED_CALLED       = False

M02_VALID                    = True
M02_INVALID_REJECTED         = True
M02_INVALID_STARTUP          = SchemaVerificationError
M02_INVALID_SEED_CALLED      = False
M02_VIOLATIONS               = 1
M02_VALID_STARTUP            = ok
M02_VALID_SEED_CALLED        = True
M02_VALID_VIOLATIONS         = 0

M03_KNOWN_BEHIND             = SchemaManagementError
M03_KNOWN_BEHIND_REV         = 0018_market_ingestion_enhancements
M03_UNKNOWN                  = SchemaManagementError
M03_UNKNOWN_REV              = 9999_future
M03_UNVERSIONED_VALID        = ok
M03_UNVERSIONED_VALID_REV    = 0019_refresh_token_family
M03_UNVERSIONED_DRIFT        = SchemaVerificationError
M03_UNVERSIONED_DRIFT_HAS_VERSION_TABLE = False
```

H-01, M-02 and M-03 are remediated as claimed. M-01's false-success behavior is also fixed: failures never print `upgraded to revision ... after comprehensive verification`.

### 4.7 AST pending-migration analyser

Supported operations are detected correctly:

```
SUPPORTED_TABLES    = ['t1']
SUPPORTED_COLUMNS   = {'t2': ['c'], 't4': ['d']}
SUPPORTED_INDEXES   = {'t2': ['ix_t2_c'], 't4': ['ix_t4_d']}
SUPPORTED_ALTERED   = {'t3': ['c'], 't4': ['e']}
SUPPORTED_FKS       = ['missing foreign key: t4(d) -> other(id) ON DELETE CASCADE']
SUPPORTED_CHECKS    = {'t4': ['ck_t4']}
```

Unsupported `op` operations fail closed:

```
UNSUPPORTED_OP = _UnresolvedMigration: unsupported operation 'create_unique_constraint'
```

Dynamic and non-`op` operations are silently ignored, not failed closed:

```
DYNAMIC_RECORDED = (set(), {}, {})   # op.execute("CREATE TABLE ..."), bind.execute(...),
                                     # op.inline_literal(...), helper.create_table(...)
DROPS_RECORDED   = (set(), {}, {}, set())
```

Two latent parser gaps were also reproduced:

```
POSITIONAL_FK   = KeyError 'referent_table'
INLINE_FK_COLUMNS = {'t5': ['uid']}
INLINE_FK_FKS     = []
```

- `batch_op.create_foreign_key("fk", "other", ["d"], ["id"])` raises an uncaught `KeyError` because the analyser requires keyword arguments.
- A `sa.ForeignKey(...)` embedded in `op.add_column` records the column but not the foreign key (this is why a faithful `0010` still reports the `transactions.created_by_user_id` and `settlements.verified_by_user_id` FKs as missing).

BOM handling is correct:

```
BOM_RAW      = SyntaxError: invalid non-printable character U+FEFF
BOM_UTF8SIG  = parsed
```

Real pending sets:

```
PENDING_0018_ADDED   = {'refresh_tokens': ['family_id']}
PENDING_0018_INDEXES = {'refresh_tokens': ['ix_refresh_tokens_family_id']}
PENDING_0018_ALTERED = {'refresh_tokens': ['family_id']}
PENDING_HEAD         = ([], {}, {})
PENDING_UNKNOWN      = SchemaManagementError
```

### 4.8 Trial-database safety

A WAL-mode source database with committed rows was used:

```
journal_mode            = wal
copy_rows               = 1
copy_revision           = 0018_market_ingestion_enhancements
copy_has_family_id      = False
source_hash_unchanged   = True
source_mtime_unchanged  = True
source_dir_after_copy   = ['copy.db', 'source.db', 'source.db-shm', 'source.db-wal']

trial_result                       = ok
trial_seconds                      = 0.36
live_rows                          = 1
live_revision_after_trial          = 0018_market_ingestion_enhancements
live_has_family_id_after_trial     = False
live_hash_unchanged_after_trial    = True
live_schema_unchanged_after_trial  = True
trial_dirs_left_behind             = []

uri_database_path   = None
plain_database_path = ...\source.db
```

The backup API is reliable for WAL data and the live database is not modified by the trial. Two caveats: opening a WAL database read-only created `-shm`/`-wal` sidecars in the live directory, and a `file:` URI URL is not recognised as file-backed, so the trial is silently skipped.

### 4.9 Live failure after a successful trial

`_validate_upgrade_against_trial` was allowed to succeed, then the live `command.upgrade` was forced to fail after executing partial DDL (runtime instrumentation only; no source file changed):

```
trial_calls                    = 2
outcome                        = RuntimeError: simulated live DDL failure
revision_after_live_failure    = 0018_market_ingestion_enhancements
live_has_partial_column        = True
live_has_partial_index         = True
printed_success                = False
```

This is the expected fail-safe output (no success, revision unchanged), but the live schema is partially changed. The trial reduces the probability of a live failure; it does not make the live upgrade atomic.

### 4.10 Data preservation and family invariant

`0018` → `0019` on a synthetic database with three refresh-token rows:

```
row_count             = 3
ids_preserved         = True
same_family_same_user = True
different_family_users = True
legacy_format         = True
```

The `0019` backfill uses `uuid.uuid4().hex` (32 lowercase hex characters), which satisfies `is_valid_family_id`.

---

## 5. Findings

Severity scale: **Critical** (data loss/corruption/security bypass), **High** (documented safety-critical behavior broken), **Medium** (incorrect behavior with a safe failure or realistic workaround), **Low** (documentation, latent, or cosmetic).

### F-01 — High — F-01 remains open for migration-built databases; the real `0018` database cannot upgrade

**Locations:** `backend/scripts/manage_db.py::_upgrade`; `backend/app/database/schema.py::schema_drift`, `_suppress_pending_changes`, `pending_schema_changes`.

**What happens:** For `current = 0018`, only the objects created by `0019` are suppressed. The pre-check still compares the database against head metadata for every other object. A database produced by the historical migrations has old index names and old DDL shapes, so it fails with `does not match the schema expected at that revision`.

**Evidence:**

- Read-only copy of `backend/anvaya_nova.db`: exit `1`, revision `0018` unchanged, 25 non-pending missing indexes plus `updated_at`, `unit` nullability, and the storage crop FK.
- Real `0018` → `0017` → head: exit `1` at `0017`.
- The successful `0015`–`0018` matrix cases are metadata-derived shadows; the tests' `_build_legacy_database` also starts from head metadata and only strips `0017`/`0018`/`0019` objects. They cannot reproduce the real migrated shape.

**Impact:** The only documented path for existing installations — `python -m backend.scripts.manage_db upgrade` — is unusable for the real development database and for any database built by the historical chain. The remediation report's statement that “faithful `0016→0019`, `0017→0019`, `0018→0019` upgrades all exit `0`” is true only for metadata-derived shadows, not for a genuinely migrated database. The report acknowledges that already-applied databases are “untouched”, but does not disclose that they are therefore also **unupgradeable**.

**Why not Critical:** The failure is fail-safe. No migration runs, the revision is unchanged, and no data is lost. Startup also fails closed.

**Suggested remediation (not implemented by this review):**

1. Add a forward reconciliation migration (for example `0020`) that repairs already-applied databases: create/rename the expected indexes, add `delivery_acknowledgements.updated_at`, rebuild `farmer_storage_records` with the metadata foreign-key action, and repair `produce_listings.unit` nullability with a data-safe table rebuild.
2. Add a regression test that starts from a database preserving the old migration index names/DDL shapes (or from a real migrated fixture) and upgrades it to head.
3. Until then, document explicitly that only metadata-bootstrapped databases can be upgraded, and that migration-built databases require a reviewed reconciliation.

### F-02 — Medium — The edited `0010` migration is not executable (duplicate index)

**Location:** `backend/alembic/versions/0010_delivery_acknowledgements.py`.

`delivery_id` and `actor_user_id` are declared with `index=True` inside `op.create_table`, and the same indexes are then created explicitly with `op.create_index`. Alembic's `create_table` already creates table-attached indexes, so the second creation fails:

```
sqlite3.OperationalError: index ix_delivery_acknowledgements_delivery_id already exists
```

The table and two indexes are left behind and the revision stays at `0009`.

**Documentation impact:** The remediation report and README attribute the `0010`-and-earlier limitation to the `0011` `CircularDependencyError`. That is not what a faithful `0010` does:

- A faithful `0010` (with `0011`–`0014` columns removed) fails the **pre-check** first, on `transactions.ix_transactions_created_by_user_id` and on the inline `created_by_user_id`/`verified_by_user_id` foreign keys (which the AST analyser does not record).
- The report's metadata-derived `0010` shadow reaches the trial and fails with `CircularDependencyError` only because it already contains metadata-shaped indexes and foreign keys.
- A database actually executing the edited `0010` fails on the duplicate index.

The supported `0015+` path is not blocked by this, but a changed migration that cannot run and a limitation description that does not match the reproduced failure are material review findings.

### F-03 — Medium — Edited historical downgrades are incompatible with already-applied databases

**Locations:** `0010`, `0015`, `0016`, `0017` downgrade functions.

The downgrades now drop the new index names. Already-applied databases have the old names, so `alembic downgrade` fails:

```
downgrade 0016: OperationalError: no such index: ix_provenance_metadata_created_at
downgrade 0015: OperationalError: no such index: ix_provenance_metadata_created_at
revision after failure: 0017_provenance_metadata  (0018 already downgraded)
```

This leaves a partially downgraded database. It is a direct compatibility consequence of editing historical migrations without a forward reconciliation or a name-tolerant downgrade.

### F-04 — Medium — A live failure after a successful trial can still leave partial DDL

**Location:** `backend/scripts/manage_db.py::_upgrade` (`command.upgrade(alembic_config(), "head")`).

The trial validates a copy, but the live upgrade is not snapshotted or rolled back. SQLite DDL autocommits. A live failure after trial success left the `family_id` column and index in place with the revision still at `0018`.

The README correctly advises taking a backup before upgrade (`backend/README.md:93`), but the CLI does not create one, and the remediation report's “prevents partial live migrations” claim is stronger than the implementation can guarantee. Recovery is manual restore. This is a residual operational risk, not a data-loss defect in normal operation.

### F-05 — Low — Pending-operation extraction does not fail closed on dynamic SQL and has two argument-shape gaps

**Location:** `backend/app/database/schema.py::_collect_pending_operations`.

- `op.execute("CREATE TABLE ...")`, `bind.execute(sa.text("CREATE INDEX ..."))`, and arbitrary non-`op` calls are silently ignored. Suppression is therefore conservative (they can cause a false refusal), but the report's “fails closed” wording is inaccurate: dynamic DDL escapes detection.
- `batch_op.create_foreign_key("fk", "other", ["d"], ["id"])` raises an uncaught `KeyError` because the code requires keyword arguments; it is not wrapped as `_UnresolvedMigration`.
- A `sa.ForeignKey(...)` embedded in `op.add_column` is not recorded in `created_foreign_keys`, so a pending inline FK is not suppressed. This contributed to the faithful `0010` pre-check failure.

No current `0015`–`0019` migration uses these forms for object creation, so there is no demonstrated false acceptance today. The gaps are latent and should be covered before future migrations rely on them.

### F-06 — Low — A URI-style SQLite URL silently skips the trial

**Location:** `backend/scripts/manage_db.py::_sqlite_database_path`.

`Path(database).is_file()` returns `False` for a `file:` URI, so `_sqlite_database_path` returns `None` and `_validate_upgrade_against_trial` returns without a warning. If `DATABASE_URL` is configured as a SQLite URI, the trial is skipped and the report's trial-protection claim does not apply. The revision-aware pre-check still runs.

### F-07 — Low — Read-only WAL inspection creates sidecars in the live directory

Opening a WAL-mode database with `mode=ro` through the backup API created `source.db-shm` and `source.db-wal` next to the source. The database hash and mtime were unchanged, but the live directory must be writable for this to work. On a genuinely read-only directory the trial copy can fail even though the database is readable.

### F-08 — Low — Latent invalid legacy fallback remains

`backend/app/services/auth_service.py::_family_for_refresh` still returns `f"legacy-{record.user_id}"` when `stored is None`. That value lacks the required `-<32 hex>` suffix and would fail `is_valid_family_id`. It is unreachable at head because `refresh_tokens.family_id` is `NOT NULL` and startup verifies the column, but it is the same latent round-2 L-B issue and remains inconsistent with the validator.

### F-09 — Low — Test evidence cannot detect the real-shape failure

`backend/tests/test_schema_management.py::_build_legacy_database` builds every “legacy” database from **head metadata** and removes only `0017`/`0018`/`0019` objects. It preserves metadata index names and metadata DDL shapes. All 80 schema tests therefore pass while the real `0018` database is refused. The round-3 report's direct probes used the same model. A regression test that preserves the historical index names/DDL (or a real migrated fixture), plus a test of any forward reconciliation, is needed to prevent recurrence.

### No Critical findings

No data-loss, corruption, or security-bypass path was found. The failures above are fail-safe refusals or partial-DDL risks that fail closed at startup.

---

## 6. Migration Compatibility Assessment

### `0002_listing_phase321.py`

Unchanged. Working-tree hash `10ba32b1e64ca51855e7a2abb6713a94562c03c6`.

### `0010`

- The added `updated_at` and index names align with metadata on paper.
- The migration **cannot execute**: `index=True` plus explicit `create_index` duplicates the `delivery_id` and `actor_user_id` indexes.
- It does not repair already-applied databases (the development database still lacks `updated_at`).
- The documented `0011` `CircularDependencyError` is not the first failure for a faithful `0010`; pre-check and duplicate-index failures occur first.

### `0015`

- Executed successfully as part of `0014` → head. The new indexes, the unique `listing_id` index, and the retail indexes produce a metadata-matching schema for a fresh run.
- It creates an extra `ix_retail_price_references_channel` index not present in metadata; extra indexes are tolerated by the verifier.
- It does not repair already-applied databases, which retain old names (`ix_b2c_selling_plans_farmer`, `ix_b2c_selling_plans_listing`, `ix_retail_price_references_active`, `ix_retail_price_references_crop`).

### `0016`

- Executed successfully as part of `0014` → head. The index names, `record_code` unique index, and crop foreign-key action align with metadata for a fresh run.
- It does not repair already-applied databases, which retain the old `ON DELETE CASCADE` crop FK and old index names.

### `0017`

- Executed successfully as part of `0014` → head. The index names and `created_at` index align with metadata for a fresh run.
- Its new downgrade is incompatible with already-applied databases (`no such index: ix_provenance_metadata_created_at`).

### `0018`

Unchanged. Its market-record indexes are extra under the current metadata and tolerated, but they do not offset the fatal historical drift from `0005`, `0011`, `0015`, `0016`, `0017`, `0010`, and the `produce_listings.unit` nullability.

### `0019`

Additive and correct in the tested paths:

- preserves rows;
- groups each user's legacy tokens into one `legacy-<uid>-<32 hex>` family;
- leaves non-null values untouched;
- enforces the NOT NULL conversion;
- creates the expected family index;
- passes the data invariant after upgrade.

### Overall compatibility conclusion

Editing historical migrations can only change the schema of databases that have **not yet applied** those revisions. It cannot repair a database already at `0018`. Because no forward reconciliation migration exists, the real development database and any database built by the historical chain cannot reach `0019` through the documented `upgrade` command. Fresh installs use `bootstrap` (`Base.metadata.create_all`) and bypass these migrations, so the edited migrations primarily affect synthetic/test upgrade paths.

---

## 7. Trial-Database Safety Assessment

**What works well:**

- The SQLite backup API produces a consistent copy, including committed WAL content.
- The source is opened with `mode=ro`; the source hash and mtime were unchanged after the copy and after the trial.
- The trial runs on a temporary copy with an injected Alembic connection; the live revision and schema were unchanged after a successful trial.
- The trial verifies full head schema, migration data invariants, and the final revision before the live upgrade.
- A trial failure leaves the live database and revision unchanged, and the temporary directory is cleaned up.
- The reviewer's synthetic `0016` database is refused by the trial with no live schema change.

**Residual risks:**

1. **Live failure after trial success** can leave partial DDL (reproduced: partial `family_id` column/index, revision unchanged, no success message). There is no automatic pre-upgrade backup or rollback.
2. **URI-style SQLite URLs** silently skip the trial.
3. **Read-only WAL inspection** can create `-shm`/`-wal` sidecars in the live directory and requires a writable directory.
4. **The live URL remains in the Alembic config** during the trial (`env.py` sets `sqlalchemy.url` from settings even when a connection is injected). Current migrations use `op.get_bind()`, so they use the trial connection, but a future migration that opens its own engine from the config could reach the live database.
5. **Non-SQLite databases have no trial.** PostgreSQL was not exercised; the report documents the transactional-DDL rationale but provides no PostgreSQL evidence.
6. **`shutil.rmtree(..., ignore_errors=True)`** can leave temp files on Windows if a handle is still open; no leftovers were observed in testing.

The trial is a genuine improvement and correctly fail-safe for the cases it covers. It is not a guarantee against partial live migration.

---

## 8. Regression Results

| Suite | Result | Reported | Assessment |
|---|---|---|---|
| Full backend (`pytest backend/tests -q`) | **589 passed, 1 skipped**, 3 warnings, 487.36 s | 589 / 1 skipped | ✅ Matches |
| PERF-05 schema (`test_schema_management.py -q`) | **80 passed**, 3 warnings, 469.93 s | 80 passed | ✅ Matches |
| Targeted SEC/PERF files | **173 passed, 1 skipped**, 54.62 s | 173 / 1 skipped | ✅ Matches |

The single skip is the platform-dependent secret-file permission test. The three warnings are the pre-existing Starlette `httpx` deprecation and two SQLite expression-index reflection warnings.

**SEC-01, SEC-02, SEC-04, SEC-06:** targeted suites pass. The `0019` family binding, rotation, replay rejection, and legacy backfill tests pass.

**PERF-01, PERF-02, PERF-04, PERF-06:** targeted suites pass (market query optimization, pagination, SQLite WAL/concurrency, upload limits).

**Regression caveat:** the schema suite's legacy fixtures are metadata-derived. The 80 passing tests do not exercise a database with the real historical index names and DDL shapes, so they do not detect F-01 for the development database. The regression totals are accurate; their coverage of the real upgrade boundary is incomplete.

No regression was observed in the previously accepted SEC/PERF behavior.

---

## 9. Remaining Limitations

1. **The real development database remains at `0018` and cannot be upgraded by the current CLI.** Startup fails closed, which is correct, but there is no supported path to `0019` for its current schema.
2. **No forward reconciliation migration exists** for databases that already applied `0005`/`0010`/`0011`/`0015`/`0016`/`0017` with the old names and DDL shapes.
3. **The edited `0010` cannot execute** (duplicate indexes), and the documented `0010` limitation is inaccurate.
4. **Historical downgrades are not compatible** with already-applied databases.
5. **A live failure after a successful trial can leave partial DDL.** A manual backup/restore is still required.
6. **PostgreSQL was not exercised.** The verifier and trial are SQLite-focused.
7. **Dynamic/non-`op` migration operations are ignored rather than failed closed**, and positional `batch_op.create_foreign_key` / inline `add_column` foreign keys are not handled.
8. **URI-style SQLite URLs skip the trial.**
9. **The latent `legacy-<uid>` refresh fallback remains invalid** but is unreachable at head.
10. **Extra indexes remain tolerated** by the verifier; not every migration-created index matches metadata exactly (for example, `0015`'s `ix_retail_price_references_channel`).

---

## 10. Final Recommendation

The round-3 remediation closes H-01, M-02 and M-03, fixes the false-success behavior, and passes the reported regression suites. The synthetic upgrade matrix and the trial design are useful improvements.

Acceptance is nevertheless withheld. F-01 is not fixed for the databases it is meant to serve: the real development database and realistic `0017`/`0018` migration-built states are refused by `manage_db upgrade`, the edited `0010` migration cannot execute, the historical downgrades break on already-applied databases, and no forward reconciliation exists. These are fail-safe failures, but they leave the documented upgrade path unusable and contradict the remediation report's “faithful upgrade” evidence.

**NEEDS REMEDIATION**
