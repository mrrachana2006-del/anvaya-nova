# PHASE 3.2.2.3 — CONTRACT MANAGEMENT: COMPLETION REPORT

**Scope:** Frozen contract generation from an accepted buyer offer, two-party confirmation /
cancellation lifecycle, role-protected contract APIs, PDF export, and real buyer/farmer frontend
contract pages.

**Status:** ✅ Complete (implementation + migration + backend tests + frontend tests + build +
live runtime verification).

**Date:** 2026-11-17 (Phase executed on top of Phase 3.2.2.2 offer negotiation)

---

## 1. Executive Summary

Phase 3.2.2.3 closes the commercial loop that Phase 3.2.2.2 deliberately left open: accepting an
offer records the commercial agreement, and **generating a contract freezes it**.

A contract can now only be created from a procurement offer whose status is `accepted`. Every
commercial and descriptive term is snapshotted onto the `contracts` row at generation time, so later
listing, profile, pricing or delivery edits can no longer silently rewrite an agreement. Both parties
then confirm independently (buyer or farmer, never a proxy), each transition is attributed and audited,
and the contract can be exported as a PDF. Amendments remain a future workflow; the original snapshot is
preserved.

---

## 2. Backend Architecture & File Manifest

### 2.1 New / changed backend files

| File | Change |
|---|---|
| `backend/alembic/versions/0007_contracts_phase3223.py` | **New additive migration** (`0007_contracts_phase3223`, `down_revision = 0006_offers_phase3222`). Widens `contracts.status` `VARCHAR(16) → VARCHAR(32)`, adds snapshot + confirmation + cancellation columns and the freshness range check constraint. Verified up/down/up on a scratch DB copy, then applied to the real DB (head = `0007_contracts_phase3223`). |
| `backend/app/database/domain/enums.py` | `ContractStatus` extended with `GENERATED`, `PENDING_CONFIRMATION`, `PARTIALLY_CONFIRMED`, `CONFIRMED` (legacy `draft / active / in_transit / delivered / settled / cancelled` retained). |
| `backend/app/database/domain/commerce.py` | `Contract` extended with immutable snapshot columns (`crop_name`, `variety`, `unit`, `freshness_label`, `freshness_score`, `delivery_location`, `delivery_window`, `delivery_date`, `listing_code`, `request_code`, `offer_code`, `buyer_organization`, `farmer_name`), confirmation attribution columns, cancellation attribution columns, and relationships. |
| `backend/app/schemas/contracts.py` | **New.** `ContractGenerate` (optional non-commercial `note` only), `ContractCancel` (`reason` required), `ContractOut`, `ContractListResponse`. |
| `backend/app/services/contracts_service.py` | **New.** `generate_from_offer`, `confirm`, `cancel`, `list_mine`, `list_incoming`, `get_mine`, `get_incoming`, `to_out`, `to_list_response`, `build_pdf` (ReportLab snapshot renderer). |
| `backend/app/routes/contracts.py` | **New.** Role-scoped buyer + farmer contract routers under `/api/v1/contracts`. |
| `backend/app/routes/__init__.py`, `backend/app/main.py` | Router registration for `contracts`. |
| `backend/tests/test_contracts.py` | **New.** 18 phase tests. |
| `backend/tests/test_procurement.py` | Fixed pre-existing cross-phase isolation issue (global row-count assertions replaced with before/after snapshots). |

### 2.2 Design decisions applied (approved defaults)

- **Generation:** either party to the accepted offer may generate, once. The second attempt returns a
  clean `409 contract_exists` carrying the existing `contract_code`.
- **Cancellation:** allowed from any non-cancelled state, including `CONFIRMED`, with mandatory reason and
  actor / role attribution; the original snapshot and prior confirmations are preserved.
- **Commercial terms:** read-only after generation; no update or amendment endpoint in this phase.

---

## 3. Implemented API Endpoints

All under `/api/v1`, role-scoped via the existing `ApprovedBuyerUser` / `FarmerUser` dependencies and the
shared error envelope (`{code, message}`) used by the offers module.

### 3.1 Buyer endpoints

| Method | Endpoint | Purpose | Status |
|---|---|---|---|
| `POST` | `/api/v1/contracts/from-offer/{offer_id}` | Generate a frozen contract from the buyer's accepted offer | `201` / `400` / `404` / `409` |
| `GET` | `/api/v1/contracts/mine` | Buyer contract list (optional `status` filter, pagination) | `200` |
| `GET` | `/api/v1/contracts/mine/{contract_id}` | Buyer contract detail | `200` / `404` |
| `POST` | `/api/v1/contracts/mine/{contract_id}/confirm` | Buyer confirms its own side | `200` / `400` / `404` |
| `POST` | `/api/v1/contracts/mine/{contract_id}/cancel` | Buyer cancels with a mandatory reason | `200` / `400` / `404` |
| `GET` | `/api/v1/contracts/mine/{contract_id}/document.pdf` | Buyer downloads the frozen snapshot as PDF | `200` / `404` |

### 3.2 Farmer endpoints

| Method | Endpoint | Purpose | Status |
|---|---|---|---|
| `POST` | `/api/v1/contracts/incoming/from-offer/{offer_id}` | Generate a frozen contract from the farmer's accepted offer | `201` / `400` / `404` / `409` |
| `GET` | `/api/v1/contracts/incoming` | Farmer contract list (optional `status` filter, pagination) | `200` |
| `GET` | `/api/v1/contracts/incoming/{contract_id}` | Farmer contract detail | `200` / `404` |
| `POST` | `/api/v1/contracts/incoming/{contract_id}/confirm` | Farmer confirms its own side | `200` / `400` / `404` |
| `POST` | `/api/v1/contracts/incoming/{contract_id}/cancel` | Farmer cancels with a mandatory reason | `200` / `400` / `404` |
| `GET` | `/api/v1/contracts/incoming/{contract_id}/document.pdf` | Farmer downloads the frozen snapshot as PDF | `200` / `404` |

### 3.3 Error contract

| Code | Meaning | Example |
|---|---|---|
| `not_found` | Offer/contract not visible to the authenticated party | `404` |
| `invalid_contract` | Offer not accepted / not awaiting confirmation / already cancelled / missing reason | `400` |
| `contract_exists` | Accepted offer already has a contract | `409` (body includes `contract_id`, `contract_code`) |

---

## 4. Database Architecture & Lifecycle

- **Source of truth for commercial terms:** the `ACCEPTED` `BuyerOffer` (price, quantity, delivery terms,
  pickup flag). Accepting never creates a contract or transaction — generation is a separate explicit step.
- **Snapshot columns** (`contracts`): `crop_name`, `variety`, `unit`, `freshness_label`, `freshness_score`,
  `delivery_location`, `delivery_window`, `delivery_date`, `listing_code`, `request_code`, `offer_code`,
  `buyer_organization`, `farmer_name`.
- **Confirmation columns:** `buyer_confirmed_at / buyer_confirmed_by_user_id`, `farmer_confirmed_at /
  farmer_confirmed_by_user_id`, `signed_at`.
- **Cancellation columns:** `cancelled_at`, `cancelled_by_user_id`, `cancelled_by_role`,
  `cancellation_reason`.

### 4.1 Status machine

```
                 generate (from ACCEPTED offer)
GENERATED ───────────────────────────────► PENDING_CONFIRMATION
      │                                        │  buyer confirms
      │                                        ▼
      │                                   PARTIALLY_CONFIRMED ◄─── farmer confirms
      │                                        │
      └──────────────────────── buyer confirms
                       ▼
                   CONFIRMED
```

```
CONFIRMED ─────────────────────────────────────► CANCELLED   (cancel allowed with reason)
(PARTIALLY_CONFIRMED | PENDING_CONFIRMATION | GENERATED) ──► CANCELLED
CANCELLED ──────────────────────────────────────────► terminal (no confirm/cancel)
```

- `PENDING_CONFIRMATION → PARTIALLY_CONFIRMED → CONFIRMED` per-party; full confirmation sets `signed_at`.
- Re-confirmation is idempotent (same timestamp/actor preserved).
- No confirmation after cancellation; no double cancellation.

---

## 5. Automated Verification Results

### 5.1 Backend — pytest

- `backend/tests/test_contracts.py`: **18/18 passed** (generation from accepted offer, snapshot survival
  after listing edit, duplicate `409`, rejection for pending/countered/declined/withdrawn, either-party
  generation once, cross-party scoping, two-party lifecycle, idempotency, scoped confirmations, cancellation
  attribution, mandatory reason, cancel-after-confirm, list/filter, PDF, audit).
- Full backend suite: **143 passed, 0 failed** (includes the Phase 3.2.2 offer, procurement, listing,
  quality, post-harvest, buyer-approval, auth, api, vision suites).

### 5.2 Frontend — vitest + build

- `src/test/contractApi.test.ts`: **new**, contract API + presentation-rule coverage.
- `src/test/offersPanel.test.tsx`: mock updated for the new contract API surface.
- Full frontend suite: **21/21 passed**.
- `npm run build` (`tsc && vite build`): **clean, 0 TypeScript errors**.

### 5.3 Migration integrity

- Applied to real SQLite DB (`alembic upgrade head` → `0007_contracts_phase3223`).
- Reversible on a scratch copy (`upgrade 0006 → 0007 → downgrade 0007 → upgrade head`).

### 5.4 Live runtime verification (demo accounts: `buyer@anvaya.local` / `farmer@anvaya.local`,
password `AnvayaDemo#2026`)

Backend was restarted on a fresh process (previous PID stopped) so the new contract routes were live:

- `GET /api/v1/health` → `200`; OpenAPI lists all 12 `/api/v1/contracts*` paths.
- Generated contract from accepted offer `2` (`OF-20261117-1E408775`, ₹29/kg):
  `CTR-20261117-D9E39216`, status `pending_confirmation`, quantity `2 kg`, agreed price `₹29`,
  gross `₹58`, delivery `Hosakote Hub` by `2026-11-23`, terms `Farmer delivers to collection hub`.
- Farmer confirm → `200` (`partially_confirmed`, farmer attribution recorded).
- Buyer confirm → `200` (`confirmed`, `signed_at` recorded).
- PDF → `200`, `content-type: application/pdf`, body `%PDF-1.4`, disposition
  `attachment; filename="CTR-20261117-D9E39216.pdf"`.
- Duplicate generation → `409` with `detail.code = "contract_exists"` and existing `contract_code`.
- Cancellation (from `CONFIRMED`) → `200`, status `cancelled`, actor/reason recorded.
- Confirm after cancel → `400`; cancel again → `400`.

### 5.5 Browser verification (Vite dev server + live backend)

- `/buyer/contracts` (buyer): real contract card rendered — status chip, parties, quantity/price/total,
  delivery, both confirmation states, cancellation attribution, next-action copy. No console errors.
- `/contracts` (farmer): same shared workspace rendered the cancelled contract for the farmer; no console
  errors.
- `/buyer/offers` and `/farmer/listings`: accepted offer now renders `CONTRACT CTR-… View contract`
  instead of a generate affordance; pending offers still render `Generate contract`.
- `/dashboard` (both roles): real contract counters render (farmer: total / awaiting / confirmed).

---

## 6. Operating Status & Next Steps

- **Phase 3.2.2.3 is complete.** No later phase has been started.
- Pre-migration backup retained at
  `backend/backups/anvaya_nova_pre_phase3223_20261117_155710.db`.
- Known scope boundaries (intentional, documented): first-page-only contract lists (existing app pattern),
  no amendment workflow, no delivery scheduling, no transactions/settlements/payments in this phase.
  `MultiBuyerProcurementPage` (legacy simulated UI) remains untouched and unreferenced by contract flows.
- **Recommended next step:** Phase 3.2.3 (or the platform's next approved milestone) — typically contract
  amendments, delivery scheduling / weighbridge capture, or settlement linkage.
