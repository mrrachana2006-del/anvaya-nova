# PHASE F — INTEGRATED FARMER DECISION SUPPORT: GAP ANALYSIS

**Project:** ANVAYA NOVA
**Date:** 2026-11-18

## 1. Existing implementation (verified)

- `backend/app/routes/decision.py` — single `POST /api/v1/decision/evaluate` endpoint, farmer-only.
- `backend/app/services/decision_service.py` — `evaluate_scenarios(...)` returns 4 heuristic scenarios
  (sell now, store+sell, institutional buyer, process) with **fabricated assumptions**:
  - storage price appreciation 0.5%/day
  - processed product price = 2.5 × mandi price
  - processing yield 0.6
  These are not verified and must not be presented as facts.
- `backend/app/schemas/decision.py` — `DecisionEvaluateRequest/Response` with the above fields.
- Frontend: `src/pages/FarmerDecisionSupportPage.tsx` — a large page with **hardcoded** figures
  (₹11,200 gross, ₹160/kg buy-back, "Guaranteed local retail buy-back", named SHG unit) — flagged
  in earlier reports as an out-of-scope finding.
- `src/services/api.ts` exposes `evaluateDecision` (need to verify).

## 2. Gaps against the roadmap

| # | Requirement | Current state | Gap |
|---|---|---|---|
| 1 | All 5 decision options represented (mandi, B2C, B2B, store, value-addition) | 4 scenarios, value-addition fabricated | Need real integration |
| 2 | Use actual available records (listing, crop, quantity, grade, AI quality if validated, mandi price, retail price/reference, industry match, processing catalogue, storage) | Only scalar inputs | Need listing-aware aggregation |
| 3 | Mandi sale: gross = Q × mandi price; net = gross − transport − handling − other; price labelled by source | Uses current_market_price input | Keep, but label source |
| 4 | B2C: reuse Phase C calculation service (no duplicate formula) | Not integrated | Integrate EstimateService / compute_return |
| 5 | B2B: use Phase B industry matching; offered price only if available; match ≠ purchase | Not integrated | Integrate industries service |
| 6 | Store: reuse Phase E storage calculator; no invented future prices | Fabricated 0.5%/day appreciation | Remove fabrication; use user-entered expected price |
| 7 | Value-addition: reuse Phase D product + calculator | Fabricated 2.5× premium | Remove fabrication; use user-entered selling price |
| 8 | Comparison dashboard with "Not enough data" instead of fabricated values | All scenarios always computed | Add availability flags |
| 9 | Recommendation engine with inputs/sources/assumptions/missing data/limitations | Only best_scenario name | Need explainable output |
| 10 | Farmer-friendly explanation | None | Add |
| 11 | Frontend `/decision-support` page connected to backend | Hardcoded page | Rewrite to use real endpoint |
| 12 | Preserve existing Stitch layout | Page exists | Reuse components |

## 3. Honesty constraints

- No storage price appreciation, no processing premium, no yield factor is invented. Where a
  value is needed and not supplied, the option is reported as "not enough data".
- Industry match is not a confirmed purchase.
- AI quality assessment is used only for tomato (validated crop).
- All calculated figures labelled ESTIMATE / SCENARIO.

## 4. Implementation plan (Phase F)

1. Backend: extend `DecisionEvaluateRequest` to accept `listing_id` and optional inputs (mandi
   price with source label, B2C params, B2B industry_id + offered price, storage params,
   value-addition params). Keep backward-compatible scalar fields.
2. Backend: rewrite `evaluate_scenarios` (or add `evaluate_integrated`) to:
   - Resolve listing defaults (crop, quantity, grade, location).
   - Compute each option only when sufficient inputs exist; mark others "not enough data".
   - Reuse `compute_return` for B2C and value-addition; reuse storage decision formula; reuse
     industries matching for B2B.
   - Return option list with gross/expenses/net/data_status, recommendation with reasons,
     missing-data list, assumptions, disclaimer.
3. Route: keep `POST /api/v1/decision/evaluate` (backward compatible) + maybe add
   `/api/v1/decision/integrated`? Prefer extending existing endpoint to avoid duplication.
4. Frontend: rewrite `FarmerDecisionSupportPage` to call the endpoint, render comparison table,
   cost breakdown, data-source labels, missing-data warnings, recommendation explanation,
   scenario adjustment. Preserve layout.
5. Tests: backend (5 options, reuse, missing data, auth, tenant isolation, arithmetic) + frontend.
6. Reports: PHASE_F_*.

## 5. Out of scope
- Consumer marketplace.
- Real payment/delivery.
- Phase G+ (not in roadmap).
PY