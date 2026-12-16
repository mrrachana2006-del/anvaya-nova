# Stage 6.6 — Negotiation and Procurement Tracking: Implementation Report

Status: **TESTED** (implementation testing complete; independent acceptance has not been performed).

Scope: Stage 6.6 only. Stages 6.1–6.5 and all pre-existing uncommitted changes were preserved. No
staging, commit, push, branch switch, tag change, reset, clean or discard was performed, and the
original development database was not migrated or modified.

## 1. Objective

Let a farmer and an industry organisation negotiate the terms of an **accepted Stage 6.5 enquiry**
through an append-only sequence of proposals and counterproposals, explicitly accept one proposal,
and then explicitly record a procurement agreement that can be tracked through its own lifecycle.

An accepted proposal records agreed terms only. An agreement records an arrangement between the
parties only. Neither confirms payment, escrow, financial settlement, physical delivery, logistics or
a legally generated contract.

## 2. Audit performed before implementation

- Branch `phase5-development`; nothing was staged; the extensive pre-existing uncommitted work was
  preserved.
- Read the Stage 6.1–6.5 implementation reports and the Stage 6 tracker.
- Inspected the enquiry, listing, requirement, industry, matching, auth/RBAC, offers, contracts,
  deliveries and settlements surfaces, plus models, schemas, routes, services, migrations and tests.
- Confirmed the migration head was `0024_industry_enquiry_workflow`.
- Confirmed the existing Phase 3.2.2 `procurement_requests` / `buyer_offers` / `contracts` flow is a
  separate request-based workflow without enquiry-originated proposal history, so it was not reused
  or altered.
- Treated Stage 6.5 acceptance as **interest only**. No accepted enquiry auto-creates a negotiation or
  agreement, and Stage 6.5 was not assumed to be independently accepted.

## 3. Files

### Backend

| File | Change |
| --- | --- |
| `backend/app/database/domain/enums.py` | Added `NegotiationStatus`, `ProposalStatus` and `AgreementStatus`. |
| `backend/app/database/domain/negotiations.py` | New models, FKs, relationships, checks, indexes and unique constraints for the five Stage 6.6 tables. |
| `backend/app/database/domain/__init__.py` | Registered the new models. |
| `backend/app/schemas/negotiations.py` | Request/response contracts, proposal thread, history, status counts, expiry and disclaimers. |
| `backend/app/services/negotiations_service.py` | Accepted-enquiry origin, party scoping, eligibility, validation, proposal/counterproposal rules, responses, cancellation, expiry, history, concurrency and idempotency. |
| `backend/app/services/agreements_service.py` | Explicit agreement creation, snapshotting, duplicate prevention, status lifecycle, reasons, concurrency, scoped reads and history. |
| `backend/app/routes/negotiations.py` | `/api/v1/negotiations` and `/api/v1/agreements` endpoints with error mapping and audit logging. |
| `backend/app/routes/__init__.py`, `backend/app/main.py` | Router registration. |
| `backend/alembic/versions/0025_negotiation_procurement_tracking.py` | Additive, guarded migration from `0024`; downgrade refused. |
| `backend/tests/test_negotiations_stage66.py` | New Stage 6.6 tests (19). |
| `backend/tests/test_schema_management.py` | Head, revision-order, legacy-drop and pending-schema assertions updated to `0025`. |

### Frontend

| File | Change |
| --- | --- |
| `src/lib/negotiations.ts` | Types, labels/tones, action eligibility, agreement transition map, formatting and proposal-form validation. |
| `src/services/negotiationsApi.ts` | Authenticated negotiation and agreement API client. |
| `src/pages/NegotiationWorkspacePage.tsx` | Shared farmer/industry/admin workspace with negotiation and agreement tabs, dashboards, proposal thread, actions, history and confirmations. |
| `src/app/paths.ts`, `src/app/navigation.ts`, `src/app/AppRouter.tsx`, `src/data/types.ts` | `/negotiations` route, `negotiations` page id, role-aware navigation and lazy route. |
| `src/test/negotiationsLib.test.ts` | Helper/validation tests (14). |
| `src/test/negotiationsApi.test.ts` | API client tests (6). |
| `src/test/negotiationWorkspacePage.test.tsx` | Farmer/buyer/admin workflow tests (5). |

### Reports

| File | Change |
| --- | --- |
| `reports/STAGE6_IMPLEMENTATION_TRACKER.md` | Stage 6.6 marked TESTED with checklist and verification evidence. |
| `reports/STAGE6_6_IMPLEMENTATION_REPORT.md` | This report. |

## 4. Database and migration

Migration `0025_negotiation_procurement_tracking` follows head `0024_industry_enquiry_workflow`. It is
additive and guarded: every table and index is created only when missing, so a fresh schema created
from SQLAlchemy metadata and an upgrade from `0024` both converge. No existing table, column, record
or accepted migration was modified. The downgrade refuses to drop the append-only audit history.

### `enquiry_negotiations`

- Primary key `id`; unique `negotiation_code`.
- Foreign keys to `industry_enquiries`, `farmer_profiles`, `produce_listings`, `industries`,
  `buyer_profiles`, `industry_requirements` and `crops`.
- One negotiation per enquiry: `uq_enquiry_negotiations_enquiry` on `enquiry_id`.
- Status, initiation note, expiry, agreed/rejected/expired/cancelled timestamps, cancellation actor
  role/reason, `version`, created/updated timestamps.
- Party/status indexes `(farmer_id, status)` and `(industry_id, status)` plus code/status indexes.

### `enquiry_proposals`

- Primary key `id`; unique `proposal_code`; parent linkage through `parent_proposal_id`.
- Preserves the proposer (`actor_user_id`, `actor_role`) and response attribution
  (`status_changed_by_user_id`, `status_changed_by_role`, `status_changed_at`).
- Commercial fields: `quantity_value`, `unit`, `quantity_kg`, `price_per_unit`, `price_per_kg`,
  `currency`, `total_value`, `collection_or_delivery_date`, `location`, `terms`.
- Status is one of `pending`, `countered`, `accepted`, `rejected`, `withdrawn`, `expired`.
- Checks enforce positive quantity/price/total value, unit in `kg`/`quintal`/`tonne`, currency `INR`
  and a non-negative version. Terms are immutable after insertion; only status/response fields change.

### `enquiry_negotiation_events`

Append-only history with negotiation id, optional proposal id, action, previous/new status, actor user
id and role, reason, message and timestamp. Indexed by negotiation, action, actor and created time.

### `procurement_agreements`

- Primary key `id`; unique `agreement_code`.
- Foreign keys to the negotiation, accepted proposal, enquiry, farmer, listing, industry, buyer,
  requirement and crop.
- Unique `negotiation_id` (`uq_procurement_agreements_negotiation`) and unique
  `accepted_proposal_id` (`uq_procurement_agreements_proposal`) prevent duplicate agreements.
- Frozen snapshots of farmer/industry/buyer/enquiry/negotiation/proposal codes and names, plus the
  accepted proposal's quantity, unit, normalised quantity/price, INR currency, total value, date,
  location and terms.
- Lifecycle timestamps, cancellation actor role/reason, dispute reason and `version`.
- Checks enforce positive quantity/price/total value, supported units, INR currency and a positive
  version.

### `procurement_agreement_events`

Append-only agreement history with action, previous/new status, actor id/role, reason, message and
timestamp.

The original development database `backend/anvaya_nova.db` remains at revision
`0018_market_ingestion_enhancements`; it was not migrated or modified.

## 5. API endpoints

Base prefixes: `/api/v1/negotiations` and `/api/v1/agreements`.

| Method | Path | Purpose |
| --- | --- | --- |
| `POST` | `/negotiations` | Start a negotiation from an accepted enquiry, optionally with an opening proposal (idempotent for the same enquiry). |
| `GET` | `/negotiations/mine` | Farmer's negotiation threads with status counts. |
| `GET` | `/negotiations/incoming` | Industry's incoming threads; administrators receive all threads read-only. |
| `GET` | `/negotiations/{id}` | Scoped negotiation detail with the full proposal thread. |
| `GET` | `/negotiations/{id}/history` | Append-only negotiation events. |
| `POST` | `/negotiations/{id}/proposals` | Submit a proposal or counterproposal. |
| `POST` | `/negotiations/{id}/proposals/{proposal_id}/accept` | Explicit acceptance by the other party. |
| `POST` | `/negotiations/{id}/proposals/{proposal_id}/reject` | Reject a pending proposal (reason required). |
| `POST` | `/negotiations/{id}/proposals/{proposal_id}/withdraw` | Withdraw the caller's own pending proposal. |
| `POST` | `/negotiations/{id}/cancel` | Cancel a live negotiation (reason required). |
| `POST` | `/negotiations/{id}/reject` | Reject a live negotiation (reason required). |
| `POST` | `/agreements` | Explicitly record a draft agreement from an agreed negotiation and its accepted proposal. |
| `GET` | `/agreements/mine` | Farmer's agreements with status counts. |
| `GET` | `/agreements/incoming` | Industry's agreements; administrators read-only. |
| `GET` | `/agreements/{id}` | Scoped agreement detail. |
| `GET` | `/agreements/{id}/history` | Append-only agreement events. |
| `PATCH` | `/agreements/{id}/status` | Advance or close an agreement through the allowed transition map. |

Errors use `400` (invalid data/transition), `401` (unauthenticated), `403` (wrong role, ownership,
organisation or unapproved buyer), `404` (not visible/not found) and `409` (stale version or duplicate
conflict).

## 6. Lifecycle and rules

### Negotiation

Statuses: `initiated`, `negotiating`, `proposal_submitted`, `counter_proposed`, `agreed`, `rejected`,
`cancelled`, `expired`. `agreed`, `rejected`, `cancelled` and `expired` are terminal.

- A negotiation starts only from an enquiry whose status is `accepted`; the caller must be the owning
  farmer or the owning industry's approved buyer.
- The listing must still belong to the enquiry's farmer, the requirement must still belong to the
  enquiry's industry, and the industry must still be verified, active and non-demonstration.
- One negotiation per enquiry is enforced by both service logic and a unique constraint.
- Repeating the same initiation returns the existing thread instead of creating a duplicate.

### Proposals and counterproposals

Statuses: `pending`, `countered`, `accepted`, `rejected`, `withdrawn`, `expired`.

- Every proposal and counterproposal is a new row. The parent is marked `countered`; its terms remain
  unchanged and visible in history.
- Only one live pending proposal may exist. The party that made it may withdraw it; the other party
  may accept, reject or counter it.
- A party cannot accept or reject its own proposal, and cannot counter its own pending proposal.
- An identical counterproposal is refused with an explicit message; the other party must accept the
  pending terms or change at least one term.
- Acceptance requires explicit confirmation in the UI, is attributed to the accepting user, and freezes
  the accepted terms. Later proposals cannot change an accepted proposal.
- Rejection and negotiation cancellation require a reason. Cancellation withdraws a pending proposal and
  records why.
- Expiry must be in the future at creation. Reads and actions lazily expire overdue threads and mark
  pending proposals `expired`.

### Validation and normalisation

- Quantity must be positive, at most three decimal places, and not exceed the listing's available
  quantity or the requirement's maximum; it must also meet the requirement's minimum.
- Price must be positive, at most two decimal places (INR paise), and produce a positive total value.
- Units are normalised to `kg`, `quintal` or `tonne` (`ton` is accepted as a `tonne` alias). Original
  quantity/unit and price per unit are preserved; `quantity_kg` and `price_per_kg` are stored for
  comparison.
- Currency is fixed to `INR`.
- The collection or delivery date cannot be in the past.

### Agreements

Statuses and transitions:

- `draft` → `confirmed` or `cancelled`
- `confirmed` → `in_progress`, `cancelled` or `disputed`
- `in_progress` → `completed`, `cancelled` or `disputed`
- `disputed` → `confirmed`, `in_progress`, `completed` or `cancelled`
- `completed` and `cancelled` are terminal

Creation requires an `agreed` negotiation with an accepted proposal and is always explicit. The
agreement is created as `draft`; it snapshots the accepted terms and party/reference labels so later
profile or listing edits cannot rewrite what was recorded. Duplicate creation for the same negotiation
or accepted proposal is prevented by unique constraints and returns the existing agreement
idempotently. `cancelled` and `disputed` require a reason. Confirmation is not proof of payment or
physical delivery.

### Authorization, concurrency and history

- Farmers see only their own negotiations/agreements; buyers see only their organisation's records;
  administrators list/view/history only and cannot act for either party.
- Cross-party reads/writes are hidden (`404`) or refused (`403`), and unapproved or ineligible
  industries cannot start or advance negotiations.
- `expected_version` is checked on mutating calls; stale versions return `409`. Repeated identical
  terminal actions are idempotent and do not append duplicate events.
- Negotiation and agreement histories are append-only. Events record actor, previous/new status,
  action, reason/message and timestamp. No private contact data is exposed through these records.

## 7. Frontend

`NegotiationWorkspacePage` is shared by farmers, buyers and administrators at `/negotiations`, with
role-aware navigation entries for all three roles.

- Negotiation and agreement tabs with status filters and count-based summary cards.
- Active negotiations, pending proposals, agreed terms, closed negotiations, draft agreements, active
  agreements, completed agreements and cancelled/disputed agreements are derived from backend counts.
- Upcoming proposed/agreed collection or delivery dates are shown only when recorded, labelled as
  proposed/agreed dates rather than delivery tracking.
- Role-aware list cards show the counterparty, negotiated terms, status, version, expiry and agreement
  link. Empty, loading and error states are explicit.
- Starting a negotiation loads the caller's accepted enquiries, pre-fills quantity/price/location where
  available, validates the opening proposal and supports an optional future expiry.
- The proposal thread shows every turn, actor role, status, original and normalised quantities/prices,
  total value, date, location, terms and timestamps.
- Accept, reject, counter, withdraw, cancel, create-agreement and agreement-status actions use
  confirmation dialogs, required reasons where applicable and server-aligned validation checks.
- Agreement detail shows frozen terms, lifecycle status, cancellation/dispute reasons and the
  append-only history. Administrators see read-only history with no transition controls.
- Disclaimers state that proposals/agreements are records only and do not confirm payment or delivery.

## 8. Exclusions observed

No payment gateway, escrow, financial settlement, bank integration, automatic payment confirmation,
GPS delivery tracking, logistics integration, SMS/WhatsApp messaging, external AI or automated legal
contract generation was added. Existing offers, contracts, deliveries and settlements remain
untouched.

## 9. Verification results

All results below are actual runs from this implementation. Nothing is fabricated.

- Stage 6.6 backend tests:
  `backend/tests/test_negotiations_stage66.py` — **19 passed** in 26.40s.
- Schema/migrations:
  `backend/tests/test_schema_management.py` — **101 passed** in 447.82s at HEAD
  `0025_negotiation_procurement_tracking`.
- Full backend suite:
  `python -m pytest backend/tests -q --no-header` — **713 passed, 1 skipped** in 557.86s.
- Stage 6.6 frontend tests:
  `src/test/negotiationsLib.test.ts`, `src/test/negotiationsApi.test.ts`,
  `src/test/negotiationWorkspacePage.test.tsx` — **3 files / 25 tests passed** in 8.31s.
- Full frontend suite:
  `npx vitest run --maxWorkers=1` — **23 files / 136 tests passed** in 53.39s.
- TypeScript: `npx tsc --noEmit` — clean.
- Production build: `npx vite build` — **1678 modules transformed**, build succeeded in 7.50s;
  `NegotiationWorkspacePage` chunk emitted at 43.80 kB.

The Stage 6.6 backend cases cover: accepted-enquiry origin; farmer- and industry-initiated
negotiations; opening proposals; counterproposals preserving history and frozen terms; quantity/price
validation; quintal/tonne conversion; pending-proposal rules; self-acceptance refusal; explicit
acceptance and post-acceptance freeze; stale-version conflicts; reject/cancel reasons; cancellation
withdrawing a pending proposal; lazy expiry; past-expiry and suspended-industry refusal;
cross-farmer/cross-organisation isolation; agreement creation with frozen terms; duplicate prevention;
the agreement transition map and concurrency; dispute/cancellation reasons; and agreement
authorization.

During frontend verification, a real defect was found and fixed: agreement-status actions silently
returned because the shared submit handler required a selected negotiation even when the action was
opened from the Agreements tab. The handler now validates agreement actions independently, and the
targeted page tests pass.

## 10. Repository and safety state

- All pre-existing uncommitted work is preserved.
- Stage 6.6 added the five-table migration, backend domain/schema/service/route files, backend tests,
  frontend helpers/API/page/tests, route/navigation wiring and this report.
- Nothing is staged; no commit, push, branch switch, tag change, reset, clean or discard was performed.
- The original development database remains at revision `0018_market_ingestion_enhancements`.
- No accepted migration was modified.

## 11. Boundaries

This report records implementation verification only. **TESTED does not mean ACCEPTED.** Independent
acceptance has not been performed. The feature records proposals, negotiations and agreements; it does
not establish real-world fulfilment, payment, delivery, legal validity or pilot readiness.
