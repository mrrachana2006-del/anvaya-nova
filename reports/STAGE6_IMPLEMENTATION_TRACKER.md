# Stage 6 — Real-World Agricultural Connectivity: Implementation Tracker

Status vocabulary: **NOT STARTED**, **IN PROGRESS**, **IMPLEMENTED**, **TESTED**, **ACCEPTED**, **BLOCKED**, **DEFERRED**.

All work is additive to the existing Phase 1–5 platform. No module is duplicated: the existing
`industries` / `industry_requirements` registry, buyer approval, matching and procurement tables are
extended in place.

| Stage | Scope | Status | Notes |
| --- | --- | --- | --- |
| 6.1 | Verified industry registry and verification workflow | TESTED | Additive columns on `industries`, append-only `industry_verification_events`, migration `0021`, workflow endpoints, RBAC, tests, frontend surface. See `STAGE6_1_IMPLEMENTATION_REPORT.md`. |
| 6.2 | Procurement requirements management | TESTED | Existing `industry_requirements` extended in place with DRAFT→PUBLISHED→PAUSED→CLOSED/EXPIRED, append-only `industry_requirement_events`, migration `0022`, quantity/price/deadline integrity, verified-only publishing, suspension handling, RBAC, optimistic concurrency, tests and frontend surface. See `STAGE6_2_IMPLEMENTATION_REPORT.md`. |
| 6.3 | Farmer produce listings | TESTED | Existing `produce_listings` extended in place with DRAFT→PUBLISHED→WITHDRAWN lifecycle, lazy expiry, explicit quantity/price units, quality reference, images, append-only `produce_listing_events`, migration `0023`, owner RBAC and public discovery, plus tests and frontend. See `STAGE6_3_IMPLEMENTATION_REPORT.md`. |
| 6.4 | Intelligent industry matching | TESTED | The existing deterministic matcher was extended in place into a weighted, explainable engine with eligibility rules, capacity, quality, distance, price and reverse industry→listing matching. Service-based; no Stage 6.4 migration. See `STAGE6_4_IMPLEMENTATION_REPORT.md`. |
| 6.5 | Farmer enquiries and buyer responses | TESTED | New `industry_enquiries` + append-only `industry_enquiry_events` tables, migration `0024`, backend workflow/RBAC/eligibility revalidation, farmer and industry surfaces, tests and frontend. See `STAGE6_5_IMPLEMENTATION_REPORT.md`. |
| 6.6 | Negotiation and procurement tracking | TESTED | New `enquiry_negotiations`, `enquiry_proposals`, append-only `enquiry_negotiation_events`, `procurement_agreements` and `procurement_agreement_events` tables, migration `0025`, accepted-enquiry origin, immutable proposal/counterproposal history, explicit agreement lifecycle, RBAC/organisation isolation, tests and the shared frontend negotiation workspace. Implementation testing complete; independent acceptance has not been performed. See `STAGE6_6_IMPLEMENTATION_REPORT.md`. |
| 6.7 | Notifications and dashboards | TESTED | Existing `notifications` table extended additively with event provenance and idempotency, migration `0026`, same-transaction savepoint-isolated creation, recipient-scoped API, farmer/industry/admin dashboards, real frontend bell/inbox and role dashboards, tests. Implementation testing complete; independent acceptance has not been performed. See `STAGE6_7_IMPLEMENTATION_REPORT.md`. |
| 6.8 | Integration testing and pilot preparation | TESTED | Validation/stabilization complete on disposable `TEST DATA`. New integration (5), security (8) and performance (2) tests pass; full backend **744 passed, 1 skipped, 0 failed**; schema/migrations **101 passed**; Stage 6.5–6.7 regressions **15/19/16 passed**; frontend **24 files / 142 tests passed**; TypeScript clean; production build succeeded; disposable bootstrap/status/verify passed. Development database remains at `0018_market_ingestion_enhancements`. Real-world pilot remains **BLOCKED** on operational prerequisites. See `STAGE6_8_INTEGRATION_TEST_REPORT.md` and `STAGE6_8_PILOT_READINESS_REPORT.md`. |

## Stage 6.1 checklist

| Item | Status |
| --- | --- |
| Repository inspection (backend, auth/RBAC, industry module, migrations, tests, frontend) | DONE |
| Registry fields: business registration, GSTIN, supported commodities, capacity detail | DONE |
| Workflow state derivation: REGISTERED → UNDER REVIEW → VERIFIED / REJECTED / SUSPENDED | DONE |
| Append-only verification evidence and approval history table | DONE |
| Admin-only decisions; owner review submission; suspend/reinstate | DONE |
| Suspended industries blocked from publishing requirements | DONE |
| Backend API + DB integrity + RBAC + workflow tests | DONE |
| Frontend types, API client, workflow surface | DONE |
| Implementation report | DONE |

### Stage 6.1 verification evidence

- Backend: `backend/tests/test_industries.py` (54 tests, includes Stage 6.1 workflow/RBAC/evidence cases).
- Schema/migrations: `backend/tests/test_schema_management.py` (99 tests, HEAD `0021_industry_verification_workflow`).
- Full backend suite: **621 passed, 1 skipped**.
- Frontend: `npx tsc --noEmit` clean; `src/test/industryApi.test.ts` **16 passed**.
- No staging, commit or push was performed; development database untouched.

## Stage 6.2 checklist

| Item | Status |
| --- | --- |
| Repository and Stage 6.1 inspection (requirement model, matching, procurement, frontend) | DONE |
| Lifecycle columns and `RequirementStatus` enum on the existing requirement table | DONE |
| Append-only requirement lifecycle/edit history table | DONE |
| DRAFT → PUBLISHED → PAUSED → CLOSED / EXPIRED transitions with validation | DONE |
| Quantity, price, unit and deadline integrity checks | DONE |
| Verified-only publishing; suspended/rejected blocking; suspension pauses live requirements | DONE |
| Owner draft management, cross-organisation isolation, admin monitoring | DONE |
| Optimistic concurrency / stale update blocking | DONE |
| Backend API, DB and RBAC tests (10 new Stage 6.2 cases) | DONE |
| Additive migration `0022` with backfill and fresh/upgrade tests | DONE |
| Frontend types, API client, form, status/actions, history and validation | DONE |
| Implementation report | DONE |

### Stage 6.2 verification evidence

- Backend industry module: `backend/tests/test_industries.py` **64 passed** (54 prior + 10 Stage 6.2 cases).
- Schema/migrations: `backend/tests/test_schema_management.py` **100 passed** (HEAD `0022_procurement_requirement_lifecycle`).
- Full backend suite: **632 passed, 1 skipped**.
- Frontend: `npx tsc --noEmit` clean; `src/test/industryApi.test.ts` **22 passed**.
- Stage 6.2 cases cover draft privacy/edit, unverified draft-only access, suspension pausing and blocked resume,
  quantity/price/unit integrity, price metadata and default deadline, server-side expiry, expired resume rejection,
  transition validation plus append-only history, stale-update conflicts, and cross-organisation/admin visibility.
- Migration tests cover fresh installs, upgrade from `0021` with record preservation, and migration head/pending changes.
- No staging, commit or push was performed; development database untouched.

## Stage 6.3 checklist

| Item | Status |
| --- | --- |
| Repository inspection (listing model, routes, offer/procurement/dashboard consumers, migrations, tests, frontend) | DONE |
| In-place `produce_listings` lifecycle columns and canonical `ListingStatus.PUBLISHED` | DONE |
| Append-only `produce_listing_events` history table | DONE |
| DRAFT → PUBLISHED → WITHDRAWN lifecycle plus server-side expiry | DONE |
| Explicit quantity units (kg/quintal/tonne) and INR price units with no implicit incompatible conversion | DONE |
| Quantity, price precision, date, commodity and malformed-value validation | DONE |
| Optional quality-analysis attachment limited to own completed, matching-crop analyses | DONE |
| Owner image upload/removal with type/size/count limits | DONE |
| Owner RBAC, cross-farmer isolation and private-farmer-detail protection | DONE |
| Public discovery (published, date-valid, positive quantity) and approved-buyer discovery compatibility | DONE |
| Optimistic concurrency (`version`) plus append-only create/update/transition history | DONE |
| Legacy `active`/`inactive`/`partially_available`/`sold` compatibility for offers, procurement and dashboards | DONE |
| Backend API, DB, lifecycle, validation and RBAC tests (12 new Stage 6.3 cases) | DONE |
| Additive migration `0023` with legacy status backfill and fresh/upgrade tests | DONE |
| Frontend form, unit/price selection, dates, location, optional quality, images, draft/publish/withdraw, history and validation | DONE |
| Frontend Stage 6.3 page/API tests and full suite | DONE |
| Implementation report | DONE |

### Stage 6.3 verification evidence

- Stage 6.3 listing tests: `backend/tests/test_listings_stage63.py` **12 passed**.
- Existing listing tests: `backend/tests/test_listings.py` **11 passed** (updated for canonical `published`).
- Schema/migrations: `backend/tests/test_schema_management.py` **101 passed** (HEAD `0023_farmer_listing_lifecycle`).
- Industry module regression: `backend/tests/test_industries.py` **64 passed**.
- Full backend suite: **645 passed, 1 skipped**.
- Frontend: `npx tsc --noEmit` clean; `src/test/farmerListingsPage.test.tsx` **6 passed**; full frontend suite **18 files / 98 tests passed** with `vitest run --maxWorkers=1`.
- Stage 6.3 cases cover unit/price normalisation, draft editing, quantity/price/date/commodity validation, publish/withdraw/history,
  lazy expiry and discovery exclusion, public privacy, ownership/role enforcement, image upload/removal, optional and
  owned quality references, and stale-version conflicts.
- Migration tests cover fresh installs, upgrade from `0022` with legacy `active`/`inactive` preservation and price backfill,
  and migration head/pending-change derivation.
- No staging, commit, push, branch switch or tag change was performed; the development database was untouched.

## Stage 6.4 checklist

| Item | Status |
| --- | --- |
| Repository inspection (Stage 6.1–6.3 matcher, schemas, routes, listing/industry models, frontend) | DONE |
| In-place weighted, explainable matching engine (no duplicate matcher) | DONE |
| Configurable factor weights with per-factor status, contribution and explanation | DONE |
| Commodity compatibility by registered crop ID; incompatible commodities excluded | DONE |
| Quantity band and remaining `total_quantity_kg` capacity, with kg/quintal/tonne normalisation | DONE |
| Quality compatibility from declared or AI-assisted quality; missing quality treated as unknown | DONE |
| Distance only when real coordinates exist; otherwise reported unavailable, never invented | DONE |
| Price comparison after per-kg normalisation; indicative vs confirmed distinguished | DONE |
| Eligibility excludes draft/withdrawn/expired listings, paused/closed/expired requirements, and unverified/suspended/demonstration industries | DONE |
| Status revalidated on every read; no stale cached matches | DONE |
| Farmer listing → industry requirements and industry requirement → farmer listings | DONE |
| Filters (commodity/location/quantity/quality) and sorting by score/distance | DONE |
| RBAC and privacy: owner/admin reverse matching; no farmer contact details in projections | DONE |
| Backend Stage 6.4 tests (commodity, quantity, units, quality, price, distance, lifecycle, RBAC, explanations, capacity) | DONE |
| Frontend farmer and industry matching views, filters/sorting, explanations, empty/error states | DONE |
| Frontend Stage 6.4 tests and TypeScript check | DONE |
| No new migration (service-based matching was sufficient) | DONE |
| Implementation report | DONE |

### Stage 6.4 verification evidence

- New matching tests: `backend/tests/test_matching_stage64.py` **34 passed**.
- Industry module regression: `backend/tests/test_industries.py` **64 passed**.
- Stage 6.1–6.3 regressions are included in the full backend run (listing lifecycle, schema and industries suites all green).
- Full backend suite: **679 passed, 1 skipped**.
- Frontend: `npx tsc --noEmit` clean; `src/test/industryApi.test.ts` + `src/test/industryConnectStage64.test.tsx` **29 passed**; full frontend suite **19 files / 105 tests passed** with `vitest run --maxWorkers=1`.
- Stage 6.4 cases cover commodity rejection, quantity band and capacity, quintal/quintal-price normalisation, grade/freshness/defect compatibility, missing-quality partials, AI-vs-certification labelling, indicative/confirmed price wording, distance with and without coordinates, paused/closed/expired requirements, suspended industries, expired/withdrawn listings, reverse-match privacy and owner/admin RBAC, score breakdown/explanation, configurable weights, filters and both sort orders.
- No Stage 6.4 migration was added: matching remains service-based over existing tables.
- No staging, commit, push, branch switch or tag change was performed; the development database was untouched.

## Stage 6.5 checklist

| Item | Status |
| --- | --- |
| Repository inspection (Stage 6.1–6.4 listings, requirements, matching, auth, models, migrations, tests, frontend) | DONE |
| Migration-head and table-reuse audit (`procurement_requests`/`buyer_offers` are the separate Phase 3.2.2 workflow) | DONE |
| New `industry_enquiries` table with FKs, composite indexes and active-duplicate partial unique index | DONE |
| Append-only `industry_enquiry_events` history table | DONE |
| Lifecycle SUBMITTED → UNDER_REVIEW → INFORMATION_REQUESTED → ACCEPTED / REJECTED, plus WITHDRAWN | DONE |
| Backend-validated transitions; reason required for reject and information request; terminal states cannot reopen | DONE |
| Farmer withdrawal from non-terminal states; duplicate active-enquiry prevention with idempotent repeats | DONE |
| Pre-acceptance revalidation of listing/requirement/industry and reused Stage 6.4 eligibility | DONE |
| Event history records enquiry id, previous/new status, actor id+role, action, reason/text, timestamp | DONE |
| RBAC/organisation isolation (401/403/404), text-length validation, no unnecessary personal data | DONE |
| Admin read-only participation (list/view/history, no transitions) | DONE |
| Additive migration `0024` following Alembic head, guarded, downgrade refused | DONE |
| Backend workflow, eligibility, duplicate, transition, privacy, idempotency and concurrency tests | DONE |
| Frontend farmer send/view/respond/withdraw and industry incoming/respond/request-info/accept/reject/history | DONE |
| Frontend loading/empty/validation/permission/error states and confirmations for important actions | DONE |
| Accepted enquiry explicitly distinguished from a purchase/agreement | DONE |
| Frontend Stage 6.5 tests, full suite, TypeScript check and production build | DONE |
| Implementation report | DONE |

### Stage 6.5 verification evidence

- New enquiry tests: `backend/tests/test_enquiries_stage65.py` **15 passed**.
- Schema/migrations: `backend/tests/test_schema_management.py` **101 passed** (HEAD `0024_industry_enquiry_workflow`).
- Stage 6.1–6.4 regressions (`test_industries.py`, `test_matching_stage64.py`, `test_listings_stage63.py`, `test_listings.py`) **121 passed**.
- Full backend suite: **694 passed, 1 skipped**.
- Frontend: `npx tsc --noEmit` clean; `src/test/industryConnectStage65.test.tsx` **6 passed**; full frontend suite **20 files / 111 tests passed** with `vitest run --maxWorkers=1`; `npx vite build` succeeded.
- Stage 6.5 cases cover farmer creation/ownership, valid and invalid opportunities, expired/withdrawn listings, paused/closed/expired requirements, unverified/suspended/demonstration exclusions, duplicate prevention, valid/invalid transitions, information request plus farmer response, accept/reject, withdrawal, cross-farmer and cross-organisation privacy, unauthenticated/forbidden access, append-only history integrity, idempotent repeats and stale-version conflicts.
- Migration `0024` is additive and guarded; the downgrade refuses to drop the new records.
- No staging, commit, push, branch switch or tag change was performed; the development database was untouched.

## Stage 6.6 checklist

| Item | Status |
| --- | --- |
| Repository inspection (Stage 6.1–6.5 enquiry, listing, requirement, matching, auth, offers, contracts, deliveries and settlements surfaces) | DONE |
| Migration-head and table-reuse audit (`procurement_requests`/`buyer_offers`/`contracts` are the separate Phase 3.2.2 request workflow and were not reused) | DONE |
| New `enquiry_negotiations` table, one thread per accepted Stage 6.5 enquiry, unique enquiry constraint and party indexes | DONE |
| New `enquiry_proposals` table preserving every proposal and counterproposal with immutable terms and parent linkage | DONE |
| Append-only `enquiry_negotiation_events` history table | DONE |
| New `procurement_agreements` table with unique negotiation/proposal constraints and frozen party/listing/requirement snapshots | DONE |
| Append-only `procurement_agreement_events` history table | DONE |
| Negotiation lifecycle INITIATED/NEGOTIATING/PROPOSAL_SUBMITTED/COUNTER_PROPOSED/AGREED/REJECTED/CANCELLED/EXPIRED | DONE |
| Proposal lifecycle PENDING/COUNTERED/ACCEPTED/REJECTED/WITHDRAWN/EXPIRED with explicit acceptance and one live pending proposal | DONE |
| Identical counterproposal refused; counterproposal creates a new row and marks the parent countered; terms frozen after creation | DONE |
| Quantity/price validation, `kg`/`quintal`/`tonne` normalisation, INR-only currency, total-value calculation and listing/requirement quantity bounds | DONE |
| Future-only expiry and lazy expiry processing on reads and actions | DONE |
| RBAC, farmer ownership, industry-organisation isolation, verified/active industry checks and enquiry/listing reference validation | DONE |
| Optimistic concurrency, duplicate agreement prevention and idempotent repeat handling | DONE |
| Admin read-only participation (list/view/history; no negotiation or agreement transitions) | DONE |
| Agreement lifecycle DRAFT → CONFIRMED → IN_PROGRESS → COMPLETED, plus CANCELLED and DISPUTED; cancellation/dispute reasons required | DONE |
| Additive migration `0025` following Alembic head `0024`, guarded, downgrade refused | DONE |
| Backend workflow, proposal, counterproposal, validation, unit, expiry, RBAC, isolation, audit, duplicate and concurrency tests | DONE |
| Frontend farmer/industry workspace with dashboards, proposal thread, actions, agreements, history and upcoming dates | DONE |
| Frontend status badges, confirmation dialogs, validation, loading/empty/error states and read-only admin behaviour | DONE |
| Agreement record explicitly distinguished from payment, delivery and logistics | DONE |
| Frontend Stage 6.6 tests, full suite, TypeScript check and production build | DONE |
| Implementation report | DONE |

### Stage 6.6 verification evidence

- New Stage 6.6 tests: `backend/tests/test_negotiations_stage66.py` **19 passed**.
- Schema/migrations: `backend/tests/test_schema_management.py` **101 passed** (HEAD `0025_negotiation_procurement_tracking`, including the Stage 6.6 head, revision-order and pending-schema assertions).
- Full backend suite: **713 passed, 1 skipped**.
- Frontend targeted Stage 6.6 tests: `src/test/negotiationsLib.test.ts`, `src/test/negotiationsApi.test.ts`, `src/test/negotiationWorkspacePage.test.tsx` **3 files / 25 tests passed**.
- Full frontend suite: **23 files / 136 tests passed** with `vitest run --maxWorkers=1`; `npx tsc --noEmit` clean; `npx vite build` succeeded.
- Stage 6.6 cases cover accepted-enquiry origin, farmer and industry initiation, initial proposals, counterproposals preserving history, quantity/price validation, quintal/tonne conversion, one-live-pending rules, self-acceptance refusal, explicit acceptance, post-acceptance freeze, stale-version conflicts, reject/cancel reasons, cancellation withdrawing pending proposals, expiry, suspended-industry refusal, cross-farmer/cross-organisation isolation, agreement creation from frozen terms, duplicate prevention, the agreement transition map, dispute/cancellation reasons and agreement authorization.
- Migration `0025` is additive and guarded; every table/index is created only when missing, and the downgrade refuses to drop the append-only audit records.
- The original development database `backend/anvaya_nova.db` remains at revision `0018_market_ingestion_enhancements` and was not migrated or modified.
- No staging, commit, push, branch switch, tag change, reset, clean or discard was performed.
- **TESTED** records implementation verification only; independent acceptance remains a separate step.

## Stage 6.7 checklist

| Item | Status |
| --- | --- |
| Repository inspection (existing `notifications` table, dashboards, auth/RBAC, Stage 6.4–6.6 services and frontend) | DONE |
| Migration-head audit (`0025` base) and additive extension of the baseline `notifications` table | DONE |
| Event provenance fields: precise event type, entity type/id, read timestamp, deterministic idempotency key | DONE |
| Unique `(user_id, idempotency_key)` index plus recipient/created pagination indexes | DONE |
| Central notification service with same-transaction creation and savepoint isolation | DONE |
| Best-effort helpers: notification failure cannot corrupt procurement/negotiation/agreement transactions | DONE |
| No self-notifications; acting administrators excluded from peer decision records | DONE |
| Recipient resolution from farmer/buyer ownership records; no client-supplied recipients | DONE |
| Farmer events: enquiry received/answer, information request/response, accept/reject, proposals/counterproposals, proposal outcomes, agreement confirmed/status, approaching date | DONE |
| Industry events: farmer enquiry, farmer information, proposals/counterproposals, proposal outcomes, agreement confirmed/status, approaching date | DONE |
| Admin events: new registration/submission awaiting review, verification decision record, peer decision record | DONE |
| Suspicious/failed workflow events omitted where no persisted event infrastructure exists (no fabrication) | DONE |
| Lazy, idempotent approaching-date reminders from committed agreements; no background worker | DONE |
| Notification API: list, unread count, mark one, mark all, pagination, unread filter, 404 isolation | DONE |
| Farmer dashboard summary added without removing existing fields; industry and admin dashboards added | DONE |
| Dashboard metrics aggregated from persisted rows; explicit empty states; demonstration records labelled and excluded | DONE |
| RBAC: notification recipient scoping, `BuyerUser` industry dashboard, `AdminUser` admin dashboard | DONE |
| Additive migration `0026` following Alembic head `0025`, guarded, AST-parseable, downgrade refused | DONE |
| Backend tests: event creation, duplicates, isolation, read state, pagination, dashboards, permissions, empty states, demonstration labelling, commit visibility, rollback/failure isolation | DONE |
| Frontend notification provider, bell badge, dropdown, modal, full inbox page, mark-one/mark-all, pagination, states and record links | DONE |
| Real industry and admin dashboards; farmer dashboard summary; former placeholders replaced | DONE |
| Frontend Stage 6.7 tests, full suite, TypeScript check and production build | DONE |
| Implementation report | DONE |

### Stage 6.7 verification evidence

- New Stage 6.7 tests: `backend/tests/test_notifications_stage67.py` **16 passed, 0 failed** (re-run independently).
- Schema/migrations: `backend/tests/test_schema_management.py` **101 passed, 0 failed**, HEAD `0026_notification_dashboards`; migration-parse, upgrade-preserves-rows and missing-table upgrade tests pass.
- Stage 6.5 regression: `backend/tests/test_enquiries_stage65.py` **15 passed, 0 failed**.
- Stage 6.6 regression: `backend/tests/test_negotiations_stage66.py` **19 passed, 0 failed**.
- Full backend suite: **729 passed, 1 skipped, 0 failed, 0 errors** (18:00 runtime).
- Alembic live head inspection: exactly one head, `0026_notification_dashboards`, directly on `0025_negotiation_procurement_tracking`.
- Frontend targeted Stage 6.7 tests: `src/test/notificationsStage67.test.tsx` **6 passed, 0 failed**.
- Full frontend suite: **24 files / 142 tests passed, 0 failed** with `npx vitest run --maxWorkers=1`; `npx tsc --noEmit` clean; `npx vite build` succeeded.
- Final verification exposed a Stage 6.7 provider regression (refresh callback keyed on the `user` object instead of the stable user id) that could starve route-chunk error handling. It was fixed in `src/lib/notifications.tsx`; the failing test, Stage 6.7 tests and full suite were re-run green.
- Stage 6.7 cases cover enquiry/proposal/agreement notification events on both sides, self-notification exclusion, duplicate prevention (service and direct idempotency-key cases), recipient isolation, pagination/unread/mark-one/mark-all, industry registration and verification decisions, dashboard permissions and empty states, dashboard metrics tracking real rows, demonstration labelling/exclusion, uncommitted-notification invisibility, notification insert failure preserving the business transaction and notification generator failure not breaking an enquiry.
- Migration `0026` is additive and guarded; the downgrade refuses to drop notification history.
- The original development database `backend/anvaya_nova.db` remains at revision `0018_market_ingestion_enhancements` and was not migrated or modified.
- No staging, commit, push, branch switch, tag change, reset, clean or discard was performed.
- **TESTED** records implementation verification only; independent acceptance remains a separate step.

## Stage 6.8 checklist

| Item | Status |
| --- | --- |
| Baseline audit (repository, branch, HEAD, protected checkpoint, working tree, Stage 6.1–6.7 reports, backend, frontend, migration chain, dev-DB revision) | DONE |
| Isolated `TEST DATA` workflow: industry verification → requirements → farmer listings → matching → enquiries → negotiation/agreements → notifications/dashboards → cross-surface consistency | DONE |
| Backend authorization independent of the frontend: 401/403/404, farmer isolation, organisation isolation, admin-only operations, privacy, manipulated IDs, suspension, duplicate/stale writes | DONE |
| Migration chain through `0026_notification_dashboards`: exactly one head, tables/columns/indexes/foreign keys/uniques/audit preservation on disposable databases | DONE |
| Failure/recovery: fail-closed startup, verified pre-upgrade snapshot, automatic restore, corrupted-backup rejection, locked-database restore refusal | DONE |
| Structural performance/reliability checks: bounded query counts, no N+1 growth, repeated-read consistency | DONE |
| Complete backend suite | DONE |
| Complete frontend suite, TypeScript check and production build | DONE |
| Disposable `manage_db bootstrap` → `status` → `verify` smoke test | DONE |
| Deployment, backup, monitoring, rate-limiting and account-lifecycle inspection | DONE |
| Integration test report and pilot readiness report | DONE |
| Git preservation and original development-database integrity rechecked | DONE |
| Real-world pilot | BLOCKED — production hosting/TLS/CORS, process supervision, off-host backups, monitoring, rate limiting, account lifecycle and verified real participants are outstanding |

### Stage 6.8 verification evidence

- New Stage 6.8 integration tests: **5 passed**; security tests: **8 passed**; performance tests: **2 passed**. The integration and security suites ran together as **13 passed in 53.31 s**; the performance suite passed separately.
- Schema/migrations: **101 passed**. Stage 6.5 regression: **15 passed**; Stage 6.6: **19 passed**; Stage 6.7: **16 passed** — combined run **151 passed in 784.03 s**.
- Complete backend suite: **744 passed, 1 skipped, 0 failed, 0 errors** in 878.18 s (14:38).
- Complete frontend suite: **24 files / 142 tests passed, 0 failed** with `npx vitest run --maxWorkers=1` in 75.16 s; `npx tsc --noEmit` exited 0 with no diagnostics; `npx vite build` succeeded in 10.80 s.
- Alembic reports exactly one head: `0026_notification_dashboards`. A disposable empty database was bootstrapped with `manage_db bootstrap`, reached `0026`, reported `at head: True`, `schema matches metadata`, `data invariants: ok`, and `manage_db verify` exited 0.
- During one standalone schema-suite run, `test_upgrade_from_0016_missing_only_pending_0017_table_succeeds` exceeded its 180 s subprocess budget after 374 s under heavy machine load. The same test passed alone in 13.02 s, and the combined schema/regression run passed all 101 tests; no migration code changed. This is recorded as environmental contention, not a migration defect.
- The complete backend and frontend runs finished with zero failures, so no product defect required a code fix. Three test-harness assumptions were corrected: farmer dashboard counts are nested under `summary.counts`; idempotent enquiry repeats return 200; and the farmer dashboard's fixed 31-SELECT baseline required a realistic absolute cap.
- The original development database `backend/anvaya_nova.db` remains at revision `0018_market_ingestion_enhancements` and was not migrated or modified. No real external participant, organisation, payment or delivery was used.
- No staging, commit, push, branch switch, tag change, reset, clean or discard was performed.
- **TESTED** records implementation verification only; independent acceptance and a real-world pilot have not been performed. Pilot readiness remains **BLOCKED** on the operational prerequisites listed in `STAGE6_8_PILOT_READINESS_REPORT.md`.

## Honesty constraints observed

- No fabricated factories, procurement requirements, buyer responses or verification evidence.
- Demonstration records remain labelled and can never be verified or submitted for review.
- Verification history only records real admin/owner actions; historical verified rows are not
  backfilled with invented approval events.
- Contact details and business registration identifiers remain withheld publicly until the
  requesting user is the owner or an administrator.
- No commit or push is performed.
