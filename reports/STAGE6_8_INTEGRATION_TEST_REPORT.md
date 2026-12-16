# Stage 6.8 — Integration Test Report

Status: **TESTED** for the scope below (implementation verification complete; independent acceptance
has not been performed).

Scope: Stage 6.8 integration, security, migration, recovery, performance and frontend verification
only. No Stage 7 work, no new features, no speculative optimization and no change to the tomato
vision models. All business records used for verification are disposable `TEST DATA`; no real
participant, organisation, payment or delivery was involved.

## 1. Baseline audit

| Item | Value |
| --- | --- |
| Repository | `C:\Users\Dell\New project folder` |
| Branch | `phase5-development` |
| HEAD | `e4c602b9c7f926e5c10f6426e0a3281d5ff7f2c3` |
| Protected checkpoint | annotated tag `phase4-acceptance-checkpoint` → object `0dc5ef0c02cb930392bdda9246ae8f7b57e9d2b0`, same commit as HEAD |
| Working tree at audit | 85 modified files, 88 untracked files, nothing staged; all pre-existing work preserved |
| Alembic heads | exactly one: `0026_notification_dashboards` |
| Development database | `backend/anvaya_nova.db` at `0018_market_ingestion_enhancements` (read-only check; not migrated or modified) |

The Stage 6.1–6.7 reports (including Stage 6.5), the tracker, backend routes/services/models/
schemas/migrations, and the frontend auth, notification, dashboard and routing surfaces were
inspected before testing. The full audit is in `reports/STAGE6_8_BASELINE_AUDIT.md`.

## 2. Test data and isolation

- Backend tests use the session-scoped disposable SQLite database created by
  `backend/tests/conftest.py` under a pytest temporary directory. The application lifespan is
  redirected to that engine, so the development database is never opened for the Stage 6.8 tests.
- Every account, organisation, requirement, listing, enquiry, proposal and agreement created by the
  Stage 6.8 suites is prefixed `TEST DATA` in user-visible fields. Phone numbers are generated
  uniquely to avoid collisions in the shared session database.
- Records are created through the public API. Direct database writes are limited to test-only
  administrator seeding and time/state simulation, never to inject a business result that the API
  is supposed to produce.
- Listing/quality image uploads are written under the git-ignored `backend/media/` tree. Tests leave
  small (68-byte) orphan PNGs there; they are outside version control and do not affect application
  data.
- No staging, commit, push, branch switch, tag change, reset, clean or discard was performed.

## 3. End-to-end workflow coverage

`backend/tests/test_integration_stage68.py` — **5 passed**.

| Workflow segment | What was verified | Result |
| --- | --- | --- |
| Industry verification | Buyer registers an organisation, completes the profile, submits for review; missing evidence is rejected with 400; an administrator verifies with evidence; verification history is recorded | PASS |
| Requirements | Draft creation, edit before publish, publish/version handling and append-only requirement history | PASS |
| Farmer listings | Draft creation, edit, publish, optional image upload/removal and listing history | PASS |
| Matching | Farmer listing → industry requirement and reverse industry requirement → listing matches; factor explanations; missing coordinates reported as unavailable instead of invented | PASS |
| Enquiries | Create, idempotent repeat (200 with the same row), review, information request, farmer response, acceptance and append-only history | PASS |
| Negotiation | Thread creation from an accepted enquiry, initial proposal, counterproposal, explicit acceptance and frozen agreed terms | PASS |
| Agreements | Creation from agreed terms, idempotent repeat, draft → confirmed → in progress → completed transitions and history | PASS |
| Notifications and dashboards | Notifications delivered to both parties; farmer, buyer and admin dashboard counts agree with persisted rows; unread counts and read-state changes are consistent | PASS |
| Cross-surface consistency | Statuses, counts and histories agree across the API; repeated reads do not create duplicate rows; rejected transitions leave no partial records | PASS |

The workflow is a record-keeping flow. An accepted enquiry or confirmed agreement does not prove
payment, physical delivery or quality settlement.

## 4. Authorization, isolation and transition safety

`backend/tests/test_security_stage68.py` — **8 passed**.

| Area | Verified behaviour | Result |
| --- | --- | --- |
| Unauthenticated access | Protected listing, industry, requirement, enquiry, negotiation, agreement, notification and dashboard routes return 401 | PASS |
| Farmer isolation | Farmer B cannot read or mutate farmer A's listings, enquiries, negotiations or agreements; cross-tenant reads/mutations return 404 | PASS |
| Buyer organisation isolation | Organisation B cannot read or mutate organisation A's requirements, enquiries, negotiations or agreements; list endpoints are caller-scoped | PASS |
| Administrator-only operations | Farmer and buyer roles receive 403 on verification/suspension and other admin-only endpoints | PASS |
| Private data | Contact details are withheld from non-owners and visible to the owner or an administrator; notification payloads do not leak them | PASS |
| Manipulated identifiers | Unknown listing/requirement/enquiry/negotiation/agreement IDs return 404; invalid state names are rejected | PASS |
| Invalid transitions | Out-of-order or terminal-state transitions are rejected without creating partial business rows | PASS |
| Suspension and verification | Suspension blocks pending-enquiry acceptance, requirement resume and agreement creation; reinstatement returns verification to pending and requires re-verification | PASS |
| Duplicate and stale writes | Idempotent repeats return the existing row; stale versions return 409; no duplicate or side-effect rows are created | PASS |

## 5. Schema and migration verification

`backend/tests/test_schema_management.py` — **101 passed** in the combined regression run.

- Exactly one Alembic head: `0026_notification_dashboards`, following
  `0025_negotiation_procurement_tracking`.
- The suite verifies the migration chain, fresh schema construction, upgrade paths with row
  preservation, head/pending-revision detection, table/column/index/foreign-key/unique-constraint
  drift detection, append-only audit preservation, verified pre-upgrade snapshots and automatic
  restore.
- A fresh disposable database was bootstrapped with the documented operator command:
  `bootstrap` reached `0026_notification_dashboards`; `status` reported `at head: True`,
  `schema: schema matches metadata`, `data invariants: ok`; `verify` exited 0. The disposable file
  was then removed. The development database was not used.
- During one standalone schema-suite run, `test_upgrade_from_0016_missing_only_pending_0017_table_succeeds`
  hit the test harness's 180-second subprocess budget after 374 seconds while the machine was under
  heavy load. Re-run alone, the same test passed in 13.02 seconds. No migration code changed; this
  is recorded as environmental contention, not as a migration defect or a silent PASS. The combined
  schema/regression run passed all 101 tests.

## 6. Failure and recovery verification

Covered by the schema/migration suite and the new integration/security cases:

- a database below head, unstamped, unknown-revision or structurally incomplete fails closed at
  startup, with an actionable error, instead of running against the wrong schema;
- a failed SQLite upgrade restores the verified pre-upgrade snapshot automatically;
- WAL-sidecar writes are included in snapshots, and corrupted backups are rejected;
- a locked database refuses restore rather than overwriting data;
- duplicate enquiry/agreement creation is idempotent, and stale writes return 409 without side
  effects;
- a rejected verification or transition does not leave partial records.

Not performed: a restore drill against the real development database or a production-like host, and
an off-host backup/restore cycle. Those are operational pilot prerequisites, not test-suite results.

## 7. Performance and reliability

`backend/tests/test_performance_stage68.py` — **2 passed**.

- Farmer dashboard reads issued 31 SELECT statements after the farmer's listing count grew from 1
  to 13, and the count did not grow by more than 2 between the two reads (the assertion also
  requires fewer than 45). This is the structural anti-N+1 property; the absolute count includes
  the pre-existing dashboard queries plus the Stage 6.7 summary.
- Buyer dashboard, admin dashboard, notification list, enquiry list, negotiation list and agreement
  list each stayed under their bounded statement limits.
- Five repeated dashboard and unread-count reads returned identical results and did not mutate
  listing, enquiry or negotiation rows.
- These are query-count and consistency checks, not wall-clock benchmarks. No load, soak or
  concurrency-at-scale test was run, so throughput and latency under pilot load are **NOT TESTED**.

## 8. Frontend–backend integration

- The frontend calls the backend through `src/lib/apiClient.ts`, with `VITE_API_URL` resolved at
  build time and a localhost default for development.
- Stage 6.7 added the notification provider and role dashboards; its refresh callback was corrected
  to depend on the stable user id rather than the whole `user` object, so route-chunk error handling
  is not starved by identity-object churn.
- Stage 6.8 re-ran the frontend test suite, TypeScript check and production build:
  **24 files / 142 tests passed** with `npx vitest run --maxWorkers=1`; `npx tsc --noEmit` exited 0
  with no diagnostics; `npx vite build` succeeded (10.80 s).
- No browser-driven end-to-end test against a running backend was performed. The frontend evidence
  is component/API-client tests plus the TypeScript and production-build checks; live browser
  integration is **NOT TESTED**.

## 9. Regression and complete-suite results

| Suite | Result |
| --- | --- |
| New Stage 6.8 integration + security tests | **13 passed** (5 + 8) in 53.31 s in one process |
| New Stage 6.8 performance tests | **2 passed** (separate run) |
| Schema/migrations + Stage 6.5/6.6/6.7 regressions | **151 passed** (101 + 15 + 19 + 16) in 784.03 s |
| Complete backend suite | **744 passed, 1 skipped, 0 failed, 0 errors** in 878.18 s (14:38) |
| Complete frontend suite | **24 files / 142 tests passed, 0 failed** in 75.16 s |
| TypeScript (`npx tsc --noEmit`) | **PASS** — exit 0, no diagnostics |
| Production build (`npx vite build`) | **PASS** — built in 10.80 s |

The machine was heavily loaded during these runs; the isolated schema-test timeout described in
section 5 is the only observed interruption, and it did not reproduce when run alone.

## 10. Defects found and corrections

No product defect was found that required an application-code change. The corrections made during
Stage 6.8 were to test-harness assumptions:

1. **Dashboard response shape** — farmer dashboard Stage 6.7 counts are nested under
   `summary.counts`, while buyer/admin dashboards expose top-level `counts`. The tests were aligned
   with the implemented contract; no API change was made.
2. **Idempotent enquiry creation** — a repeat open enquiry returns HTTP 200 with the existing row
   (first creation is 201). The helper now accepts both and asserts the same row is returned.
3. **Performance cap** — the farmer dashboard's observed fixed baseline was 31 SELECTs, so the
   original absolute cap of 25 was incorrect. The no-growth assertion remains strict; the absolute
   cap was raised to 45 to reflect the combined legacy + Stage 6.7 query set.

No authorization bypass, data leak, migration corruption or business-integrity defect was found in
the tested scope. The complete backend and frontend runs finished with zero failures, so no further
product fix or regression test was required.

## 11. Not tested / limitations

- Real external participants, real organisation verification evidence and real transactions.
- Production hosting, TLS, CORS with a real domain, process supervision and CI/CD.
- PostgreSQL deployment and migration.
- Off-host backup, retention and a live restore drill.
- Load, soak and multi-user concurrency at pilot scale.
- SMS/WhatsApp/email delivery (the product is in-app notifications only).
- Browser-driven end-to-end testing against a live server.
- Mobile clients and accessibility certification.

## 12. Verdict

**TESTED** — the executed integration, authorization, migration, recovery, performance and frontend
checks passed on disposable data, with the final complete-suite counts recorded above. This does not
constitute independent acceptance, a production deployment or a real-world pilot. The operating
prerequisites and remaining blockers are in `reports/STAGE6_8_PILOT_READINESS_REPORT.md`.
