# Stage 6.8 — Pilot Readiness Report

Status: **BLOCKED for a real-world pilot**. Functional and authorization verification passed on
disposable data; the operational prerequisites that a real pilot depends on (production hosting,
TLS/CORS, process supervision, off-host backup, monitoring, abuse protection and participant
onboarding) are not in place.

Scope: Stage 6.8 validation and stabilization only. No Stage 7 work, no new product features, no
changes to the tomato vision models, and no real external participants were used. This report does
not claim that a pilot has run.

## 1. What "pilot readiness" means here

Two different questions are separated throughout this report:

1. **Is the implemented product functionally ready to be piloted?** — answered by executed
   integration, security, migration, recovery and performance tests on disposable data.
2. **Is the operating environment ready to run a real pilot?** — answered by inspection of the
   deployment, backup, monitoring, security and onboarding arrangements in the repository.

A PASS on the first question does not imply a PASS on the second. No production deployment, real
participant, live organisation verification, payment, delivery, SMS/email notification or load test
was performed.

## 2. Readiness summary

| Area | Status | Basis |
| --- | --- | --- |
| End-to-end farmer → industry workflow (verification, requirements, listings, matching, enquiries, negotiation, agreements, notifications, dashboards) | **PASS** | 5 integration tests on isolated TEST DATA; full workflow and cross-surface consistency assertions. |
| Backend authorization, isolation and transition safety | **PASS** | 8 security tests covering 401/403/404, farmer and organisation isolation, admin-only actions, privacy, manipulated IDs, suspension and stale/duplicate writes. |
| Schema and migration chain through `0026_notification_dashboards` | **PASS** | 101 schema/migration tests; exactly one Alembic head; fresh bootstrap on a disposable database reached `0026` and verified. |
| Backup and recovery *tooling* | **PASS** | `manage_db` verified pre-upgrade snapshot, automatic restore on failed SQLite migration, WAL-safe copy, corrupted-backup rejection and locked-database restore refusal are covered by tests. |
| Backup and recovery *operations* | **BLOCKED** | No off-host backup schedule, retention policy, encryption or restore drill exists in the repository or was performed. |
| Production deployment | **BLOCKED** | No Dockerfile, Compose file, process manager, reverse proxy or CI/CD configuration; CORS origins are hard-coded to localhost. |
| HTTPS / transport security | **BLOCKED** | TLS termination is not configured; deployment must place the app behind a TLS reverse proxy. |
| Monitoring and alerting | **BLOCKED** | A health endpoint and process logs exist, but no metrics, alerting, log aggregation or uptime checks. |
| Abuse protection and login throttling | **BLOCKED** | No rate limiting or account lockout is implemented in the application. |
| Account lifecycle for pilot users | **BLOCKED** | No password-reset/forgot-password flow and no production administrator-provisioning procedure; the only seeding script creates clearly labelled demo accounts with a default password. |
| External notification delivery (SMS/WhatsApp/email) | **NOT APPLICABLE** | The implementation is in-app notifications only; a pilot that requires out-of-band delivery would need additional work not in Stage 6.8 scope. |
| Load, soak and concurrency-at-scale testing | **NOT TESTED** | Only structural query-count and repeated-read checks were run; no load generator or production-like database was used. |
| PostgreSQL deployment | **NOT TESTED** | The code and documentation describe PostgreSQL as configurable, but all verification used SQLite. |
| Real participant onboarding and verification | **BLOCKED** | No real organisations, farmers or buyers were contacted or verified; `TEST DATA` records are disposable. |
| Real-world pilot execution | **NOT STARTED** | No pilot was run, and no pilot result is claimed. |

## 3. Functional readiness (PASS)

The complete Stage 6.1–6.7 workflow was exercised end to end through the public API against a
disposable SQLite database:

- industry registration, review submission, admin evidence-backed verification and rejection;
- procurement requirements through draft/edit/publish, with lifecycle history;
- farmer listings through draft/edit/publish, including image upload/removal;
- matching in both directions (farmer listing → industry requirements and industry requirement →
  farmer listings) with factor explanations and explicit handling of missing coordinates;
- enquiries with duplicate prevention and idempotent replay, review, information request/response,
  acceptance, rejection and history;
- negotiations with proposals/counterproposals, explicit acceptance and frozen agreed terms;
- procurement agreements with draft → confirmed → in progress → completed transitions and history;
- in-app notifications for both parties and farmer/buyer/admin dashboards whose counts agree with
  the persisted rows;
- consistency checks showing no duplicate business rows, no orphaned partial records on rejected
  transitions, and stable repeated reads.

Detailed evidence, test names and counts are in `reports/STAGE6_8_INTEGRATION_TEST_REPORT.md`.

The workflow is a **record-keeping and negotiation** flow. An accepted enquiry or a confirmed
agreement is not proof of payment, physical delivery, logistics or quality settlement.

## 4. Security readiness (PASS for the tested scope)

Backend authorization was verified independently of the frontend:

- unauthenticated access to protected routes returns 401;
- a farmer cannot read or mutate another farmer's listing, enquiry, negotiation or agreement (404);
- one buyer organisation cannot read or mutate another organisation's requirements, enquiries,
  negotiations or agreements (404), and list endpoints are scoped to the caller;
- farmer and buyer roles receive 403 on administrator-only verification, suspension and monitoring
  operations;
- private contact details are withheld from non-owners and exposed only to the owner or an
  administrator;
- manipulated or unknown identifiers return 404 instead of leaking existence;
- invalid lifecycle transitions are rejected without creating partial records;
- suspended or unverified industries cannot accept enquiries, resume requirements or create
  agreements; reinstatement returns the industry to pending verification;
- duplicate and stale writes are idempotent or return 409 with no side effects.

Residual security gaps outside that scope are listed in section 2 and section 7: no rate limiting,
no login lockout, no password reset, no MFA and no production CORS configuration.

## 5. Data and migration readiness

- Code migration head: `0026_notification_dashboards`. Alembic reports exactly one head.
- The development database `backend/anvaya_nova.db` remains at
  `0018_market_ingestion_enhancements` and was neither migrated nor modified during Stage 6.8.
- A disposable database was bootstrapped from empty using the documented command. It reached
  `0026_notification_dashboards`; `manage_db status` reported `at head: True`,
  `schema: schema matches metadata`, `data invariants: ok`, and `manage_db verify` exited 0.
- The migration suite verifies upgrade paths, row preservation, drift detection, verified
  pre-upgrade snapshots, automatic restore after an injected migration failure, corrupted-backup
  rejection and locked-database restore refusal.
- **Production/pilot data is not ready yet.** Provisioning a pilot database, upgrading it through
  the migration chain with a verified backup, and a restore rehearsal remain operator tasks and were
  not performed here.

## 6. Deployment readiness (BLOCKED)

Repository inspection found:

- `backend/requirements.txt` lists runtime and test/ML dependencies with lower-bound pins only; there
  is no lockfile, so builds are not byte-for-byte reproducible.
- The backend is started with Uvicorn. There is no Dockerfile, Compose file, Procfile, systemd unit,
  reverse-proxy configuration or CI/CD workflow.
- Startup fails closed if the database is not at the Alembic head or if schema/data verification
  fails. This is correct for safety but means a deployment cannot start against an un-migrated
  database.
- `GET /api/v1/health` reports service, version, database connectivity and timestamp. It still
  returns HTTP 200 with `"status": "degraded"` when the database check fails, so uptime monitoring
  must inspect the body, not only the status code.
- CORS origins are hard-coded to `localhost`/`127.0.0.1` ports 3000, 3001 and 5173. Serving the
  frontend from a real domain requires a code change and redeploy, not configuration.
- The frontend reads `VITE_API_URL` at build time; the API base URL is baked into the production
  bundle. Changing the backend host requires rebuilding the frontend.
- Uploaded listing/quality images are stored on local disk under the git-ignored `backend/media/`.
  There is no object storage, retention policy or media backup.
- The database is a single SQLite file with WAL mode. That is adequate for a small controlled pilot
  but provides no horizontal scaling, managed failover or built-in point-in-time recovery.
- PostgreSQL is described as supported by configuration, but no PostgreSQL run, migration or backup
  path was verified in Stage 6.8.

## 7. Operational gaps that block a real pilot

The following must be resolved before any real participant is invited:

1. **Hosting and TLS** — provision a host, a TLS-terminating reverse proxy, a stable domain and
   firewall rules; make CORS origins environment-configurable.
2. **Process supervision** — run the API under a supervisor that restarts on failure and enforces
   resource limits; serve the built frontend from static hosting or the same proxy.
3. **Pilot database** — create a dedicated database (not the development file), take a verified
   backup, run `manage_db upgrade`, run `status`/`verify`, and record the resulting revision.
4. **Off-host backup** — encrypted, scheduled SQLite snapshots (or managed PostgreSQL backups) with
   retention, an owner, and a documented restore drill. A same-disk copy is not sufficient.
5. **Monitoring and alerting** — parse the health response body, alert on degradation and 5xx rate,
   watch disk space (database, WAL and media), and retain logs.
6. **Abuse protection** — add rate limiting and login throttling at the proxy or application layer.
7. **Account operations** — define how real administrators are created without the demo seeding
   script, how users reset forgotten passwords, and how accounts are disabled after a pilot.
8. **Participant onboarding** — recruit and verify real organisations, obtain consent for data use,
   explain that agreements are records and not payment/delivery, and provide a support contact.
9. **Capacity check** — run a load test at the expected pilot concurrency and observe database lock
   behaviour; the current evidence is structural, not a throughput measurement.
10. **Incident and rollback plan** — name the on-call contact, the rollback procedure (restore the
    verified pre-upgrade backup) and the communication path.

## 8. What was completed, and what was not

Completed in Stage 6.8:

- baseline audit of repository, branch, HEAD, protected checkpoint, working tree, reports, backend,
  frontend and migration state;
- new integration, security and performance test suites on isolated TEST DATA;
- re-run of schema/migration and Stage 6.5–6.7 regression suites;
- full backend and frontend regression runs — **744 passed, 1 skipped** backend; **24 files /
  142 tests passed** frontend; TypeScript clean; production build succeeded;
- disposable fresh-bootstrap/status/verify smoke test;
- deployment, backup, monitoring and account-lifecycle inspection;
- this readiness assessment with explicit blockers.

Not completed:

- no production or staging deployment;
- no real domain, TLS certificate, CORS change or process supervisor;
- no off-host backup or restore drill;
- no load test;
- no PostgreSQL verification;
- no real participant recruitment, onboarding or verification;
- no real-world pilot.

## 9. Verdict

- **Implementation completed:** yes for Stage 6.1–6.7, as recorded in their reports; Stage 6.8 added
  tests and documentation only.
- **Integration testing passed:** yes for the executed scope — full backend **744 passed, 1 skipped,
  0 failed**, full frontend **24 files / 142 tests passed**, TypeScript clean and production build
  successful. Exact suite details are in `reports/STAGE6_8_INTEGRATION_TEST_REPORT.md`.
- **Pilot preparation completed:** partially. Test evidence and this prerequisite checklist exist,
  but the operational setup has not been performed.
- **Real-world pilot completed:** **no**. No real organisation, farmer, buyer or transaction was
  involved, and no pilot outcome is claimed.

Recommended next step: treat the application as ready for a **controlled staging pilot with synthetic
or staff accounts**, and keep a real-world pilot **BLOCKED** until items 1–10 in section 7 are
closed and evidenced.
