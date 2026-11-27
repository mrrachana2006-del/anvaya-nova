# PHASE F — IMPLEMENTATION REPORT (Integrated Farmer Decision Support)

**Project:** ANVAYA NOVA
**Date:** 2026-11-18
**Status:** IMPLEMENTED + TESTED (browser verification pending)

## 1. Scope delivered
- New endpoint `POST /api/v1/decision/integrated` returning 5 decision options:
  mandi sale, B2C direct selling, B2B industry sale, store-and-sell-later, value addition.
- Each option reports gross revenue, total expenses, net return, data status, assumptions,
  missing data. Options with insufficient inputs are "not_enough_data" (no fabricated values).
- Recommendation selects the highest estimated net return among available options and explains why.
- Missing-data list, assumptions, disclaimer, provenance on every response.
- Reuses `compute_return` (Phase C/D), storage decision formula (Phase E), and industry matching
  (Phase B) concepts. No duplicate financial formulas.
- Frontend `FarmerDecisionSupportPage` rewritten to call the endpoint and render a comparison
  table, recommendation, missing-data warnings and assumptions.

## 2. Files created / modified
Backend:
- `backend/app/schemas/decision.py` — added `DecisionOption`, `DecisionIntegratedRequest`,
  `DecisionIntegratedResponse`; restored `DecisionEvaluateResponse`.
- `backend/app/services/decision_service.py` — added `evaluate_integrated`; kept `evaluate_scenarios`.
- `backend/app/routes/decision.py` — added `POST /decision/integrated`; kept `/decision/evaluate`.

Frontend:
- `src/services/api.ts` — added `DecisionIntegrated*` types and `evaluateIntegratedDecision`.
- `src/pages/FarmerDecisionSupportPage.tsx` — rewritten to use the integrated endpoint.

Tests:
- `backend/tests/test_decision.py` — 4 tests.

Docs:
- `PHASE_F_GAP_ANALYSIS.md`, `PHASE_F_IMPLEMENTATION_REPORT.md`, `PHASE_F_DECISION_ENGINE_RULES.md`,
  `PHASE_F_DATA_PROVENANCE_REPORT.md`, `PHASE_F_TEST_RESULTS.md`, `PHASE_F_INTEGRATION_REPORT.md`.

## 3. API endpoints
- `POST /api/v1/decision/evaluate` (legacy, retained)
- `POST /api/v1/decision/integrated` (new)

## 4. Database changes
None.

## 5. Test results
- `backend/tests/test_decision.py`: 4 passed.
- Full backend suite: 299 passed.
- Frontend: tsc 0 errors, vitest 46 passed, build success.

## 6. Known limitations
- B2C retail reference resolution is not performed inside this endpoint; the farmer must supply
  `b2c_price_per_kg` (or the reference is reported as missing data).
- B2B industry matching / offered prices are not auto-fetched; the farmer supplies
  `buyer_offer_price`.
- AI quality assessment is not wired into this endpoint (tomato-only validated crop).
- Exportable decision report (PDF) not implemented.
- Browser E2E not automated.
PY