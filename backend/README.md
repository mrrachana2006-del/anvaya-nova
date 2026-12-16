# ANVAYA NOVA — FastAPI Agricultural Backend

FastAPI backend application powering the **Bio-Quality Agricultural Intelligence & Post-Harvest Decision Core**.

---

## 1. Architecture & Capabilities

The backend provides authenticated, schema-validated REST APIs connecting the frontend React dashboard with:
- Multi-crop botanical and commercial reference standards.
- Statutory AGMARK grading definitions, research maturity metrics, and experimental heuristics.
- Agmarknet / OGD India mandi market wholesale price telemetry.
- Local SQLite persistence maintaining strict data provenance.

---

## 2. Installation & Setup

### Prerequisites
- Python 3.10+ (Verified on Python 3.13)
- `pip` package manager

### Environment Setup

From the project root:

```bash
# Navigate to backend directory
cd backend

# Create a virtual environment
python -m venv venv

# Activate virtual environment
# On Windows PowerShell:
.\venv\Scripts\Activate.ps1
# On macOS / Linux:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

---

## 3. Starting the Server

Run Uvicorn development server from the repository root:

```bash
uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload
```

The interactive OpenAPI documentation will be accessible at:
- **Swagger UI:** `http://localhost:8000/docs`
- **ReDoc:** `http://localhost:8000/redoc`

---

## 4. API Endpoints

All core API endpoints are namespaced under `/api/v1`:

| Method | Endpoint | Description | Status Code |
|---|---|---|---|
| `GET` | `/` | Service root and navigation index | 200 OK |
| `GET` | `/api/v1/health` | Backend status, version, and database connection | 200 OK |
| `GET` | `/api/v1/crops` | List all 9 registered crops across Cereals, Fruits, and Vegetables | 200 OK |
| `GET` | `/api/v1/crops/{crop_id}` | Detailed botanical, sensory, and assessment specifications for a crop | 200 OK / 404 |
| `GET` | `/api/v1/grading/{crop_id}` | Available grading standards (AGMARK Statutory, Research, Experimental) | 200 OK / 404 |
| `GET` | `/api/v1/market/status` | Agmarknet/OGD ingestion telemetry, resource ID, and local record count | 200 OK |
| `GET` | `/api/v1/market/prices` | Verified APMC wholesale prices (returns empty result if no live records) | 200 OK |

---

## 5. Database Architecture & Schema Management

- **Engine:** SQLite (`backend/anvaya_nova.db`) via SQLAlchemy ORM. Set `DATABASE_URL` to a PostgreSQL DSN to use PostgreSQL.
- **Schema authority:** Alembic. The API never creates or alters tables at startup. On startup it:
  1. enables WAL and the busy timeout for file-backed SQLite (PERF-04);
  2. verifies the database is at the current Alembic head revision;
  3. verifies the complete live schema against the model metadata and validates migration-specific data invariants;
  4. only then seeds idempotent reference data.
  A stale, unstamped or structurally incomplete database makes startup fail with an actionable message instead of running against the wrong schema. Any initialization failure (WAL, schema readiness, schema/data verification, required seeding, or an unexpected database error) fails startup and re-raises the original exception; it is never logged and ignored.
- **Tables:**
  - `crops`: Master horticultural and agronomic classifications.
  - `grading_standards`: Statutory AGMARK schedules and research thresholds.
  - `market_records`: APMC auction arrivals and price quotes (populated strictly via authenticated ingestion).
  - `data_source_metadata`: Registry of official OGD India data assets.

### Backup before any schema operation

Always copy the database file (and its `-wal`/`-shm` sidecars when present) before bootstrap, adoption, upgrade, or manual repair. SQLite DDL is **not** transactional: a failure partway through a migration can leave a partially changed database. A backup is the only reliable rollback.

For file-backed SQLite, `manage_db upgrade` also takes its own consistent, verified pre-upgrade snapshot and automatically restores it if the live migration raises. The snapshot uses the SQLite backup API; when a `-wal` or hot `-journal` sidecar is present it is staged and checkpointed in a temporary directory rather than opened in place, so read-only inspection never creates sidecars beside the live file. The verified snapshot is retained and its path is printed after a successful upgrade. This automatic safety net complements, but does not replace, your own off-host backup. PostgreSQL upgrades are not backed up automatically.

### Fresh installation (empty database only)

From the repository root, after installing dependencies:

```bash
python -m backend.scripts.manage_db bootstrap
```

`bootstrap` is for a genuinely empty database. It refuses to run when any application table, view, or `alembic_version` table already exists, so it can never mistake an existing database for a fresh one. It pre-validates emptiness **before** running any DDL, applies `0001_baseline`, runs comprehensive schema and migration-data verification, and only then records the head revision.

If bootstrap fails after baseline DDL has started, SQLite cannot roll the DDL back. Restore the pre-bootstrap backup, or delete the SQLite file and retry bootstrap. Never stamp a partially initialised database.

### Existing installation upgrade

```bash
python -m backend.scripts.manage_db status    # current vs head, drift and data summary
python -m backend.scripts.manage_db upgrade   # run pending Alembic migrations
python -m backend.scripts.manage_db verify    # require comprehensive schema + data completeness
```

Use `upgrade` for a database that already records a known Alembic revision. It validates the starting state first: an empty database, an unstamped non-empty database, an unknown revision, a revision row without its application tables, or a database whose schema does not match the schema expected at its **current** revision is refused before any migration runs. Objects that the pending migrations are proven to create or redefine (derived from the pending migration scripts, not a hardcoded list) are excluded from that comparison; every other missing or altered object is genuine drift and is rejected. Dynamic SQL in a pending migration (`op.execute(...)`) is accepted only when it is provably data-only (`SELECT`/`INSERT`/`UPDATE`/`DELETE`/`REPLACE`/`WITH`); DDL, `PRAGMA` or unresolvable SQL fails the pre-check closed instead of guessing. On SQLite the pending migrations are additionally replayed on an isolated copy of the database and fully verified before the live database is touched, so a migration that cannot succeed leaves the live database and its revision unchanged. After migrating, `upgrade` performs full head schema and migration-data verification. It exits nonzero and never prints a success message unless that verification passes.

For SQLite, an in-memory database or an unsupported URI form is rejected explicitly rather than silently skipping trial validation and backup; file-backed `file:` URIs are resolved to their real on-disk path. A database file that cannot be located on disk is likewise refused.

`0020_reconcile_schema_history` is a forward-only reconciliation for databases built by the historical Alembic chain. It adds the `delivery_acknowledgements.updated_at` column that early migrations omitted, backfills it from `created_at`, tightens `produce_listings.unit` to `NOT NULL` after filling nulls with `kg`, and creates the canonical `ix_<table>_<column>` indexes declared by the ORM without dropping or renaming the older ad-hoc indexes. It is guarded and idempotent, so a schema that already matches head is unaffected. Its `downgrade()` deliberately refuses: reverting the physical reconciliation would reintroduce the drift it removes, and SQLite cannot safely rebuild these tables to their weaker historical shape. Use `manage_db upgrade` to move forward and restore the verified pre-upgrade backup to move back.

`verify` fails if any required table, column, type, length/precision/scale, nullability, ordered primary key, server default, index, unique constraint, foreign key, or CHECK constraint is missing or different, or if a migration-specific data invariant is not satisfied. `status` is a health gate: it exits `0` only when the database is at head, the schema is complete and verifiable, and the data invariants pass; otherwise it prints `status: attention required` and exits `1`.

### Existing database adoption (explicit opt-in)

`bootstrap --adopt-existing` is for a pre-existing, complete schema that has **no** Alembic revision. It requires explicit operator intent:

```bash
python -m backend.scripts.manage_db bootstrap --adopt-existing
```

Adoption:

1. requires the database to be non-empty and unstamped;
2. inspects the existing schema;
3. runs the same comprehensive schema verification as `stamp-head`;
4. validates migration-specific data invariants (for example `0019`'s `refresh_tokens.family_id` backfill);
5. refuses adoption if any required check fails;
6. **never repairs** a missing table, column, index, constraint, type, default, or data value;
7. only stamps the head revision after every check passes.

If adoption fails, the database is left exactly as it was. Repair it manually or restore a backup, then re-run verification. Do not use adoption to bypass a failed upgrade.

### Stamp-head restrictions

`stamp-head` is a recovery tool for a database that already has the complete schema but is missing its revision row. It:

- refuses unknown Alembic revisions;
- refuses a **known but behind** revision: use `upgrade` so pending migrations actually run;
- requires comprehensive schema verification;
- requires migration-aware data validation;
- never writes `alembic_version` until both checks succeed, so a failed check cannot change the recorded revision;
- never stamps automatically.

Never stamp a database merely because its table and column names look right. Matching metadata alone does not prove historical data backfills ran; `stamp-head` validates the known migration-specific data invariants explicitly. The only internal exception is `bootstrap`, which has just applied `0001_baseline` from the current metadata and then follows the same verification before recording head.

### Historical migration limitation (pre-existing)

`0002_listing_phase321` raises `CircularDependencyError` on a brand-new SQLite database, so `alembic upgrade head` cannot build a fresh database from revision zero. `0003`–`0020` depend linearly on `0002`. This is pre-existing and intentionally not modified by PERF-05.

- Fresh installs use `manage_db bootstrap` (baseline + verified head stamp).
- Databases that already record a known revision below head must use `manage_db upgrade`; `stamp-head` refuses to skip the intervening migrations.
- Unstamped databases with a complete, trusted schema can use `bootstrap --adopt-existing` (explicit adoption) or `stamp-head` (missing revision-row recovery), both after comprehensive verification.
- `0001_baseline` creates the schema from the current SQLAlchemy metadata. A future model change will therefore make a new fresh baseline ahead of the stamped head until a new migration is authored.
- Upgrades that replay the historical chain from `0010` or earlier still encounter a separate pre-existing Alembic/SQLite `batch_alter_table` `CircularDependencyError` in `0011_settlements_phase3225`. The isolated pre-upgrade trial refuses that upgrade without modifying the live database; it is the same class of pre-existing batch-DDL limitation as `0002`, not a schema-drift acceptance issue.

### Local development database

The repository's development database (`backend/anvaya_nova.db`) is intentionally not modified by these procedures. To bring it to the current head:

```bash
python -m backend.scripts.manage_db status
python -m backend.scripts.manage_db upgrade
```

The development database may retain pre-existing drift that predates the migration chain (for example a mixin column omitted by an early migration). `0020_reconcile_schema_history` reconciles the known historical drift (missing `delivery_acknowledgements.updated_at`, nullable `produce_listings.unit`, and the canonical `ix_<table>_<column>` indexes) on the next `manage_db upgrade`. Startup still **fails closed** on any drift that survives: being at the Alembic head revision is necessary but not sufficient. It never creates or repairs a missing object at startup, and it does not seed reference data after a failed schema or migration-data check. Repair any remaining drift explicitly with a reviewed migration or restore it from backup before starting the API.

### Tests

Tests always use an isolated temporary SQLite database. The shared fixture creates the schema from metadata and records the verified head revision; production startup never does this. Schema-management tests cover missing tables/columns, missing and mismatched indexes, unique constraints, foreign keys, CHECK constraints, incorrect types/nullability/defaults, ordered composite primary keys, stamping refusal, known-behind stamping refusal, bootstrap/adoption safety, upgrade pre/post validation, the `0019` `family_id` format invariant, and startup failure propagation (including drift at head and invalid migration data).

Round 4 adds regression coverage for: a realistic `0018` database with the production drift upgrading through `0020` while preserving rows; `0010` creating each index once; historical `0016`→`0017`→`0016` downgrade; `0020` refusing downgrade without changing the revision; fail-closed parsing of dynamic SQL; positional, keyword and inline foreign-key parsing; SQLite URI/in-memory handling; WAL-safe snapshots; verified-backup revision checks; corrupted-backup rejection; locked-database restore refusal; and automatic restore after an injected live migration failure. The migration suites are also exercised against genuine migration-built databases forwarded from the repository's real backups and a byte-copy of the development database, never the live file.

---

## 6. Security & Epistemological Guardrails

1. **Zero Price Fabrication:** `/api/v1/market/prices` strictly queries authenticated records. When no live ingestion has been run, it returns an empty data array with a clear explanatory notice rather than generating synthetic quotes.
2. **No Embedded Credentials:** External API keys (e.g. `OGD_API_KEY`) must be passed via environment variables and are never serialized or logged.
3. **CORS:** Configured for local development from `http://localhost:3000` and `http://localhost:5173`.

