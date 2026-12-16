# Stage 6.7 — Notifications and Dashboards: Implementation Report

Status: **TESTED** (implementation testing complete; independent acceptance has not been performed).

Scope: Stage 6.7 only. Stages 6.1–6.6 and all pre-existing uncommitted changes were preserved. No
staging, commit, push, branch switch, tag change, reset, clean or discard was performed, and the
original development database `backend/anvaya_nova.db` was not migrated or modified (it remains at
revision `0018_market_ingestion_enhancements`).

## 1. Objective

Turn the previously inert notification bell and placeholder role dashboards into real surfaces driven
only by persisted, authenticated business events:

- centralised in-app notifications for farmers, industry organisations and administrators;
- duplicate-safe, recipient-scoped notification reads and read-state changes;
- farmer, industry and administrator dashboard summaries aggregated from database rows only;
- no SMS, WhatsApp, email, push, third-party notification services, payments, logistics, GPS, new
  matching algorithms or unrequested AI.

Notifications are created inside the same database transaction as the business change that justifies
them. Notification failure can never abort an enquiry, negotiation or agreement transaction.

## 2. Audit performed before implementation

- Branch `phase5-development`; the working tree already contained uncommitted Stage 6.1–6.6 work,
  which was left intact.
- Read the Stage 6.1–6.6 reports and the Stage 6 tracker.
- Inspected the existing `notifications` table (created by `0001_baseline`), the existing
  `farmer_dashboard_service`, the auth/RBAC dependencies, and the Stage 6.4–6.6 enquiry, negotiation
  and agreement services and frontend workspace.
- Confirmed the migration head was `0025_negotiation_procurement_tracking`.
- Confirmed the original development database must not be migrated in this task.

## 3. Design decisions

1. **Extend the existing table, not a new one.** Stage 6.7 adds `event_type`, `entity_type`,
   `entity_id`, `idempotency_key` and `read_at` to the baseline `notifications` table. Historical
   rows remain readable: `type` is retained as the broad category, and projections fall back to it
   when `event_type` is null.
2. **Same-transaction creation.** Business services call the notification helper before their own
   commit. If the business transaction rolls back, the notification is discarded with it.
3. **Savepoint isolation.** Each notification insert runs in `db.begin_nested()`. A duplicate key or
   notification-side error rolls back only that savepoint, leaving the business transaction intact.
4. **Deterministic idempotency.** Keys combine the business event, entity id and recipient (for
   example `enquiry:<id>:submitted:user:<id>`), backed by a unique
   `(user_id, idempotency_key)` index and a pre-insert lookup.
5. **Best-effort helpers.** Formatting/relationship lookups are wrapped by `_best_effort`, so an
   unexpected notification bug is logged and ignored rather than turning a successful procurement
   action into a failed request.
6. **Lazy due-date reminders, no worker.** Approaching collection/delivery reminders are generated
   from already-committed agreements during notification/dashboard reads. There is no background
   scheduler to operate or misconfigure.
7. **Recipient resolution from ownership records.** Industry recipients are resolved through
   `Industry.buyer_id -> BuyerProfile.user_id`; farmer recipients through `FarmerProfile.user_id`.
   Clients never send a recipient id.
8. **No self-notification.** Every helper excludes the acting user; administrators also exclude
   themselves from peer decision records.

## 4. Database and migration

Migration `0026_notification_dashboards` follows head `0025_negotiation_procurement_tracking`.

- Adds `event_type` (`String(64)`, nullable), `entity_type` (`String(32)`, nullable),
  `entity_id` (`String(64)`, nullable), `idempotency_key` (`String(160)`, nullable) and
  `read_at` (`DateTime`, nullable) only when missing.
- Creates the baseline recipient/severity/read indexes only when missing.
- Adds `ix_notifications_event_type`, `ix_notifications_entity_type`,
  `ix_notifications_user_read`, `ix_notifications_user_created` and the unique
  `uq_notifications_user_idempotency` index.
- Every operation is guarded. A fresh schema built from SQLAlchemy metadata and an upgrade from
  `0025` converge.
- The downgrade refuses to discard notification history.

No other table is created or altered. Existing notification content is untouched.

## 5. Notification event catalogue

Severity is chosen per event (`info`, `warning`, `success`, `critical`). Titles and messages are
written by the server from the persisted record.

### Farmer recipients

| Event | Trigger | Related record | Link |
| --- | --- | --- | --- |
| `enquiry_information_requested` | Industry requests more information | Enquiry | `/industry-connect?tab=enquiries` |
| `enquiry_responded` | Industry sends a response | Enquiry | Enquiry inbox |
| `enquiry_accepted` | Industry accepts the enquiry (interest only, not a purchase) | Enquiry | Enquiry inbox |
| `enquiry_rejected` | Industry rejects the enquiry, with reason | Enquiry | Enquiry inbox |
| `proposal_submitted` | Industry submits a proposal | Proposal | `/negotiations` |
| `proposal_countered` | Industry sends a counterproposal | Proposal | `/negotiations` |
| `proposal_accepted` | Industry accepts the farmer's proposal | Proposal | `/negotiations` |
| `proposal_rejected` | Industry rejects the farmer's proposal, with reason | Proposal | `/negotiations` |
| `agreement_confirmed` | Agreement confirmed | Agreement | `/negotiations?tab=agreements` |
| `agreement_status_changed` | Agreement moves to another status | Agreement | Agreements tab |
| `agreement_date_approaching` | Recorded collection/delivery date within 7 days | Agreement | Agreements tab |
| `industry_verification_decision` | Administrator verifies/rejects/suspends the owner's industry | Industry | `/buyer/profile` |

### Industry recipients

| Event | Trigger | Related record | Link |
| --- | --- | --- | --- |
| `enquiry_received` | Farmer submits an enquiry | Enquiry | `/industry-connect?tab=enquiries` |
| `enquiry_information_provided` | Farmer answers a request for information | Enquiry | Enquiry inbox |
| `proposal_submitted` | Farmer submits a proposal | Proposal | `/negotiations` |
| `proposal_countered` | Farmer sends a counterproposal | Proposal | `/negotiations` |
| `proposal_accepted` | Farmer accepts the industry proposal | Proposal | `/negotiations` |
| `proposal_rejected` | Farmer rejects the industry proposal, with reason | Proposal | `/negotiations` |
| `agreement_confirmed` | Agreement confirmed | Agreement | Agreements tab |
| `agreement_status_changed` | Agreement moves to another status | Agreement | Agreements tab |
| `agreement_date_approaching` | Recorded collection/delivery date within 7 days | Agreement | Agreements tab |

### Administrator recipients

| Event | Trigger | Related record | Link |
| --- | --- | --- | --- |
| `industry_review_pending` | New buyer/industry registration or owner submission awaiting review | Industry | `/admin/buyers` |
| `industry_verification_decision_admin` | Peer administrators receive a factual decision record (acting admin excluded) | Industry | `/admin/buyers` |

Suspicious/failed workflow notifications were **not** added: the existing infrastructure does not
record such events as persisted business records, and inventing them would violate the provenance
rule. No email, SMS, WhatsApp, push or external delivery channel exists.

## 6. Reliability semantics

- `NotificationService.create` first flushes the caller's business state. An invalid business change
  therefore raises its real error instead of being silently swallowed.
- The insert is wrapped in a savepoint; `IntegrityError` and unexpected failures are logged and
  ignored.
- A deterministic key prevents duplicate rows, and the unique index is the final concurrency guard.
- Read-triggered due-date generation commits only its own newly created reminders and rolls back
  cleanly on failure; the surrounding read continues.
- Notification reads never expose another user's rows: list, unread count, mark-one and mark-all are
  all filtered by the authenticated user id. Marking an unknown/foreign notification returns the
  standard `404 not_found` envelope.

## 7. API

All endpoints are under the configured `/api/v1` prefix and require authentication. The recipient is
always derived from the bearer token.

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/notifications` | Recipient's paginated list; `page`, `page_size`, `unread_only`; returns total and unread count. |
| `GET` | `/notifications/unread-count` | Recipient's unread count. |
| `POST` | `/notifications/{id}/read` | Mark one own notification read; 404 otherwise. |
| `POST` | `/notifications/read-all` | Mark all own notifications read; returns count. |
| `GET` | `/farmers/me/dashboard` | Existing farmer dashboard, now including a `summary` aggregate. |
| `GET` | `/buyers/me/dashboard` | Industry organisation dashboard summary (`BuyerUser` only). |
| `GET` | `/admin/dashboard` | Platform dashboard summary (`AdminUser` only). |

Pagination defaults to 20 items and is capped by the existing shared pagination dependency
(`page_size` maximum 100). Errors use the project's existing `{"detail": {"code", "message"}}`
envelope.

## 8. Dashboards

Every value is an aggregate over persisted rows. No sample demand, offer, counterparty or activity is
displayed.

- **Farmer**: listing count and available stock, enquiries by status and awaiting information,
  negotiations by status and active count, agreements by status and active count, upcoming
  collection/delivery dates, unread notifications, recent enquiries/negotiations/agreements.
- **Industry**: owned industries by verification state (demonstration counted separately),
  requirements and published requirements, enquiries received/by status/awaiting response,
  negotiations and active count, agreements and active count, active agreement value in INR,
  upcoming dates, recent records and notifications.
- **Administrator**: accounts by role, pending buyer approvals, real industries by verification
  state, demonstration industries counted separately and excluded from real totals, requirements,
  enquiries, negotiations, agreements and active value, pending-review queue, recent activity and
  notifications, plus an explicit demonstration notice when such records exist.

Empty states are explicit (`has_profile: false`, zero counts, empty lists) rather than fabricated.
Agreement values are recorded terms only; they are not payment, settlement or delivery evidence.

## 9. Frontend

- `NotificationsProvider` (`src/lib/notifications.tsx`) is mounted once in the authenticated shell and
  keeps the header badge, dropdown, modal and page consistent.
- `TopHeader` renders a real bell with unread badge, recent items, mark-all-read and a link to the
  full page. `MobileHeader` shows the real unread count and signed-in initials. `AppLayout`'s
  notification modal reads the same provider instead of mock activity.
- `NotificationsPage` (`/notifications`) provides unread filter, pagination, mark-one, mark-all,
  loading/empty/error states and links to the related enquiry/negotiation/agreement.
- `BuyerDashboardPage` and `AdminOverviewPage` replace the former placeholders with real dashboard
  views. `FarmerDashboardPage` gains the Stage 6.7 summary section without removing existing content.
- Links point to real routes: enquiries `/industry-connect?tab=enquiries`, negotiations
  `/negotiations`, agreements `/negotiations?tab=agreements`. `/negotiations` was not otherwise
  modified.
- No mock notification or dashboard data remains in these surfaces.

## 10. Tests and verification

### Backend

- New Stage 6.7 suite: `backend/tests/test_notifications_stage67.py` — **16 passed, 0 failed** (re-run independently after the full suite).
- Complete schema/migration suite: `backend/tests/test_schema_management.py` — **101 passed, 0 failed** (HEAD `0026_notification_dashboards`).
- Cases cover: industry notification on enquiry submission with actor exclusion; duplicate
  submission; information request/response and acceptance notifications; proposal/counterproposal
  and agreement lifecycle notifications; idempotent approaching-date reminder; unread count plus
  mark-one/mark-all; recipient isolation across farmer and buyer accounts; industry registration and
  verification-decision notifications; dashboard role permissions; explicit empty dashboards;
  dashboard metrics following real records; demonstration labelling/exclusion; uncommitted
  notifications invisible to another session; notification insert failure preserving the business
  transaction; notification generator failure not breaking an enquiry; and direct duplicate
  idempotency-key rejection.
- Schema management HEAD updated to `0026_notification_dashboards`; the migration-parse,
  upgrade-preserves-rows and missing-table upgrade tests pass.
- Stage 6.5 regression: `backend/tests/test_enquiries_stage65.py` — **15 passed, 0 failed**.
- Stage 6.6 regression: `backend/tests/test_negotiations_stage66.py` — **19 passed, 0 failed**.
- Full backend suite: **729 passed, 1 skipped, 0 failed, 0 errors** (18:00 runtime).
- Alembic live head inspection: `alembic heads` reports exactly one head,
  `0026_notification_dashboards`; `alembic history` confirms
  `0025_negotiation_procurement_tracking -> 0026_notification_dashboards`.
- Behaviour-specific evidence, all in the passing Stage 6.7 suite:
  - creation: `test_enquiry_notifies_industry_but_not_the_actor`,
    `test_information_response_and_acceptance_notifications`,
    `test_proposal_and_agreement_lifecycle_notifications`;
  - duplicate prevention: `test_repeated_enquiry_submission_does_not_duplicate_notification`,
    `test_approaching_delivery_date_reminder_is_idempotent`,
    `test_idempotency_key_prevents_direct_duplicate`;
  - recipient isolation: `test_notifications_are_recipient_scoped`,
    `test_unread_count_mark_one_and_mark_all`, plus the dashboard permission test;
  - rollback/transaction safety: `test_uncommitted_notification_is_not_visible_to_another_session`,
    `test_notification_insert_failure_preserves_business_transaction`,
    `test_notification_generator_failure_does_not_break_enquiry`.

### Frontend

- New Stage 6.7 tests: `src/test/notificationsStage67.test.tsx` — **6 passed** (inbox listing and
  mark-all, unread filter, real unread badge/dropdown, industry dashboard metrics and demonstration
  label, industry empty state, admin dashboard/pending queue/demonstration notice).
- Full frontend suite: **24 files / 142 tests passed** with `npx vitest run --maxWorkers=1`.
- During final verification the full suite exposed a Stage 6.7 regression in
  `src/lib/notifications.tsx`: the refresh callback depended on the whole `user` object, so a consumer
  returning a fresh object per render could recreate the callback and re-run the refresh effect
  indefinitely, starving route-chunk error handling. The provider now keys the callback on the stable
  user id. `routeChunkFailure.test.tsx`, the Stage 6.7 frontend tests and the full suite were re-run
  green after the fix.
- `npx tsc --noEmit` clean.
- `npx vite build` succeeded; `NotificationsPage` is emitted as its own lazy chunk
  (`NotificationsPage-DKkZ2VPD.js`, 7.29 kB).

### Repository integrity

- `git status` shows the pre-existing Stage 6.1–6.6 modifications plus the Stage 6.7 additions;
  nothing is staged, and the last commit is unchanged (`e4c602b`).
- The original development database remains at `0018_market_ingestion_enhancements` and was not
  migrated or modified.

## 11. Limitations and explicit non-claims

- Notifications are in-app only. There is no email, SMS, WhatsApp, push or third-party delivery.
- No background worker exists; approaching-date reminders are generated lazily on notification or
  dashboard reads. A user who never reads those surfaces receives no reminder.
- Notification history is not editable or deletable through the API.
- Dashboards report recorded data only. They do not confirm payment, settlement, logistics, GPS
  location or physical delivery.
- Demonstration/test records remain labelled; they are excluded from real industry and commercial
  totals and cannot transact.
- Stage 6.7 implementation testing is **not** independent acceptance. Independent acceptance remains
  a separate step.
