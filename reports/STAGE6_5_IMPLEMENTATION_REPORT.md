# Stage 6.5 — Farmer Enquiries and Buyer Responses: Implementation Report

Status: **TESTED** (implementation testing complete; independent acceptance has not been performed).

Scope: Stage 6.5 only. Stages 6.1–6.4 and all pre-existing uncommitted changes were preserved. No
staging, commit, push, branch switch, tag change, reset, clean or discard was performed, and the
development database was not migrated or modified.

## 1. Objective

Let a farmer send a structured enquiry about a **valid Stage 6.4 matching opportunity**, and let the
owning industry review it, request information, respond, accept or reject it. Farmers can track sent
enquiries, read responses, answer information requests and withdraw. Every action is recorded in an
append-only history.

Acceptance records **buyer interest only**. It is not a purchase, procurement agreement, contract,
committed quantity, payment, delivery or logistics commitment.

## 2. Audit performed before implementation

- Branch `phase5-development`; working tree already contained extensive pre-existing uncommitted
  changes; nothing was staged. Those changes were preserved.
- Read the Stage 6.1–6.4 implementation reports and tracker.
- Inspected the listing, requirement, matching, auth/RBAC, frontend, model, schema, route, migration
  and test surfaces.
- Confirmed the migration head was `0023_farmer_listing_lifecycle` and that no existing table covered
  this workflow. `procurement_requests` / `buyer_offers` belong to the separate Phase 3.2.2 workflow,
  so they were not reused.
- Confirmed no pre-existing enquiry feature existed to extend.

## 3. Files

### Backend

| File | Change |
| --- | --- |
| `backend/app/database/domain/enums.py` | Added `EnquiryStatus`. |
| `backend/app/database/domain/enquiries.py` | New `IndustryEnquiry` and `IndustryEnquiryEvent` models, FKs, composite indexes and the active-duplicate partial unique index. |
| `backend/app/database/domain/__init__.py` | Registered the new models. |
| `backend/app/schemas/enquiries.py` | Create/action/list/detail/history contracts, snapshots and `ENQUIRY_DISCLAIMER`. |
| `backend/app/services/enquiries_service.py` | Creation, Stage 6.4 eligibility revalidation, duplicate/idempotency handling, scoped reads, RBAC, version checks, transitions and accept revalidation. |
| `backend/app/routes/enquiries.py` | `/api/v1/enquiries` endpoints. |
| `backend/app/routes/__init__.py`, `backend/app/main.py` | Router registration. |
| `backend/alembic/versions/0024_industry_enquiry_workflow.py` | Additive, guarded migration (downgrade refused). |
| `backend/tests/test_enquiries_stage65.py` | New Stage 6.5 tests (15). |
| `backend/tests/test_schema_management.py` | Head/revision-order/pending/drop assertions updated to `0024`. |

### Frontend

| File | Change |
| --- | --- |
| `src/lib/enquiries.ts` | Types, labels, tones, status rules and the accepted-enquiry disclaimer. |
| `src/services/enquiriesApi.ts` | Authenticated enquiry API client. |
| `src/pages/IndustryConnectPage.tsx` | Enquiries tab, status/crop filters, list cards, send-enquiry action on eligible matches, action/history modals, confirmations and the accepted-enquiry disclaimer. |
| `src/test/industryConnectStage65.test.tsx` | New Stage 6.5 frontend tests (6). |

## 4. Database and migration

Migration `0024_industry_enquiry_workflow` follows head `0023_farmer_listing_lifecycle`. It is
additive and guarded: each table/index is created only when missing.

### `industry_enquiries`

- Primary key `id`; unique `enquiry_code`.
- Foreign keys: `farmer_id → farmer_profiles.id`, `listing_id → produce_listings.id`,
  `industry_id → industries.id`, `buyer_id → buyer_profiles.id`,
  `requirement_id → industry_requirements.id`, `crop_id → crops.crop_id`.
- Snapshotted reference codes (`listing_code`) alongside live FKs.
- Status, quantity check and lifecycle timestamps (`submitted_at`, `review_started_at`,
  `information_requested_at`, `accepted_at`, `rejected_at`, `withdrawn_at`), `version`,
  `created_at`, `updated_at`.
- Indexes on code, farmer, listing, listing code, industry, buyer, requirement, crop, status,
  created time, plus `(industry_id, status)` and `(farmer_id, status)`.
- **Active-duplicate protection**: partial unique index `uq_industry_enquiries_active` on
  `(farmer_id, listing_id, requirement_id)` where status is one of
  `submitted, under_review, information_requested, accepted`. Rejected/withdrawn enquiries do not
  block a later resubmission.

### `industry_enquiry_events`

Append-only history: `enquiry_id`, `action`, `from_status`, `to_status`, `actor_user_id`,
`actor_role`, `reason`, `message`, `created_at`. Indexed by enquiry, action, actor and created time.
The migration's downgrade refuses to drop these records.

No development database was migrated.

## 5. API endpoints (`/api/v1/enquiries`)

| Method | Path | Purpose |
| --- | --- | --- |
| `POST` | `/enquiries` | Farmer creates an enquiry for an eligible matching opportunity (idempotent on an active duplicate). |
| `GET` | `/enquiries/mine` | Farmer's sent enquiries with status counts. |
| `GET` | `/enquiries/incoming` | Industry's incoming enquiries (admin: all, read-only). |
| `GET` | `/enquiries/{id}` | Scoped detail. |
| `GET` | `/enquiries/{id}/events` | Append-only history. |
| `POST` | `/enquiries/{id}/withdraw` | Farmer withdraws a non-terminal enquiry. |
| `POST` | `/enquiries/{id}/review` | Industry moves submitted → under review. |
| `POST` | `/enquiries/{id}/request-information` | Industry requests information (reason required). |
| `POST` | `/enquiries/{id}/respond` | Industry records a response without a status change. |
| `POST` | `/enquiries/{id}/accept` | Industry accepts after revalidating eligibility. |
| `POST` | `/enquiries/{id}/reject` | Industry rejects (reason required). |
| `POST` | `/enquiries/{id}/information` | Farmer supplies requested information (returns to under review). |

Errors use `400` (invalid/validation), `401` (unauthenticated), `403` (wrong role/ownership/
organisation), `404` (not visible/not found) and `409` (stale version/duplicate conflict).

## 6. Lifecycle and rules

States: `SUBMITTED`, `UNDER_REVIEW`, `INFORMATION_REQUESTED`, `ACCEPTED`, `REJECTED`, `WITHDRAWN`.
Terminal states are `ACCEPTED`, `REJECTED`, `WITHDRAWN` and can never be reopened.

Transitions are backend-validated:

- Create → `submitted`.
- Industry review: `submitted` → `under_review`.
- Request information (reason required): `submitted` / `under_review` → `information_requested`.
- Farmer supplies information: `information_requested` → `under_review`.
- Respond: records a response with **no status change**.
- Accept: allowed only from `submitted` / `under_review`, and only after live revalidation.
  Acceptance is blocked while `information_requested` is pending so the "awaits farmer response"
  state and an accepted record never contradict.
- Reject (reason required): allowed from every active state, including `information_requested`.
- Withdraw: farmer only, from any non-terminal state.

Repeating the same target transition is idempotent (no new event, version unchanged). Stale
`expected_version` values return `409`. Cross-farmer and cross-organisation reads/writes are hidden
(`404`) or refused (`403`).

### Pre-acceptance revalidation

Before accepting, the backend confirms: the farmer still owns the listing; the listing is published,
available and unexpired; the requirement is published/active and unexpired; the industry is verified,
active and not a demonstration record; commodity compatibility holds; and `MatchingService.evaluate`
(Stage 6.4) still reports the opportunity eligible. Browser-supplied scores are never trusted.

### Event history

Each event stores enquiry id, previous/new status, actor user id and role, action/response type,
reason or message text, and a timestamp. Records are append-only.

## 7. Authorization and privacy

- Farmers see and act only on their own enquiries.
- Industries see and act only on enquiries addressed to their own organisation.
- Administrators may list/view every enquiry and its history but cannot transition (`403`).
- Industry projections show the farmer display name and farmer code only — never phone or email.
- No personal contact snapshot is stored for this workflow.
- Text fields are length-bounded (message/reason max 2,000 characters).
- No fabricated buyer interest or responses: records only exist after a real authenticated actor
  performs the action.

## 8. Frontend

- **Farmer**: sends an enquiry from an eligible Stage 6.4 match card; views sent enquiries, status,
  responses, information requests and history; supplies requested information; withdraws.
- **Industry**: incoming list with status and crop filters; views listing and requirement snapshots;
  responds, requests information, accepts or rejects; views history.
- **Admin**: read-only "All enquiries" view with history, no action buttons.
- Loading, empty, validation, permission and error states are implemented; accept/reject/withdraw
  require an explicit confirmation checkbox.
- Accepted enquiries display the disclaimer distinguishing interest from a purchase/agreement.

## 9. Test commands and results

Environment for backend runs:

```powershell
$env:DEBUG='true'; $env:SECRET_KEY='test-secret-key-for-pytest'
```

| Check | Command | Result |
| --- | --- | --- |
| Stage 6.5 backend | `python -m pytest backend/tests/test_enquiries_stage65.py -q --no-header` | **15 passed** |
| Schema/migrations | `python -m pytest backend/tests/test_schema_management.py -v --no-header` | **101 passed** |
| Stage 6.1–6.4 regressions | `python -m pytest backend/tests/test_industries.py backend/tests/test_matching_stage64.py backend/tests/test_listings_stage63.py backend/tests/test_listings.py -q --no-header` | **121 passed** |
| Full backend suite | `python -m pytest backend/tests -q --no-header` | **694 passed, 1 skipped** |
| Stage 6.5 frontend | `npx vitest run src/test/industryConnectStage65.test.tsx --maxWorkers=1` | **6 passed** |
| Full frontend suite | `npx vitest run --maxWorkers=1` | **20 files / 111 tests passed** |
| TypeScript | `npx tsc --noEmit` | clean (no output) |
| Production build | `npx vite build` | succeeded |

Stage 6.5 tests cover: farmer creation and ownership; valid vs invalid opportunities; expired and
withdrawn listings; paused/closed/expired requirements; unverified/suspended/demonstration industries;
duplicate prevention and idempotent repeats; valid/invalid transitions; information request and farmer
response; accept/reject; withdrawal; cross-farmer and cross-organisation privacy; unauthenticated and
forbidden access; append-only history integrity; and stale-version conflicts.

Testing above is implementation testing only. It does **not** constitute independent acceptance.

## 10. Limitations and unresolved issues

- Acceptance is buyer interest only; negotiation, agreements/contracts, committed quantities,
  payments, delivery and logistics are deliberately out of scope.
- No SMS/WhatsApp/email or external notification is sent; status is visible only in the app.
- No new matching algorithm was added; Stage 6.4 remains authoritative.
- Administrators are read-only participants in this workflow.
- Schema suite has one historically slow case; it was run with `-v` and completed green.
- Independent acceptance and any real-organisation pilot have not been performed.

## 11. Safety confirmation

- Only Stage 6.5 was implemented.
- Stages 6.1–6.4 and pre-existing uncommitted changes were preserved.
- No staging, commit, push, branch switch, tag change, reset, clean or discard was performed.
- The development database was not migrated or modified.
- No independent acceptance is claimed.
