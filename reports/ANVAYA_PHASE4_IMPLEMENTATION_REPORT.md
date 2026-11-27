# ANVAYA PHASE 4 — IMPLEMENTATION REPORT

**Project:** ANVAYA NOVA
**Date:** 2026-11-27
**Status:** Implemented, tested, live-verified. Awaiting user acceptance. Phase 5 not started.

---

## 1. What Phase 4 adds

One additive `DecisionSupportService` composes existing services and exposes six advisory modules
under `/api/v1/decision-support/*`. The Post-Harvest page gained an additive **Decision Advisor**
tab; existing tabs, layout and navigation were preserved.

| Module | Capability | Current behaviour |
| --- | --- | --- |
| A Storage Advisor | Verified storage conditions + farmer records | Tomato verified; other 10 crops pending |
| B Harvesting Advisor | Harvesting guidance | `PENDING_VERIFICATION` for all 11 crops |
| C Quality Decision | Own grade counts + AI limits | Auto-links latest owned analysis; empty state when none |
| D Value Addition | Crop products + verification | Tomato official; ratios/costs unavailable by design |
| E Industry Matching | Verified/demo counts + matches | 0 verified industries; honest empty state |
| F Profit Comparison | Raw vs storage vs value addition | Functional with observed market price + entered costs |

---

## 2. Module detail

### A. Storage Advisor
- Reads the Phase 3 crop-knowledge storage section plus the farmer's own storage records.
- Returns verified numeric parameters only; unverified fields are listed in `pending_fields`.
- Verified temperature/humidity are never falsely flagged as pending.
- `storage_duration_days` remains null for tomato (no verified duration).

### B. Harvesting Advisor
- Reads the crop-knowledge harvesting section.
- No verified harvesting source exists in the repository, so all 11 crops return
  `PENDING_VERIFICATION`. No harvest dates or maturity thresholds are invented.

### C. Quality Decision Support
- Farmer-scoped; cross-farmer access returns 404.
- When `analysis_id` is omitted, the latest owned analysis for the crop is auto-linked.
- Reports A/B/C/reject counts, analysis code, source and advice.
- States that AI grading is an experimental tomato pilot and cannot establish internal quality,
  Brix, firmness, residues or microbial contamination.

### D. Value Addition
- Returns crop-specific products with per-product verification.
- Tomato products are `VERIFIED_OFFICIAL`.
- Conversion ratios, yields and processing costs are unavailable by design.
- Links to the existing Value Addition calculator rather than duplicating it.

### E. Industry Matching
- Reuses the existing `IndustriesService.match`.
- Counts verified and demonstration industries separately; filters active requirements.
- Current live DB: 0 verified industries, 1 `[DEMO]` industry, 0 requirements.

### F. Profit Comparison
- Uses the observed AGMARKNET modal price (same observation date) plus farmer-entered costs.
- Compares raw sale, storage and value addition.
- Separates gross revenue, expenses and estimated net.
- Flags missing inputs; options without inputs become `INSUFFICIENT_DATA`.
- Optional `transport_cost_total` is included in every scenario's expenses.

---

## 3. Defects found and fixed

| # | Defect | Impact | Fix |
| --- | --- | --- | --- |
| 1 | Duplicate `evaluate_scenarios` in `decision_service.py` | Later definition shadowed the first | Consolidated to one definition; regression test added |
| 2 | INR/quintal treated as INR/kg | Gross/net figures 100× too large | Convert `price_per_quintal / 100`; response declares `unit: "INR"` and `price_basis` |
| 3 | `MarketKpiSummary` accessed as a dict | Live 500 error | Use Pydantic attribute access (`kpi.primary.modal_price`) |
| 4 | Verified storage fields listed as pending | Misleading pending list | Pending logic excludes verified fields |
| 5 | Quality analysis not auto-linked | Module C showed empty despite an owned analysis | Backend now auto-links the latest owned analysis for the crop; frontend helper retained |
| 6 | Transport cost omitted | Understated expenses | Added optional `transport_cost_total` to request and all scenarios |
| 7 | Module E imported non-existent `IndustriesService` | Verified matching could never return results | Use `MatchingService`; exclude demo/not_matched; crop-specific counts |
| 8 | Explicit quality analysis not crop-scoped | One crop's analysis could appear under another | Filter explicit id by `crop_id` |
| 9 | Omitted storage/processing cost treated as zero | Overstated net returns | Omitted cost → `INSUFFICIENT_DATA` + `missing_information` |
| 10 | Unknown crop accepted by profit comparison | HTTP 200 with empty data | Validate crop knowledge and return 404 |

Defects 7–10 were found during the final acceptance audit on 2026-11-27 and fixed with regression
coverage. See `reports/ANVAYA_PHASE4_FINAL_ACCEPTANCE_AUDIT.md`.

---

## 4. Files created / modified

### Created
- `backend/app/schemas/decision_support.py`
- `backend/app/services/decision_support_service.py`
- `backend/app/routes/decision_support.py`
- `backend/tests/test_decision_support.py`
- `backend/tests/test_phase4_acceptance_audit.py` (22-test final acceptance suite)
- `reports/ANVAYA_PHASE4_AUDIT.md`
- `reports/ANVAYA_PHASE4_IMPLEMENTATION_REPORT.md`
- `reports/ANVAYA_PHASE4_API.md`
- `reports/ANVAYA_PHASE4_TEST_RESULTS.md`
- `reports/ANVAYA_PHASE4_FINAL_ACCEPTANCE_AUDIT.md`
- `reports/ANVAYA_COMPLETE_PROJECT_REPORT.md`

### Modified
- `backend/app/services/decision_service.py` — duplicate function removed.
- `backend/app/routes/__init__.py`, `backend/app/main.py` — register the new router.
- `backend/tests/test_decision.py` — single-definition regression test.
- `src/services/api.ts` — advisory client functions, including `getLatestQualityAnalysisId` and
  `postProfitComparison`.
- `src/pages/PostHarvestManagementPage.tsx` — additive Decision Advisor tab with six sections.

---

## 5. Database / migrations

**None.** Phase 4 introduces no tables, columns or migrations. All data comes from existing
tables, services and crop-knowledge JSON. Alembic head remains
`0018_market_ingestion_enhancements`.

---

## 6. Verification summary

| Check | Result |
| --- | --- |
| Backend tests | **367 passed** (146 + 154 + 67) |
| Phase 4 module tests | 13 passed |
| Final acceptance tests | **22 passed** |
| Frontend tests | 49 passed |
| TypeScript | 0 errors |
| Production build | success (`npx vite build`, 17.25 s) |
| Live API | documented example exact; missing cost and unknown crop verified |
| Browser | Decision Advisor tab and all six sections verified |

See `reports/ANVAYA_PHASE4_TEST_RESULTS.md` and
`reports/ANVAYA_PHASE4_FINAL_ACCEPTANCE_AUDIT.md` for details.

---

## 7. Protection confirmation

- Phase 1 provenance code was not modified.
- Phase 2 market ingestion/analysis was not modified.
- Tomato AI weights and inference were not modified or retrained.
- AI A/B/C grades are not presented as AGMARK certification.
- UI Stitch layout/navigation preserved; the new tab is additive.
- No duplicate modules or APIs; existing tables/endpoints reused.
- `OGD_API_KEY` remains backend-only; CORS remains an explicit allow-list.

---

## 8. Honest limitations

- Harvesting guidance pending for all 11 crops.
- Only tomato has verified storage research and official value-addition products.
- No verified industries/requirements exist.
- Value-addition conversion ratios/costs unavailable by design.
- No quality analyses exist in the live DB yet.
- Market observations are historical, latest 2026-11-18.
- Market date formats are inconsistent (`17/11/2026` vs `2026-11-18`).
