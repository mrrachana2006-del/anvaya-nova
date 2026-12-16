# ANVAYA NOVA — Production Readiness Assessment

**Task:** PR-01 — Deployment Readiness Assessment  
**Assessment date:** 13 December 2026  
**Repository:** `C:\Users\Dell\New project folder`  
**Branch assessed:** `phase5-development`  
**HEAD assessed:** `e4c602b9c7f926e5c10f6426e0a3281d5ff7f2c3`  
**Assessment type:** Read-only architecture, security, hosting, database, reliability and operations audit  
**Application code changed:** No  
**Infrastructure changed:** No  
**Database migrated or modified:** No  
**Git history/staging changed:** No; the only new working-tree entry is this untracked report

> **Verdict: BLOCKED — not production-ready.**  
> The application is functionally mature and extensively tested, but there is no deployable production package, no production hosting/TLS/process supervision, no off-host backup or restore evidence, no monitoring, no login throttling, and no secure production administrator provisioning. These are operational and security blockers, not evidence of a product defect.

---

## Status legend

| Status | Meaning in this report |
|---|---|
| **PASS** | Verified in code, configuration or executed evidence. |
| **GAP** | A required production control or artifact is absent. |
| **RISK** | A control exists but has a material weakness or residual exposure. |
| **NOT VERIFIED** | Cannot be confirmed from repository evidence or executed tests. |
| **BLOCKED** | A production prerequisite cannot be met with the current state. |

Priorities: **P0** critical blocker, **P1** must fix before production, **P2** important improvement, **P3** can be deferred.

---

## 1. Executive summary

ANVAYA NOVA is a React single-page frontend backed by a FastAPI/SQLAlchemy service and a SQLite database. The functional core is substantial: 46 tables, 26 Alembic revisions, 211 route handlers, a tested JWT/refresh-token lifecycle, role-based access control, local computer-vision inference, and a schema-verification and migration toolchain. Stage 6.8 evidence records **744 backend tests passed, 1 skipped, 0 failed**; **142 frontend tests passed across 24 files**; a clean TypeScript check; and a successful production build.

Those results support **functional readiness in a development/test environment**. They do **not** establish production readiness. The repository contains no Dockerfile, Compose file, CI workflow, process-manager unit, reverse-proxy configuration or deployment runbook. CORS is hard-coded to localhost, the frontend API base URL is fixed at build time, the API documentation is public, there is no rate limiting or login lockout, there is no password-reset flow, and the only administrator bootstrap path is a demo seed with a documented shared password. Backup tooling exists only as a temporary pre-upgrade safety snapshot inside `manage_db`; there is no scheduled, encrypted, off-host backup and no executed restore drill.

**Gap counts: 5 × P0, 15 × P1, 11 × P2, 4 × P3 (35 total).**

The five P0 blockers are:

1. No deployable release package, process supervision, TLS termination or operational runbook (DEP-01).
2. Hard-coded localhost CORS and build-time API URL prevent a normal cross-origin production deployment (DEP-02).
3. No scheduled off-host encrypted backup and no production restore evidence (OPS-01).
4. Demo administrator with a documented default password and no secure production provisioning/rotation (SEC-01).
5. No rate limiting or login throttling on internet-facing authentication (SEC-02).

The recommended path is a **single small VPS running Caddy + one Uvicorn worker + SQLite on local SSD**, with the React build served as static files from the same origin and encrypted snapshots shipped to S3-compatible object storage. This matches the current architecture, avoids an unverified PostgreSQL migration and keeps pilot cost and operational complexity low. A managed-PaaS/PostgreSQL alternative is noted in §11 but is not recommended until the PostgreSQL path is actually tested.

**Production pilot status: BLOCKED until all P0 and P1 items are closed and evidenced.** A limited, invite-only pilot with 10–25 users is a realistic first target after remediation; an open public launch is not.

---

## 2. Repository and Git baseline

### 2.1 Verified state

| Item | Value |
|---|---|
| Repository root | `C:/Users/Dell/New project folder` |
| Current branch | `phase5-development` |
| HEAD commit | `e4c602b9c7f926e5c10f6426e0a3281d5ff7f2c3` |
| HEAD subject | `Phase 4: six-module decision advisor final acceptance` |
| Protected tag | `phase4-acceptance-checkpoint` |
| Tag object | `0dc5ef0c02cb930392bdda9246ae8f7b57e9d2b0` |
| Tag dereferences to | `e4c602b9c7f926e5c10f6426e0a3281d5ff7f2c3` (unchanged) |
| Staged files | 0 |
| Modified tracked files | 85 |
| Untracked files | 94 at audit start; 96 files at final recount, including this report |
| Development database | `backend/anvaya_nova.db`, 2,846,720 bytes |
| Development DB revision | `0018_market_ingestion_enhancements` |
| Development DB integrity | `PRAGMA quick_check` = `ok` |
| Development DB last write | 27 November 2026 11:49:11 — unchanged by this audit |
| Code migration head | `0026_notification_dashboards` |

No staging, commit, push, reset, clean, branch switch or tag operation was performed. All pre-existing modified and untracked work is preserved.

### 2.2 What the baseline means

- The working tree, not HEAD, is the effective application. All Phase 5 and Phase 6 work is uncommitted: 85 tracked files are modified and 94 files are untracked. A production artifact built from this tree cannot be tied to a commit, reviewed as a release or reproduced later.
- The development database is **eight revisions behind** the code (`0018` versus `0026`). Startup is deliberately fail-closed: the current backend will refuse to start against this database until it is explicitly upgraded. It was **not** upgraded during this audit.
- The protected Phase 4 tag and commit are intact. Stage 6 work did not alter them.
- There is no deployment documentation in the repository beyond local development, schema-management and manual backup guidance in `backend/README.md`. No production runbook, on-call guide, environment matrix or release procedure exists.

### 2.3 Deployment-artifact search

A repository-wide search (excluding `node_modules`, `.venv`, `dist`) found:

- No `Dockerfile`, Compose file, `Procfile`, systemd unit, nginx/Caddy configuration or Kubernetes manifest.
- No GitHub Actions, GitLab CI or other CI/CD workflow.
- No production environment template beyond `.env.example`.
- No infrastructure-as-code, provisioning script or release script.
- No staging environment definition.

### 2.4 Test evidence carried into this assessment

These results were produced before PR-01 against the current working tree; they were not re-run during this read-only audit.

| Evidence | Result |
|---|---|
| Backend full suite | 744 passed, 1 skipped, 0 failed, 0 errors in 878.18 s |
| Frontend suite | 24 files / 142 tests passed in 75.16 s |
| TypeScript | `npx tsc --noEmit` clean |
| Production build | `npx vite build` succeeded in 10.80 s |
| Disposable bootstrap | Reached `0026_notification_dashboards`; `status` at head; `verify` exit 0 |
| Targeted integration/security/performance | 5 / 8 / 2 passed |
| Schema and migration suites | 101 passed |
| Stage 6.5 / 6.6 / 6.7 regressions | 15 / 19 / 16 passed |

The disposable database was separate from the development database. The development database remained at `0018` with `quick_check=ok` and an unchanged modification time.

**Repository baseline status: PASS for preservation and traceability of what exists; GAP for release control** (uncommitted work, no release tag, no CI).

---

## 3. Existing application architecture

### 3.1 Component summary

| Layer | Technology | Evidence |
|---|---|---|
| Frontend | React 18.3, TypeScript 5.7, Vite 6, React Router 6, Tailwind CSS 3.4, Recharts 2.15, lucide-react | `package.json`, `src/` |
| Frontend build | `tsc && vite build` → static `dist/` SPA | `package.json`, `vite.config.ts` |
| Backend | Python 3.13 (verified), FastAPI, Uvicorn, Pydantic 2 | `backend/requirements.txt`, `backend/app/main.py` |
| API | REST, JSON, 211 route decorators under `/api/v1` | `backend/app/routes/*.py` |
| Auth | JWT HS256 access tokens, opaque refresh JWTs with server-side registry, scrypt password hashing, role guards | `core/security.py`, `core/deps.py`, `services/auth_service.py` |
| Database | SQLite (file-backed, WAL, 5 s busy timeout), SQLAlchemy 2 ORM | `database/engine.py`, `database/session.py` |
| Migrations | Alembic, 26 revisions, head `0026_notification_dashboards`, custom verification/bootstrap CLI | `backend/alembic/`, `backend/scripts/manage_db.py` |
| File storage | Local filesystem under `backend/media/` (git-ignored), not served by the backend | `config.py`, `services/listings_service.py`, `services/quality_service.py` |
| Notifications | In-app database rows; frontend polling; due-date reminders generated lazily on read | `services/notifications_service.py`, `routes/notifications.py` |
| Background work | None. No queue, worker, scheduler or cron. Market ingestion is manual/CLI. | repository search |
| AI inference | YOLO11n detector + two EfficientNet-B0 classifiers, CPU-only, lazy-loaded local weights (~38.2 MB total) | `services/vision_service.py`, `backend/app/models/weights/` |
| External APIs | `data.gov.in` (OGD/Agmarknet) for market ingestion; Google Fonts at runtime | `market_ingestion_service.py`, `index.html` |
| Configuration | `.env` / process environment via a custom `Settings` class; `.env.example` documents variables | `config.py`, `.env.example` |

### 3.2 Request path

```text
Browser (React SPA, static build)
   │  fetch JSON + Bearer access token
   │  VITE_API_URL baked in at build time
   ▼
FastAPI / Uvicorn  (/api/v1/*)
   │  Pydantic validation → route dependency → service layer
   │  SQLAlchemy Session (one per request)
   ▼
SQLite file (WAL, single writer)  +  local media/ directory
   │
   └── manual CLI → data.gov.in (OGD/Agmarknet)
```

The frontend and backend are separate origins in development: the SPA calls `http://127.0.0.1:8000/api/v1` by default, while Vite serves the UI on `localhost:5173`. In production, `VITE_API_URL` must be set before building, and CORS must allow the frontend origin — or both must be served from one origin behind a reverse proxy.

### 3.3 Authentication and authorization

- **Registration:** separate farmer and buyer flows; admin accounts are not self-registered.
- **Passwords:** stdlib `hashlib.scrypt`, `N=2^14`, `r=8`, `p=1`, 16-byte random salt, 32-byte derived key, constant-time comparison.
- **Access token:** JWT HS256, issuer `anvaya-nova`, `exp` required, type checked, default TTL **120 minutes**.
- **Refresh token:** JWT with family ID and JTI, default TTL **14 days**; a SHA-256 fingerprint is stored server-side. Tokens rotate on refresh; replay revokes the family. Logout revokes the session or all sessions.
- **Authorization:** FastAPI dependencies enforce role guards (`FarmerUser`, `BuyerUser`, `AdminUser`, `StaffUser`). Service methods additionally check ownership/industry membership. Buyer approval and industry verification are admin-gated.
- **Frontend storage:** both access and refresh tokens are kept in `localStorage` under `anvaya.access_token` and `anvaya.refresh_token`.

### 3.4 Database and schema

- 46 ORM tables covering identity, agriculture, commerce, negotiations, provenance, market data and platform operations.
- SQLite is the default and only verified runtime database. `DATABASE_URL` accepts a PostgreSQL DSN, but no PostgreSQL deployment, migration run or backup path has been verified.
- WAL mode and a 5,000 ms busy timeout are configured at startup. WAL activation is serialized and retried.
- Startup never creates or alters tables. It verifies the recorded revision equals code head, verifies the full schema against ORM metadata, checks migration-data invariants, and only then seeds idempotent reference data. Any mismatch aborts startup.
- `manage_db` provides `status`, `verify`, `upgrade` and `bootstrap`. A fresh database must use `bootstrap`; raw `alembic upgrade head` cannot build from revision zero because of a known circular dependency in `0002`.

### 3.5 Files, notifications and scheduled work

- Uploads are capped at 8 MB by an ASGI middleware and by service-level checks. JPEG, PNG and WebP are accepted by MIME type.
- Listing images are written to `backend/media/listings/<farmer_id>/` with generated names. Quality-analysis images use a similar local path. The backend does **not** expose a `/media` static route; the frontend only displays stored path strings and filenames.
- Notifications are persisted in the database and polled by the frontend (`NOTIFICATION_POLL_SECONDS`, default 60). Due-date reminders are created lazily when notification endpoints are read. There is no email, SMS, push or background delivery.
- Market ingestion is a manual/CLI operation calling `data.gov.in` with a 30 s timeout and retries. There is no scheduler, queue, retry dashboard or ingestion SLA.

### 3.6 Environment configuration

Documented variables include `DEBUG`, `SECRET_KEY`, `DATABASE_URL`, `SQLITE_BUSY_TIMEOUT_MS`, `ACCESS_TOKEN_TTL_MINUTES`, `REFRESH_TOKEN_TTL_DAYS`, `MAX_UPLOAD_BYTES`, `OGD_API_KEY`, `OGD_RESOURCE_ID`, `OGD_BASE_URL`, `ALLOW_DEMO_DATA` and `NOTIFICATION_POLL_SECONDS`.

Positive controls:

- Production (`DEBUG=false`) refuses to start without an explicitly configured, non-blank `SECRET_KEY`; the development `.dev_secret` fallback is disabled.
- Boolean parsing is strict and rejects ambiguous values.
- `.env` and `.dev_secret` are git-ignored; `.env.example` contains no real secret.

Negative controls:

- CORS origins are a hard-coded Python list, not an environment variable.
- `ALLOW_DEMO_DATA` defaults to `true`.
- There is no managed secret store, key rotation procedure or `kid` support.

**Architecture status: PASS for a coherent, tested modular monolith; GAP for production topology, deployment packaging and operational components.**

---

## 4. Hosting assessment

### 4.1 Constraints that drive the choice

1. **SQLite is a single-file, single-writer database.** It must live on a persistent local disk. Ephemeral container filesystems, multi-instance autoscaling and read replicas are unsuitable without migration.
2. **Vision inference is CPU-bound and loads PyTorch/Ultralytics/OpenCV.** Cold starts are measured in seconds and resident memory is materially higher than a plain API. Serverless request models and very small containers are a poor fit.
3. **The frontend is a static SPA.** It can be hosted almost anywhere, but it needs SPA fallback routing and a build-time API URL.
4. **Uploaded media is local.** Any host must provide persistent storage, backup coverage and disk monitoring.
5. **The team has no deployed environment today.** Operational simplicity matters more than theoretical elasticity.

### 4.2 Options compared

| Option | Components | Advantages | Disadvantages | Indicative cost | Assessment |
|---|---|---|---|---|---|
| **A. Single VPS (recommended)** | One Linux VPS, Caddy, systemd, one Uvicorn worker, SQLite on local SSD, S3-compatible object storage for backups | Matches architecture; simple; persistent disk; predictable CPU/memory; same-origin frontend/API removes CORS; low cost | Single point of failure; manual patching; vertical scaling only; no HA | ~$10–30/month including backup storage | **Recommended for pilot** |
| **B. Static host + API VPS** | Cloudflare Pages/Netlify for `dist/`, VPS for API, separate domain or CORS | Free/cheap frontend CDN; global static performance; backend isolated | Two origins; CORS and cookie/CSP complexity; still one API VPS; two deploy pipelines | ~$8–25/month | Viable variant of A |
| **C. PaaS container + managed PostgreSQL** | Render/Railway/Fly.io container, managed Postgres, object storage | Managed TLS/restarts; managed DB backups; easier scaling | Requires PostgreSQL migration validation; persistent disk or S3 for media; higher cost; CPU inference expensive; cold starts | ~$30–80+/month | Not recommended before PostgreSQL is tested |
| **D. Serverless functions** | Lambda/Cloud Run + object storage + managed DB | Scale to zero; managed platform | SQLite incompatible; large torch bundle; cold starts; request timeouts; model loading per instance | Variable | **Rejected** |
| **E. Kubernetes** | Cluster, ingress, PVC, operators | HA and scaling | Far more operational overhead than the product needs; SQLite still single-writer | High | **Rejected** |

### 4.3 Hosting requirements checklist

| Requirement | Current state | Assessment |
|---|---|---|
| Frontend hosting | None provisioned | GAP |
| Backend hosting | None provisioned | GAP |
| Database hosting | Local SQLite file only | GAP for production |
| Domain/DNS | None verified | GAP |
| HTTPS/TLS | No certificate or proxy configuration | BLOCKED |
| Reverse proxy | None | GAP |
| Configurable CORS | Hard-coded localhost list | GAP (P0) |
| Environment variables | Supported via `.env`/process env | PASS |
| Secret management | Environment file only; no manager/rotation | GAP (P2) |
| Persistent storage | Local disk assumed; no provisioning or quotas | GAP |
| Deployment automation | None | GAP (P1) |
| Cost model | Not established | NOT VERIFIED |
| Operational ownership | Not established | NOT VERIFIED |

### 4.4 Cost note

Costs above are indicative USD figures for planning, excluding taxes and provider-specific commitments. They must be confirmed against current provider pricing and the chosen India region. No hosting, domain or service was purchased, and no account was created.

**Hosting status: BLOCKED — no production environment exists and the application cannot be deployed cross-origin without a configuration change or a same-origin proxy.**

---

## 5. Security assessment

> This is a code and configuration review. **No penetration test, vulnerability scan, security certification or adversarial assessment was performed.** PASS below means "the control is present and correctly implemented in the reviewed code", not "the system has been proven secure".

### 5.1 Control assessment

| Control | Status | Evidence and notes |
|---|---|---|
| Password hashing | **PASS** | scrypt with per-password salt and constant-time verification. No plaintext or reversible storage found. |
| Password policy | **RISK** | Minimum 8 characters with at least one letter and one digit. No breached-password check, no common-password blocklist, no length-based strength guidance. |
| JWT signing and validation | **PASS** | HS256, issuer enforced, `exp`/`sub`/`iss` required, token type checked, algorithm pinned. Secret is mandatory in production. |
| Access-token lifetime | **RISK** | Default 120 minutes is long for a bearer token stored in JavaScript-accessible storage. |
| Refresh-token lifecycle | **PASS** | Server-side fingerprint registry, rotation, replay detection, family revocation, logout revocation. |
| Token storage (frontend) | **RISK** | Access and refresh tokens are in `localStorage`; any XSS can exfiltrate both. No CSP mitigates this today. |
| Password reset | **GAP** | No self-service forgot-password flow and no admin-initiated reset. Only authenticated change-password with the current password exists. |
| Administrator provisioning | **GAP** | The only bootstrap is `backend/scripts/seed_demo.py`, which creates `admin@anvaya.local` with the documented password `AnvayaDemo#2026`. No forced rotation, no one-time invite. |
| Role-based access control | **PASS** | Central role dependencies plus service-level ownership checks. Admin-only buyer approval and system routes are guarded. |
| Organisation/tenant isolation | **PASS (code review)** | Buyer/industry resources are scoped through the authenticated user's profile and membership checks. Cross-tenant behavior is exercised by the test suite but not by independent adversarial testing. |
| Rate limiting / login throttling | **GAP** | No application-level or proxy-level limits on login, registration, refresh or expensive inference endpoints. No account lockout or backoff. |
| Failed-login auditing | **GAP** | Successful logins are audited; failed authentication attempts are not recorded, so brute-force attempts leave no audit trail. |
| MFA | **GAP** | No TOTP, WebAuthn or SMS second factor, including for administrators. |
| CORS | **GAP** | Hard-coded to `localhost:3000/3001/5173` and `127.0.0.1` equivalents; not environment-configurable; `allow_credentials=True`. |
| CSRF | **PASS / not applicable** | Authentication uses an `Authorization: Bearer` header, not ambient cookies. CSRF risk is low while cookies are not used. |
| Input validation | **PASS** | Pydantic schemas, regex validation for email/phone/PIN/GSTIN, bounded string lengths and typed request models across routes. |
| SQL injection | **PASS** | SQLAlchemy ORM/parameterized queries throughout; the only interpolated SQL is an integer `PRAGMA busy_timeout`. |
| File-upload size limit | **PASS** | 8 MB middleware limit plus service checks; oversized requests rejected before buffering. |
| File-upload type validation | **RISK** | Vision images are decoded and format-checked. Listing and quality uploads trust `Content-Type` and the filename suffix; they are not decoded or signature-checked. Files are stored locally and not served by the backend, which limits immediate impact. |
| Path handling | **PASS** | Generated filenames use listing codes plus random hex; only the suffix is taken from the user filename. |
| API documentation exposure | **GAP** | `/docs` and `/redoc` are enabled unconditionally, including production. |
| Security headers | **GAP** | No CSP, HSTS, `X-Content-Type-Options`, `Referrer-Policy` or frame-ancestors configuration in the app or a proxy. |
| Sensitive-data logging | **RISK** | Passwords and tokens are not logged. Audit rows store IP address and user agent indefinitely; the generic exception handler logs exception strings that could contain request-derived data. No retention policy. |
| Secret handling | **PASS (baseline)** | No hard-coded production secret; production startup fails without `SECRET_KEY`; `.env` is ignored. |
| Secret rotation | **GAP** | No key ID/`kid`, no dual-key rotation, no documented emergency rotation. Rotating the JWT secret invalidates all sessions. |
| Transport security | **BLOCKED** | No TLS/HSTS configuration exists because no production proxy or host exists. |
| Dependency security | **GAP** | `requirements.txt` uses lower-bound pins only (`>=`) with no lockfile or hashes; no `pip-audit`/`npm audit` gate. A fresh install can resolve different, possibly vulnerable or incompatible versions. |
| Demo credentials in documentation | **RISK** | Root `README.md`, `docs/DEVELOPMENT_PROGRESS.md` and multiple phase reports publish the shared demo password. Acceptable for development, unacceptable for a production repository/bundle. |
| Penetration testing | **NOT VERIFIED** | Not performed. No claim of security certification is made. |

### 5.2 Confirmed security findings

1. **Default administrator is a demo account.** `seed_demo.py` creates `admin@anvaya.local` with a fixed, documented password and does not force a change. If this script is used in production, administrator takeover is trivial.
2. **No login abuse controls.** An internet-facing `/api/v1/auth/login` can be attacked without throttling, lockout or CAPTCHA.
3. **Tokens are exposed to XSS.** Both tokens live in `localStorage`; there is no CSP. A single injected script can steal a 14-day refresh token.
4. **CORS is not deployable as-is.** The allow-list contains only localhost origins. A production frontend on another origin will be blocked unless the code is changed or a same-origin proxy is used.
5. **Public API docs.** `/docs` and `/redoc` reveal the full API surface and schemas.
6. **No password recovery.** A user who forgets a password has no self-service route, and an administrator has no reset route.
7. **Failed logins are not audited.** Detection of credential attacks is absent.
8. **SQLite foreign keys are not enforced.** A read-only check of the development database returned `PRAGMA foreign_keys = 0`; no application code executes `PRAGMA foreign_keys = ON`. Declared foreign keys and `ON DELETE CASCADE` actions therefore exist in the schema but are not enforced at runtime.

### 5.3 Security posture summary

The authentication primitives are better than typical early-stage projects: scrypt, signed and typed JWTs, refresh rotation, replay detection, role guards and an audit trail. The weaknesses are operational and defense-in-depth: no throttling, no recovery, no MFA, no security headers, weak production provisioning, long-lived browser-accessible tokens, and no deployed TLS.

**Security status: GAP / BLOCKED for internet exposure. No security certification is claimed.**

---

## 6. Database assessment

### 6.1 Current configuration

| Property | Value |
|---|---|
| Engine | SQLite 3 (file-backed) |
| Default file | `backend/anvaya_nova.db` |
| Journal mode | WAL, activated during initialization |
| Busy timeout | 5,000 ms (driver timeout aligned) |
| Connection threading | `check_same_thread=False` |
| ORM | SQLAlchemy 2.x, session per request |
| Migrations | Alembic, 26 revisions |
| Code head | `0026_notification_dashboards` |
| Development DB revision | `0018_market_ingestion_enhancements` |
| Development DB integrity | `quick_check=ok` |
| Foreign-key enforcement | **OFF** (`PRAGMA foreign_keys = 0`) |

### 6.2 Migration chain and startup behavior

- The chain is linear from `0001_baseline` through `0026_notification_dashboards`.
- `0002` has a known circular-dependency failure on a brand-new SQLite database. Fresh databases must be created with `manage_db bootstrap`, not raw `alembic upgrade head`.
- `0020_reconcile_schema_history` is forward-only and reconciles known historical drift. Its downgrade deliberately refuses.
- Startup verifies revision, full schema shape (tables, columns, types, lengths, nullability, primary keys, indexes, unique constraints, foreign keys, checks) and migration-data invariants before seeding. Drift aborts startup.
- `manage_db upgrade` creates a consistent, integrity-checked, revision-checked pre-upgrade snapshot and automatically restores it if a SQLite upgrade raises. PostgreSQL upgrades are explicitly not backed up automatically.
- `manage_db status` is a health gate: exit 0 only at head with a complete schema and passing invariants.

These are strong controls and are **PASS** for schema discipline.

### 6.3 Data-integrity risks

| Risk | Status | Impact |
|---|---|---|
| Foreign keys declared but not enforced | **GAP (P1)** | Orphaned child rows and skipped cascades are possible; service-layer checks are the only protection. Existing data may already contain orphans and must be checked before enabling enforcement. |
| Single-writer SQLite | **RISK** | Concurrent writes serialize; beyond the 5 s busy timeout requests fail. No write queue or retry policy at the API layer. |
| Single file on the application host | **RISK** | Host or disk loss destroys the database unless an off-host backup exists. |
| No encryption at rest | **GAP (P1)** | The database and uploaded media are plaintext on disk. Provider-level disk encryption may mitigate but is not verified. |
| Development DB behind code head | **RISK (P1 operational)** | The current backend cannot start against the repository's development DB. A production upgrade must be rehearsed on a copy, with a verified backup and rollback. |
| No production upgrade/rollback rehearsal on real data | **GAP (P1)** | The migration chain is tested, but no production-sized copy with real data has been upgraded, verified and rolled back under a maintenance procedure. |
| PostgreSQL path unverified | **NOT VERIFIED (P3 while on SQLite)** | `DATABASE_URL` accepts PostgreSQL, but migrations, SQLite-specific reconciliation, backup and restore have not been exercised against PostgreSQL. Do not switch as part of the pilot. |
| Code-generated business IDs use row counts | **RISK (P3)** | `_next_code` uses `count(...) + 1`; concurrent inserts can collide unless the caller retries. This should be confirmed with a concurrency test before high-volume use. |
| `ALLOW_DEMO_DATA` defaults to true | **RISK (P2)** | A production environment that forgets to set it to `false` can load watermarked demonstration market data. |

### 6.4 Recommended production database configuration

For the pilot, SQLite is acceptable **only** with all of the following:

1. Database file outside the repository, e.g. `/var/lib/anvaya/anvaya.db`, owned by a dedicated service user with mode `0600`.
2. `DATABASE_URL=sqlite:////var/lib/anvaya/anvaya.db` and `SQLITE_BUSY_TIMEOUT_MS=5000` (or higher after testing).
3. Enable `PRAGMA foreign_keys = ON` on every connection, after checking existing data for orphans.
4. Application stopped or placed in read-only mode during schema upgrades.
5. Verified pre-upgrade snapshot copied off-host before `manage_db upgrade`.
6. Post-upgrade `manage_db status` and `verify`; application smoke test.
7. Nightly online backups plus continuous WAL shipping if a low RPO is required.
8. Disk encryption and encrypted backups.
9. Documented PostgreSQL exit criteria for when write concurrency, reporting load or availability requirements exceed SQLite.

**Database status: PASS for schema/migration engineering; GAP for production isolation, foreign-key enforcement, encryption and recovery.**

---

## 7. Reliability assessment

### 7.1 Current behavior

| Area | Finding | Status |
|---|---|---|
| Process supervision | Uvicorn is started manually (`uvicorn backend.app.main:app ...`). No systemd, Supervisor, container restart policy or PaaS health restart. | **GAP (P0)** |
| Startup | Lifespan initializes the DB, verifies schema and seeds reference data. Fails closed on drift. Heavy torch/Ultralytics imports occur at startup. | **PASS (correctness) / RISK (cold start)** |
| Shutdown | FastAPI lifespan logs shutdown; Uvicorn handles SIGTERM. No explicit connection drain, in-flight request budget or model cleanup. | **RISK** |
| Health endpoint | `GET /api/v1/health` checks `SELECT 1`. Returns HTTP 200 with `status: degraded` when the DB is down, and includes the raw DB error string. No separate liveness/readiness. | **GAP (P1)** |
| Error logging | Standard logging to stdout/stderr; validation warnings and unhandled exceptions logged. No structured JSON, request IDs, rotation or central aggregation. | **GAP (P1)** |
| Monitoring/alerting | No metrics, APM, uptime monitor, error tracker or alert channel. | **GAP (P1)** |
| Crash recovery | Manual restart only. SQLite WAL provides crash consistency but not process recovery. | **GAP (P1)** |
| DB connection failure | Health reports degraded; normal requests fail with 500s. No retry/circuit breaker. | **RISK** |
| Notification failure | Notification creation is best-effort in a nested transaction; business transaction continues. | **PASS** |
| Disk/storage limits | No quota, retention or disk-space check for database, WAL, media, logs or backups. | **GAP (P1)** |
| Restart behavior | All state is in SQLite; refresh tokens survive restart. In-flight requests and background work are lost. | **PASS / acceptable** |
| Incident handling | No runbook, severity model, on-call rota, status page or post-incident process. | **GAP (P2)** |
| Timeouts | External OGD fetch has a 30 s timeout; no explicit request timeout for vision inference or general API calls. | **RISK (P1)** |
| Concurrency | One Uvicorn worker is the natural SQLite/CPU choice, but sync inference runs in the threadpool and can saturate CPU. No admission control. | **RISK (P1)** |

### 7.2 Missing production safeguards

- Service supervision with automatic restart and boot-time start.
- Separate liveness (`/health/live`) and readiness (`/health/ready`) semantics; readiness should fail when the DB is unavailable.
- Structured logs with request IDs and a retention policy.
- Uptime checks from outside the host.
- Error tracking (e.g. Sentry) with alerting.
- Metrics for request latency, error rate, DB lock waits, disk usage, memory and inference duration.
- Disk-space alerts and retention jobs for media, WAL, logs and snapshots.
- Graceful maintenance mode for migrations.
- Documented incident and rollback procedures.

**Reliability status: GAP — the application handles its own correctness well, but nothing keeps it running or tells anyone when it stops.**

---

## 8. Performance and capacity assessment

### 8.1 Measured evidence

| Item | Measurement | Assessment |
|---|---|---|
| Frontend main bundle | 303,853 bytes (≈303.85 kB; 89.10 kB gzip) | Acceptable for a feature-rich SPA |
| Largest route chunk | 75,871 bytes (Post-Harvest page ≈68.9 kB, Industry Connect ≈67.1 kB) | Acceptable; route splitting is present |
| CSS | 84,305 bytes | Acceptable |
| Static images in build | ~0.5 MB total | Acceptable; needs cache headers |
| Backend full suite | 744 passed in 878.18 s | Test duration, not runtime performance |
| Production build | 10.80 s | Healthy |
| Vision weights | YOLO ~5.5 MB; two EfficientNet checkpoints ~16.3 MB each; ~38.2 MB total | Small enough for a VPS disk; PyTorch runtime dominates memory |

No API latency, throughput, concurrency, memory or soak measurements exist.

### 8.2 Scalability risks

| Risk | Why it matters | Status |
|---|---|---|
| SQLite single writer | All writes serialize; dashboards and transactional workflows can contend. A busy timeout of 5 s caps waiting, then requests fail. | **RISK (P1)** |
| CPU-only vision inference | YOLO + two classifiers compete with API workers for CPU. Concurrent uploads can starve normal requests. | **RISK (P1)** |
| Single Uvicorn worker | Simple and SQLite-friendly, but no multi-core API parallelism. Multiple workers increase write contention and duplicate model memory. | **RISK (P1)** |
| No request timeouts/admission control | A slow inference or OGD call can occupy a thread indefinitely. | **RISK (P1)** |
| Dashboard aggregations | Multiple summary queries over listings, offers, contracts, deliveries and settlements. No query plans or timing evidence at production volume. | **NOT VERIFIED** |
| Matching/procurement queries | Buyer requirements against listings, offers and negotiations. Index coverage exists in the schema, but production cardinality is unknown. | **NOT VERIFIED** |
| 8 MB uploads | Large images plus decode and inference create memory/CPU spikes. The 50 MP decompression-bomb guard helps but does not bound aggregate concurrent load. | **RISK** |
| Memory | PyTorch + Ultralytics + OpenCV + model weights likely push resident memory into the high hundreds of MB to >1 GB; not measured. | **NOT VERIFIED (estimate)** |
| Connection limits | SQLAlchemy pool defaults are used; no explicit pool sizing or connection timeout for PostgreSQL. SQLite serializes writes regardless. | **NOT VERIFIED** |
| Frontend fonts | Google Fonts is a runtime third-party dependency; rural connectivity and privacy implications. | **RISK (P3)** |
| Offline/rural networks | No service worker, offline queue or retry UX evidence. | **NOT VERIFIED** |

### 8.3 Recommended capacity test plan (later stage, non-destructive)

Use an isolated staging copy, never the development database:

1. **Baseline single-user latency** for login, dashboard, listing browse, offer creation, contract, delivery, settlement and notification endpoints.
2. **Read load:** 25 / 50 / 100 virtual users for 15 minutes; record p50/p95/p99, error rate, CPU, RSS and SQLite lock waits.
3. **Write contention:** concurrent listing/offer/contract creation at 5 / 10 / 20 writers; measure `database is locked` errors and retry behavior.
4. **Vision concurrency:** 1 / 2 / 4 simultaneous 8 MB image analyses; measure latency, memory peak and impact on concurrent read APIs.
5. **Soak test:** 2–4 hours at expected pilot load to detect leaks and disk growth.
6. **Frontend:** Lighthouse on a mid-range Android profile over throttled 3G/4G; target usable first load and route transitions.
7. **Recovery:** restart under load and verify session survival, DB integrity and no orphaned WAL.

Proposed acceptance targets (to be agreed, not yet met): p95 < 1 s for read APIs, p95 < 3 s for normal writes excluding inference, vision p95 < 10 s per image at pilot concurrency, error rate < 1%, no `database is locked` errors under the agreed pilot load.

**Performance status: NOT VERIFIED for production capacity; RISK for SQLite write contention and CPU inference under concurrency.**

---

## 9. Backup and disaster recovery assessment

### 9.1 What exists

- `manage_db upgrade` creates a consistent SQLite snapshot using the SQLite backup API, verifies `integrity_check` and the recorded Alembic revision, and automatically restores it if a SQLite upgrade raises.
- The snapshot is retained after a successful upgrade and its path is printed.
- `backend/README.md` documents manual copying of the database and its `-wal`/`-shm` sidecars before bootstrap, adoption, upgrade or repair.
- The test suite covers verified-backup revision checks, corrupted-backup rejection, locked-database restore refusal and automatic restore after an injected migration failure.
- Stage 6.8 executed a disposable bootstrap, `status` and `verify`, proving the migration/bootstrap path on an isolated database.

### 9.2 What does not exist

| Capability | Status | Notes |
|---|---|---|
| Scheduled database backups | **GAP (P0)** | No cron, timer, cron job or backup command in `manage_db`. |
| Off-host backup storage | **GAP (P0)** | Snapshots are written to a system temporary directory on the same host. |
| Backup encryption | **GAP (P1)** | No encryption at rest or in transit for backups. |
| Backup retention | **GAP (P2)** | No policy; temporary snapshots may be deleted by OS cleanup. |
| Media backup | **GAP (P1)** | `backend/media/` is not included in the database snapshot. Uploaded images would be lost. |
| Model/release artifact backup | **GAP (P2)** | Weights are local files; no artifact repository or release bundle. |
| Documented restore procedure | **PARTIAL** | README covers manual copy and upgrade restore; no end-to-end production runbook. |
| Restore drill | **NOT VERIFIED** | No backup has been restored into a clean production-like environment and validated end to end. |
| RPO | **NOT DEFINED** | With manual backups, worst-case data loss is unbounded. |
| RTO | **NOT DEFINED** | No measured restore time. |
| DR site/region | **NONE** | Single host, single region. |
| Backup monitoring | **NONE** | No alert for failed or missing backups. |

### 9.3 Proposed RPO/RTO for the pilot

| Tier | RPO | RTO | Method |
|---|---|---|---|
| Minimum acceptable | 24 hours | 4 hours | Nightly online SQLite backup + media sync to encrypted object storage; documented restore. |
| Recommended | 15 minutes | 2 hours | Continuous WAL shipping (e.g. Litestream) + nightly full snapshot + media sync; quarterly restore drill. |
| Stretch | < 5 minutes | 1 hour | Managed PostgreSQL with PITR and warm standby; requires migration. |

These are proposals, not achieved objectives. **Backup readiness must not be claimed until a backup is restored into a clean environment and the application passes a smoke test against it.**

### 9.4 Recommended backup procedure

1. Use `sqlite3 /var/lib/anvaya/anvaya.db ".backup '/var/backups/anvaya/anvaya-$(date +%Y%m%dT%H%M%S).db'"` (online, consistent), or Litestream for continuous replication.
2. Encrypt with restic/rclone crypt or provider-side SSE-KMS.
3. Upload to S3-compatible object storage in a different failure domain.
4. Back up `backend/media/` in the same job; include model weights and release metadata in the release artifact, not the data backup.
5. Retain daily 14 days, weekly 8 weeks, monthly 12 months (adjust to policy).
6. Alert on job failure or missing snapshot.
7. Restore monthly to a disposable host, run `manage_db status`/`verify`, start the API, and smoke-test login and a read/write workflow.
8. Record restore time and evidence.

**Backup/DR status: BLOCKED — no production backup or restore capability has been demonstrated.**

---

## 10. Production-readiness gap register

### 10.1 Prioritized register

| ID | Area | Finding | Risk | Priority | Recommended action |
|---|---|---|---|---|---|
| DEP-01 | Deployment | No Dockerfile, Compose, Procfile, systemd unit, reverse proxy, TLS config, CI pipeline or production runbook. The app is started manually. | No repeatable deployment, no restart on crash, no HTTPS, no rollback path. | **P0** | Create a pinned release bundle, systemd unit, Caddy config with automatic TLS, environment template, deploy/rollback runbook and CI gates. |
| DEP-02 | Configuration | CORS is a hard-coded localhost list; `VITE_API_URL` is baked at build time. | Production browser calls fail cross-origin; rebuilding required per environment. | **P0** | Make CORS environment-driven and deploy frontend/API same-origin under `/api`, or inject the API URL at deploy time and allow the exact production origin. |
| OPS-01 | Backup/DR | No scheduled, encrypted, off-host backup; no media backup; no restore drill. Pre-upgrade temp snapshots only. | Permanent data loss on host/disk failure; no evidence recovery works. | **P0** | Implement nightly online SQLite backup + continuous WAL shipping, encrypt, ship off-host, back up media, run and record a restore drill. |
| SEC-01 | Identity | Only admin bootstrap is a demo account with the documented password `AnvayaDemo#2026`; no forced rotation or secure provisioning. | Trivial administrator takeover if seeded in production. | **P0** | Add a production admin bootstrap using a one-time secret, force password change, disable demo seeding in production, and document credential custody. |
| SEC-02 | Authentication | No rate limiting, login throttling, lockout or CAPTCHA on login, refresh, registration or inference endpoints. | Brute force, credential stuffing, account enumeration and resource exhaustion. | **P0** | Enforce edge rate limits (Caddy/Cloudflare) and per-account/per-IP application throttling with backoff and audit. |
| SEC-03 | Authentication | No self-service password reset and no admin-initiated reset; only authenticated change-password. | Locked-out users; shared credentials; support burden. | **P1** | Add token-based reset over a verified channel, single-use expiry, audit, and an admin-assisted reset with forced rotation. |
| SEC-04 | Sessions | Access token 120 min, refresh token 14 days, both in `localStorage`; no CSP. | XSS or shared-device theft gives long-lived access. | **P1** | Reduce access TTL to ~15 min and refresh to ≤7 days; prefer an HttpOnly/Secure/SameSite refresh cookie; add CSP. |
| SEC-05 | Web security | No CSP, HSTS, `X-Content-Type-Options`, `Referrer-Policy` or frame protection. | XSS impact, clickjacking, downgrade and MIME-sniffing attacks. | **P1** | Set headers at Caddy/app; roll out a tested CSP; enable HSTS after HTTPS is stable. |
| SEC-06 | Supply chain | `requirements.txt` uses lower-bound pins only; no Python lockfile/hashes; no npm audit or pip-audit gate. | Unreproducible builds; unexpected breaking or vulnerable dependencies. | **P1** | Generate a locked, hashed Python dependency set; commit `package-lock.json` usage; run vulnerability scans in CI. |
| SEC-07 | Detection | Failed logins and refresh-token abuse are not audited or alerted. | Credential attacks go unnoticed; no forensic trail. | **P1** | Audit failed authentication with hashed identifiers, add alert thresholds and dashboards. |
| DB-01 | Database integrity | SQLite foreign-key enforcement is off (`PRAGMA foreign_keys = 0`); no connection hook enables it. | Orphaned records and skipped cascades in commercial data. | **P1** | Check existing orphans, enable `PRAGMA foreign_keys = ON` per connection, add integrity tests and a migration/cleanup plan. |
| DB-02 | Database availability | Single SQLite file on the application host; no replication, PITR, HA or encryption at rest. | Host loss or corruption causes downtime/data loss; disk exposure reveals all data. | **P1** | Accept for pilot with disk encryption and off-host backups; define PostgreSQL exit criteria and test migration before scaling. |
| DB-03 | Migration operations | Development DB at `0018` while code head is `0026`; no production rehearsal on a full real-data copy with rollback. | Upgrade failure or extended outage during go-live. | **P1** | Rehearse freeze → backup → `manage_db upgrade` → `status`/`verify` → smoke test → rollback on a byte-copy with representative data. |
| OPS-02 | Observability | No uptime monitoring, metrics, APM, error tracking, structured logs, aggregation or retention. | Outages and performance regressions are invisible; no incident evidence. | **P1** | Add external uptime checks, Sentry, structured request logs with IDs, host/DB/disk metrics and alert routing. |
| OPS-03 | Health checks | `/health` returns HTTP 200 when degraded, exposes the DB error string, and has no separate readiness/liveness. | Load balancers route traffic to a broken instance; information disclosure. | **P1** | Return 503 on DB failure, use a generic body, add `/health/live` and `/health/ready`, and wire them to supervision/monitoring. |
| PERF-01 | Capacity | No load, soak, concurrency or memory test; single writer + CPU inference + no request timeout. | Pilot load can cause lock timeouts, CPU starvation and latency collapse. | **P1** | Run the §8.3 plan on staging; set worker/thread/timeout limits and capacity thresholds; retest before onboarding users. |
| OPS-04 | Disk/storage | No quota, retention or alerting for DB growth, WAL, media, logs or backups. | Disk exhaustion causes a full outage and possible corruption. | **P1** | Monitor disk usage, set retention for media/logs/backups, cap uploads and alert at 70/85/95%. |
| DEP-03 | Release control | No versioned releases, CI gates, migration gate or rollback procedure; UI and API deployed independently. | Failed deploy is hard to detect and slow to reverse. | **P1** | Use immutable release directories/symlink, a previous-release rollback, CI test/build gates and an approved deploy checklist. |
| DEP-04 | Environment parity | No staging environment or production smoke test. | Production-only failures in CORS, TLS, migrations, uploads and auth. | **P1** | Provision a small staging host with the same topology; run an end-to-end smoke script before and after each release. |
| DEP-05 | Release traceability | 85 modified and 94 untracked files; no committed/tagged release candidate. | Artifact cannot be reviewed, reproduced or tied to a commit. | **P1** | Review and commit the Stage 5/6 work after approval; tag a release candidate; build only from a clean commit. |
| SEC-08 | Authentication | No MFA, including for administrators. | Password compromise gives full admin access. | **P2** | Add TOTP/WebAuthn for admin and high-value buyer accounts; require it before public launch. |
| SEC-09 | Uploads | Listing/quality uploads trust MIME type and suffix; no image decode or magic-byte verification. | Malicious or polyglot files stored; future serving could turn this into an exploit path. | **P2** | Decode and re-encode all uploaded images, enforce pixel limits and store outside the web root. |
| SEC-10 | Identity | No email or phone verification. | Fake accounts, mistyped contact data, weak account recovery. | **P2** | Add verification tokens and gate sensitive actions on verified contact details. |
| SEC-11 | Information exposure | `/docs` and `/redoc` are public in all modes. | API surface and schemas aid attackers. | **P2** | Disable in production or restrict to an authenticated admin/VPN path. |
| SEC-12 | Privacy/logging | Audit retains IP and user agent indefinitely; no PII classification, retention or deletion policy; exception logs may contain request detail. | Privacy/regulatory exposure and log bloat. | **P2** | Define PII fields and retention, redact logs, restrict audit access and add a deletion/export policy. |
| SEC-13 | Secrets | Secrets live in an environment file; no managed store, access audit or rotation drill. | Leak/over-broad access; no emergency rotation. | **P2** | Use the host's secret manager or a root-owned `0600` env file, restrict access, document rotation. |
| NOTIF-01 | Notifications | In-app only; reminders are generated lazily on read; no worker, email, SMS or push. | Users miss deadlines and commercial events. | **P2** | Add a scheduled worker and at least email notifications; add SMS/WhatsApp only after provider/DLT readiness. |
| MEDIA-01 | File storage | Uploaded media is local, not served, not lifecycle-managed and not backed up; API returns local path strings. | Broken images, orphaned files, data loss and path disclosure. | **P2** | Serve media through an authenticated endpoint or object storage, store opaque keys, add lifecycle and backup. |
| DATA-01 | Data operations | Market ingestion is manual/CLI, depends on `data.gov.in`, and `ALLOW_DEMO_DATA` defaults to true. | Stale data, ingestion gaps, demo data in production. | **P2** | Add a scheduled ingestion job with retries and freshness alerts; default demo data to false in production. |
| DOC-01 | Documentation | README/docs publish demo credentials and claim escrow/NABARD/e-NAM capabilities not implemented (agreements are record-only). | Credential leakage and misleading commercial/legal claims. | **P2** | Remove credentials from production docs; align feature claims with the implemented record-only scope and obtain legal review. |
| OPS-05 | Incident response | No runbook, severity model, on-call rota, status page or post-incident review. | Slow, ad-hoc recovery and poor stakeholder communication. | **P2** | Write a one-page incident runbook, define severity/contacts, and rehearse one tabletop exercise. |
| DB-04 | PostgreSQL | PostgreSQL URL is accepted but migrations, queries, backup and restore are unverified; `0020` is SQLite-specific. | A premature switch could corrupt data or block upgrades. | **P3** | Keep SQLite for the pilot; build and test a PostgreSQL migration/backup path before any switch. |
| DEP-06 | Frontend delivery | Google Fonts is a runtime third-party dependency; no self-hosting or SRI. | Privacy, availability and latency risk on rural networks. | **P3** | Self-host fonts and serve with long-lived cache headers. |
| PERF-02 | Frontend budget | 304 kB main bundle / 89 kB gzip; no performance budget or prefetch strategy. | Slower first load on low-end devices; regressions unnoticed. | **P3** | Add bundle budgets, route prefetch for top journeys and Lighthouse CI. |
| SEC-14 | JWT operations | Single HS256 secret, no `kid`, no dual-key rotation. | Rotation requires mass logout; no staged key rollover. | **P3** | Add key IDs and a documented dual-key rotation window. |

### 10.2 Confirmed findings versus assumptions

**Confirmed by repository inspection or executed read-only checks:**

- Git baseline, protected tag, uncommitted work and development DB revision.
- Absence of deployment artifacts and CI.
- Hard-coded CORS and build-time `VITE_API_URL`.
- Public `/docs` and `/redoc`.
- No rate limiting, login lockout, password-reset flow or MFA.
- Demo admin seed with fixed documented password.
- Token storage in `localStorage`, 120-minute access TTL and 14-day refresh TTL.
- scrypt hashing, JWT validation, refresh rotation/replay revocation and role guards.
- 8 MB upload cap, MIME allow-list and missing decode for listing/quality uploads.
- SQLite WAL/busy timeout, `PRAGMA foreign_keys = 0`, schema verification and 26 migrations.
- No background worker/scheduler; in-app notifications; manual OGD ingestion.
- No scheduled/off-host/encrypted backup or production restore evidence.
- No monitoring, error tracking or process supervision.
- 46 tables, 211 route handlers, 112 backend modules, 24 frontend test files.
- Test and build evidence recorded in Stage 6.8 reports.

**Assumptions requiring verification (not established by this audit):**

1. Expected pilot concurrency, peak uploads and data growth are unknown; capacity thresholds are proposals.
2. Whether the pilot is invite-only or publicly reachable changes the priority of MFA, WAF and rate limiting.
3. The production administrator identity, credential delivery method and custody are undefined.
4. Email/SMS delivery requirements and India DLT registration for SMS are undefined.
5. Data-residency, consent, retention and deletion obligations under applicable Indian law (including DPDP) have not been assessed by counsel.
6. The commercial/legal meaning of "escrow", "NABARD" and "e-NAM" claims in the README has not been validated; the implementation is record-only.
7. Payment/settlement behavior is treated as record-keeping; no real payment gateway or escrow integration was verified.
8. `data.gov.in` API quota, terms, licence and long-term availability are unverified.
9. The chosen hosting region, provider pricing and backup storage cost are unverified.
10. PostgreSQL compatibility and migration effort are unverified.
11. Resident memory and inference latency are estimates until measured.
12. Existing data may contain foreign-key orphans; this must be checked before enabling enforcement.
13. Restore time depends on database size, media volume and network; no measurement exists.
14. Browser/device mix and offline expectations for farmers are unknown.
15. Legal review of farmer/buyer terms, privacy notices and data processing agreements is outstanding.

---

## 11. Recommended deployment architecture

### 11.1 Primary recommendation — single VPS, same-origin, SQLite

```text
                    Internet
                       │  HTTPS (443)
                       ▼
        ┌──────────────────────────────┐
        │ Caddy (TLS, HTTP→HTTPS)      │
        │  /            → dist/ SPA    │
        │  /api/*       → 127.0.0.1:8000│
        └──────────────┬───────────────┘
                       │ loopback HTTP
                       ▼
        ┌──────────────────────────────┐
        │ systemd: anvaya-api          │
        │ uvicorn, 1 worker            │
        │ FastAPI + CPU inference      │
        └──────────────┬───────────────┘
                       │ SQLAlchemy
                       ▼
        ┌──────────────────────────────┐
        │ SQLite WAL                   │
        │ /var/lib/anvaya/anvaya.db    │
        │ media/ on persistent disk    │
        └──────────────┬───────────────┘
                       │ encrypted snapshots / WAL shipping
                       ▼
        ┌──────────────────────────────┐
        │ S3-compatible object storage │
        │ different failure domain     │
        └──────────────────────────────┘

Monitoring: external uptime check + Sentry + host/DB/disk metrics + alert channel
```

**Why this architecture:**

- It matches the existing code without requiring a database migration.
- Same-origin serving eliminates CORS for the browser and avoids rebuilding the frontend for different environments.
- One Uvicorn worker respects SQLite's single-writer model and keeps model memory predictable.
- Caddy provides automatic Let's Encrypt TLS, HTTP→HTTPS redirect, compression, static caching and security headers with minimal configuration.
- A single 2 vCPU / 4 GB VPS is a realistic pilot starting point; 4 vCPU / 8 GB if vision concurrency is material.
- Backup storage is off-host and independent of the VPS provider's snapshot feature.

**Components and responsibilities:**

| Component | Recommendation |
|---|---|
| Frontend hosting | Caddy serving `dist/` from the same VPS (variant: Cloudflare Pages with explicit CORS) |
| Backend hosting | Linux VPS (Ubuntu 24.04 LTS or equivalent), Python 3.12/3.13, dedicated service user |
| Database | SQLite on local SSD at `/var/lib/anvaya/anvaya.db`, mode `0600`, disk encryption |
| File storage | `/var/lib/anvaya/media/`, backed up with the database; serve through an authenticated route |
| Domain and HTTPS | `app.<domain>`; Caddy + Let's Encrypt; HSTS after validation; API under `/api` |
| Reverse proxy | Caddy; request size limit, timeouts, security headers, access logs |
| Secret management | Root-owned `/etc/anvaya/anvaya.env` mode `0600` consumed by systemd; rotate `SECRET_KEY` deliberately |
| Process supervision | systemd unit with `Restart=always`, boot start, resource limits and journald logging |
| Monitoring | External uptime check on `/api/v1/health/live`; Sentry; node_exporter or provider metrics; disk/DB alerts |
| Backup | Nightly online SQLite backup + media sync, encrypted with restic, shipped to S3-compatible storage; optional Litestream for 15-minute RPO |
| Deployment | Immutable release directory + `current` symlink; build frontend with `VITE_API_URL=/api/v1`; install locked Python deps; stop writes, `manage_db upgrade`, `status`/`verify`, restart, smoke test, rollback on failure |

**Indicative monthly cost:** VPS $6–15, object storage $1–5, domain $10–15/year, monitoring free–$20; total roughly **$10–30/month** excluding taxes and support labor. Confirm current provider pricing.

### 11.2 Alternative — static frontend + API VPS

Use Cloudflare Pages/Netlify for `dist/` and a smaller API VPS. This improves static delivery and isolates the frontend, but introduces a second origin, requires exact production CORS and a rebuild-time `VITE_API_URL`, and does not remove the single API host or SQLite. It is a reasonable variant if the frontend must be on a CDN, not the default recommendation.

### 11.3 Not recommended now

- **PaaS + managed PostgreSQL:** operationally attractive, but the PostgreSQL migration path is unverified and the CPU inference workload is a poor fit for small containers.
- **Serverless:** incompatible with local SQLite and expensive/slow for PyTorch inference.
- **Kubernetes:** disproportionate complexity for a single-instance pilot.

### 11.4 Deployment process (recommended, not executed)

1. Review and commit the release candidate; tag it; build only from that commit.
2. Build the frontend with `VITE_API_URL=/api/v1`; produce a checksummed artifact.
3. Create a release directory containing `dist/`, backend source, model weights and a locked dependency set.
4. Install dependencies into a release-local virtual environment; run tests and `tsc` in CI.
5. Put the API in maintenance/read-only mode; take an online SQLite backup; copy it off-host.
6. Run `manage_db upgrade`; run `manage_db status` and `verify`; abort and restore on failure.
7. Switch the `current` symlink; restart the systemd unit; wait for readiness.
8. Run the smoke script: health, login, dashboard, listing read, notification read, one controlled write.
9. Monitor errors and latency for 30 minutes; roll back the symlink and, if needed, the database snapshot on failure.
10. Record release version, migration revision, backup path and smoke-test evidence.

**Architecture status: RECOMMENDED but not provisioned or verified.**

---

## 12. Prioritized remediation roadmap

Effort figures are rough engineering estimates, not commitments.

### Phase 0 — Deployment foundation (before any real user)

| Item | Action | Exit criterion |
|---|---|---|
| DEP-05 | Review and commit the working tree; tag a release candidate | Clean, reproducible build from a commit |
| DEP-01 | Provision VPS, service user, systemd, Caddy/TLS, directories, environment file | HTTPS endpoint survives reboot and crash |
| DEP-02 | Same-origin `/api` proxy and env-driven CORS | Browser login works from the production origin |
| SEC-01 | Replace demo seed with secure admin bootstrap and forced rotation | No demo credentials in production |
| SEC-02 | Edge and application rate limits, login backoff | Brute-force test is throttled and audited |
| OPS-01 | Nightly encrypted off-host backup + media backup | Backup exists off-host and is monitored |
| OPS-03 | Liveness/readiness endpoints; 503 on DB failure | Supervisor and monitor use correct semantics |
| DEP-03 | Versioned release + rollback; CI test/build gates | One successful rollback rehearsal |

**Rough effort: 6–10 engineer-days.** Exit: staging deployment passes an end-to-end smoke test.

### Phase 1 — Pilot gate (before onboarding users)

| Item | Action | Exit criterion |
|---|---|---|
| SEC-03 | Password reset and admin-assisted reset | Recovery tested end to end |
| SEC-04/05 | Shorter tokens, safer storage, CSP/security headers | Header and token review passes |
| SEC-07 | Failed-login audit and alerting | Simulated attack produces alerts |
| DB-01 | Enable foreign keys after orphan check | Integrity tests pass with enforcement on |
| DB-03 | Rehearse upgrade on a real-data copy | Documented upgrade and rollback within RTO |
| SEC-06 | Lock dependency versions and add vulnerability scan | Reproducible install; no high findings |
| OPS-02 | Uptime, Sentry, logs, host/DB/disk metrics | Alert reaches the on-call channel |
| OPS-04 | Retention and disk alerts | 70/85/95% alerts tested |
| PERF-01 | Load, write-contention and vision-concurrency tests | Agreed pilot load meets latency/error targets |
| DEP-04 | Staging environment and smoke script | Same topology as production |
| OPS-05 | Incident runbook and contacts | Tabletop exercise completed |
| OPS-01 | Restore drill into clean environment | Measured RTO and verified data |

**Rough effort: 10–15 engineer-days.** Exit: all P0 and P1 items closed with evidence. Only then a **conditional, invite-only pilot** may be considered.

### Phase 2 — 30–60 days after pilot start

- MFA for administrators and high-value buyers.
- Email notifications and a scheduled reminder/ingestion worker.
- Media serving, lifecycle and backup verification.
- PII classification, retention and redaction.
- Independent penetration test and remediation.
- PostgreSQL migration spike and exit-criteria decision.
- Read-only status page and support process.

### Phase 3 — 60–90 days

- PostgreSQL migration if write concurrency or availability requires it.
- HA/warm standby and tested regional recovery.
- JWT key rotation with `kid`.
- Frontend performance budgets, offline behavior and font self-hosting.
- Formal DR game day and security review cadence.

---

## 13. Outstanding questions and assumptions

1. **Pilot shape:** How many users, which roles, expected concurrent sessions, peak uploads and data volume? This determines sizing and the load-test acceptance thresholds.
2. **Exposure:** Is the pilot invite-only, VPN-restricted or publicly reachable? Public exposure raises the priority of MFA, WAF and abuse monitoring.
3. **Administrator:** Who owns the production admin account, how is the credential delivered, and who can rotate or recover it?
4. **Recovery contacts:** Who is on call, what is the escalation path, and what uptime is promised to pilot participants?
5. **Notifications:** Is email sufficient for the pilot, or are SMS/WhatsApp required? SMS in India requires DLT registration and a provider decision.
6. **Legal/compliance:** What are the consent, privacy-notice, retention and deletion obligations for farmer and buyer data? Has counsel reviewed the terms?
7. **Commercial claims:** Are "escrow", "NABARD" and "e-NAM" descriptions in the README aspirational or contractual? The implementation is record-only and must not be represented as a regulated escrow service.
8. **Payments:** Are settlements purely recorded, or is a real payment gateway/escrow integration expected? None was verified.
9. **Market data:** What are the `data.gov.in` quota, licence and availability constraints, and what freshness SLA is required?
10. **Hosting:** Which provider, region and budget are approved? Are backups required to remain in India?
11. **RPO/RTO:** Does the business accept a 24-hour RPO/4-hour RTO for the pilot, or is 15 minutes/2 hours required?
12. **PostgreSQL:** Is there a committed timeline or scale trigger for leaving SQLite?
13. **Data quality:** Does the existing production-like dataset contain foreign-key orphans or duplicate business codes? This must be checked before enabling enforcement.
14. **Capacity:** What is the measured resident memory and inference latency on the intended host? Current figures are estimates.
15. **Security assurance:** Is an independent penetration test required before the pilot, or can it follow a limited invite-only phase?

**Assumption:** the pilot is a limited, supervised deployment in India with invited participants, not an open public launch. If that assumption is wrong, the P0/P1 set must be expanded.

---

## 14. Final production-readiness verdict

### Verdict: **BLOCKED — NOT PRODUCTION-READY**

ANVAYA NOVA has a solid functional core and unusually strong schema/migration discipline for its stage. The authentication primitives, refresh-token rotation, role guards, audit trail, upload limits and test coverage are credible foundations. The Stage 6.8 evidence supports **TESTED**, not **ACCEPTED**, and does not establish production readiness.

Production deployment is blocked by five critical gaps:

1. **No deployable production package or runtime:** no supervision, TLS, reverse proxy, CI or runbook.
2. **No viable production network configuration:** CORS is localhost-only and the API URL is build-time.
3. **No recoverable data position:** no scheduled off-host backup, no media backup, no restore drill.
4. **Unsafe administrator bootstrap:** a demo admin with a documented password and no secure provisioning.
5. **No authentication abuse controls:** no rate limiting or login throttling on an internet-facing login.

A further fifteen P1 gaps cover password recovery, token hardening, security headers, foreign-key enforcement, database availability, migration rehearsal, dependency locking, observability, health semantics, capacity testing, disk retention, release control, staging, failed-login auditing and release traceability.

**What would change the verdict:**

- All P0 and P1 items closed with recorded evidence.
- A production-like staging deployment passes the full smoke test.
- A backup is restored into a clean environment within the agreed RTO and validated.
- Load, write-contention and vision-concurrency tests meet the agreed pilot thresholds.
- Security review (and, if required, an independent penetration test) is complete.
- The pilot is explicitly limited, supervised and supported.

Until then, the correct statement is: **the application is functionally tested; production deployment is blocked; real-world pilot readiness is not established.** No security certification, penetration-test result or production-readiness claim is made by this report.

---

## Appendix A — Evidence index

| Evidence | Location |
|---|---|
| Stage 6.8 integration test report | `reports/STAGE6_8_INTEGRATION_TEST_REPORT.md` |
| Stage 6.8 pilot readiness report | `reports/STAGE6_8_PILOT_READINESS_REPORT.md` |
| Stage 6 implementation tracker | `reports/STAGE6_IMPLEMENTATION_TRACKER.md` |
| Backend startup and schema verification | `backend/app/main.py`, `backend/app/database/init_db.py`, `backend/app/database/schema.py` |
| Auth and token lifecycle | `backend/app/core/security.py`, `backend/app/core/deps.py`, `backend/app/services/auth_service.py` |
| Configuration and CORS | `backend/app/config.py`, `backend/app/main.py` |
| Database engine and WAL | `backend/app/database/engine.py`, `backend/app/database/session.py` |
| Migration/bootstrap/backup tooling | `backend/scripts/manage_db.py`, `backend/alembic/` |
| Upload handling | `backend/app/middleware/upload_limit.py`, `backend/app/services/listings_service.py`, `backend/app/services/quality_service.py` |
| Vision inference | `backend/app/services/vision_service.py`, `backend/app/models/weights/` |
| Notifications | `backend/app/services/notifications_service.py`, `backend/app/routes/notifications.py` |
| Market ingestion | `backend/app/services/market_ingestion_service.py` |
| Frontend API client and token storage | `src/lib/apiClient.ts`, `src/lib/auth.tsx` |
| Demo seed | `backend/scripts/seed_demo.py` |
| Environment template | `.env.example` |
| Local operations documentation | `backend/README.md` |
| Root product claims and credentials | `README.md` |

## Appendix B — Assessment limitations

- No production environment, staging environment, domain or TLS endpoint existed to test.
- No penetration test, vulnerability scan, WAF test, load test or restore drill was performed.
- No PostgreSQL instance was provisioned or tested.
- No external accounts, hosting, domains or services were purchased or created.
- No application code, infrastructure, database, Git history, staging area or branch state was modified; the only new file is this report.
- The development database was inspected read-only and remains at revision `0018_market_ingestion_enhancements` with `quick_check=ok`; it was not migrated, copied over or deleted.
- Findings reflect the working tree as inspected on 13 December 2026 and must be revalidated after remediation or further commits.
