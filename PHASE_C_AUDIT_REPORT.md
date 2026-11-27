# PHASE C — B2C DIRECT SELLING: AUDIT REPORT

**Project:** ANVAYA NOVA — Bio-Quality AI Core
**Date:** 2026-11-18
**Status:** VERIFIED (backend + frontend + live API) — manual browser checklist outstanding
**Prerequisite reports:** PHASE_C_AUDIT_AND_PLAN.md, PHASE_C_IMPLEMENTATION_REPORT.md,
PHASE_C_CALCULATION_RULES.md, PHASE_C_DATA_VERIFICATION_REPORT.md, PHASE_C_TEST_RESULTS.md

---

## 1. Audit scope

This audit re-verifies Phase C (B2C direct selling) against the acceptance conditions in the
full implementation roadmap before any Phase D work begins:

1. Requirements implemented.
2. Database changes safe.
3. Backend endpoints work.
4. Frontend connected.
5. Authorization works.
6. Data sources transparent.
7. No fabricated agricultural or financial data.
8. Unit and integration tests pass.
9. Full regression suite passes.
10. Browser workflows verified (manual — sandbox limitation).
11. Documentation complete.
12. No existing feature regressed.

## 2. Existing implementation inventory (verified against source)

| Component | Location | Status |
| --- | --- | --- |
| Migration `0015_b2c_direct_selling` | `backend/alembic/versions/0015_b2c_direct_selling.py` | Applied; alembic head confirmed `0015_b2c_direct_selling` |
| Tables `retail_price_references`, `b2c_selling_plans` | `backend/app/database/domain/b2c.py` | Present, additive, FKs to `crops` and `produce_listings` |
| Schemas | `backend/app/schemas/b2c.py` | 16 models incl. Phase D comparison additions |
| Service layer | `backend/app/services/b2c_service.py` | `RetailPriceService`, `SellingPlanService`, `EstimateService`, `CatalogueService` |
| Shared calculator | `backend/app/services/return_calculator.py` | `compute_return` / `ReturnBreakdown` / `CalculationError` (Phase D addition, Phase C tests guard it) |
| Routes (9 endpoints) | `backend/app/routes/b2c.py` | `GET /channels`, `GET/POST /reference-prices`, `PATCH .../deactivate`, `GET /catalogue`, `GET/PUT /plans/{listing_id}`, `POST /plans/{listing_id}/estimate` |
| Plus Phase D comparison | `POST /comparison` | Added; farmer-only; computed, not stored |
| Frontend types/helpers | `src/lib/b2c.ts` | Present |
| Frontend API client | `src/services/b2cApi.ts` | Present |
| Frontend page | `src/pages/B2CSellingPage.tsx` | Wired, farmer-only route `/b2c-selling` |
| Navigation | `src/app/navigation.ts` | "Sell direct" in "Sell my produce" |
| Route registration | `src/app/AppRouter.tsx`, `src/app/paths.ts` | `b2c-selling` PageId, ROUTES.b2cSelling, PAGE_PATHS, prefix map |

## 3. Endpoint verification (live, 2026-11-18)

Live backend restarted on `127.0.0.1:8000` with the current code (no `--reload`).

| Check | Result |
| --- | --- |
| `GET /api/v1/health` | 200, database connected |
| `GET /api/v1/b2c/channels` | 200, exactly 5 channels |
| `GET /api/v1/b2c/catalogue` (farmer) | 200, lists only the caller's own listing (1 item for the demo farmer) |
| `GET /api/v1/b2c/catalogue` (buyer) | 403 |
| `POST /api/v1/b2c/reference-prices` (farmer) | 403 |
| `POST /api/v1/b2c/reference-prices` (admin) | 201, provenance `VERIFIED_REFERENCE` |
| `GET /api/v1/b2c/reference-prices` | 200, empty list carries the explanatory note |
| `POST /api/v1/b2c/plans/{id}/estimate` | 200, full breakdown with assumptions |
| `POST /api/v1/b2c/comparison` | 200, returns 2444 / 2960 for the documented 100 kg example |

## 4. Authorization and tenant isolation

- Catalogue is scoped to `ProduceListing.farmer_id == user.id`; a farmer requesting another
  farmer's listing id receives 404 (not 403, to avoid leaking existence).
- Reference writes are admin-only; farmers and buyers receive 403.
- Reference reads are open to authenticated users (needed so farmers can cite one).
- Selling plans are keyed by listing and re-checked for ownership on every read/write/estimate.
- Verified by `backend/tests/test_b2c.py` (ownership, cross-tenant, role matrix).

## 5. Price-source transparency

- B2C estimate accepts exactly one price source: a farmer-entered price (`USER_ENTERED`) or a
  cited retail reference (`VERIFIED_REFERENCE`); both together are rejected with 400.
- A retail reference is validated for crop match and active status; inactive or wrong-crop
  references are rejected.
- No mandi or generated price is ever used as a retail price; empty reference table ships with
  an honest empty state and note.
- Provenance and source name are returned on every estimate and on every comparison side.

## 6. Calculation verification

The shared `compute_return` function implements the documented formula. Phase C's 49 tests and
Phase D's 31 tests exercise it, including:

- Exact arithmetic for the documented example (100 kg, B2B 28/kg, B2C 40/kg → net 2444 / 2960).
- Wastage, packaging, commission, fixed costs.
- Break-even price, cost per kg, net per kg.
- Zero/negative quantity, wastage ≥ 100, commission ≥ 100, negative costs → rejected.
- Sellable quantity of zero → rejected.
- Losses preserved (negative net return shown, not hidden).

## 7. Persistence

- `b2c_selling_plans` stores inputs only, never computed outputs (no stale results).
- `retail_price_references` ships empty; verified by `test_no_fabricated_references` and
  `test_comparison_persists_nothing`.
- Additive migration only; no records deleted; alembic head `0015_b2c_direct_selling`.

## 8. Frontend

- `B2CSellingPage.tsx` is wired to `/b2c-selling`, farmer-only guard.
- `b2cApi.ts` and `lib/b2c.ts` provide types, helpers, formatting and labels.
- `npx tsc --noEmit` passes (0 errors).
- `npx vitest run` passes: 46 tests across 7 files, including `b2cApi.test.ts` (14 tests).
- `npm run build` succeeds.

## 9. Test counts

| Suite | Count | Result |
| --- | --- | --- |
| `backend/tests/test_b2c.py` | 49 | pass |
| `backend/tests/test_comparison.py` | 31 | pass |
| Full backend suite | 292 | pass |
| Frontend vitest | 46 | pass |
| tsc | — | 0 errors |
| build | — | success |

## 10. Known limitations / honest statements

- Consumer ordering, payment and delivery are **not** implemented; the module is a selling
  planner only, as required.
- Retail reference table ships empty; no fabricated retail prices exist.
- Browser E2E automation is not available in this sandbox; the manual browser checklist in
  PHASE_C_TEST_RESULTS.md must be completed by the user (frontend is reachable at
  `http://localhost:3000`).
- AI grading is validated for tomato only; no claim is made for other crops.

## 11. Phase C verdict

All backend and frontend acceptance conditions are met. The only outstanding item is the manual
browser checklist, which cannot be automated in this environment. Phase C is **TESTED** and ready
for **BROWSER VERIFIED** once the user completes the checklist; it is not marked ACCEPTED until
that happens.
