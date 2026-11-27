# ANVAYA PHASE 4 — TEST AND VERIFICATION RESULTS

**Date:** 2026-11-27
**Status:** Passed. Phase 4 awaits user acceptance; Phase 5 not started.

---

## 1. New Phase 4 tests

`backend/tests/test_decision_support.py` — **13 tests**:

1. `test_storage_advisor_all_crops` — storage advisor responds for all 11 crops.
2. `test_storage_advisor_does_not_flag_verified_temperature_as_pending` — verified
   temperature/humidity are not falsely listed as pending.
3. `test_harvesting_advisor_pending_for_all` — all crops return `PENDING_VERIFICATION`.
4. `test_unknown_crop_404` — unknown crop returns 404.
5. `test_quality_decision_without_analysis` — honest empty state.
6. `test_quality_decision_rejects_others_analysis` — cross-farmer access rejected.
7. `test_value_addition_advisor` — tomato products verified; ratios unavailable.
8. `test_industry_advisor_honest_empty` — 0 verified industries reported honestly.
9. `test_profit_comparison_uses_real_market_and_flags_missing` — real market price + missing-input
   flags.
10. `test_profit_comparison_converts_quintal_to_kg` — INR/quintal → INR/kg regression.
11. `test_profit_comparison_storage_and_value_addition_arithmetic` — gross/expenses/net arithmetic.
12. `test_profit_comparison_validation` — invalid input returns 422.
13. `test_unauthenticated_rejected` — 401 without a token.

`backend/tests/test_decision.py` — **1 regression test**:

- `test_evaluate_scenarios_single_definition` — guards against duplicate function definitions.

---

## 2. Backend full suite

A single full-suite run exceeded the tool's 900-second limit. The suite was therefore run in three
parallel groups; all passed.

| Group | Modules | Result |
| --- | --- | --- |
| 1 | api, auth, b2c, buyer_approval, comparison, contracts, crop_knowledge | **146 passed** |
| 2 | decision, decision_support, deliveries, industries, listings, market_ingestion, offers, **phase4_acceptance_audit** | **154 passed** |
| 3 | post_harvest, procurement, provenance, quality_persistence, settlements, value_addition, vision | **67 passed** |
| **Total** | | **367 passed** |

- 22 backend test modules.
- New final-acceptance suite: `backend/tests/test_phase4_acceptance_audit.py` — **22 passed**.
- Each run uses an isolated temporary SQLite database; the development database is not mutated.

---

## 3. Frontend checks

| Check | Result |
| --- | --- |
| Vitest (8 files) | **49 passed** |
| TypeScript (`tsc`) | **0 errors** |
| Production build (`vite build`) | **success** |

---

## 4. Live API verification (performed 2026-11-27)

| Check | Result |
| --- | --- |
| `GET /api/v1/health` | 200, `database: connected` |
| `POST /api/v1/auth/login` (farmer) | 200 |
| `POST /api/v1/decision-support/profit-comparison/crop_tomato` | 200, correct per-kg math |
| All six advisor GET endpoints | 200 |

### Verified profit-comparison example

Input: 100 kg tomato, Karnataka, storage 300, transport 200, expected future price 40/kg.
Observed: 3,500 INR/quintal at Ramanagara APMC on 2026-11-18.

| Option | Gross | Expenses | Estimated net |
| --- | --- | --- | --- |
| Raw sale | 3,500 | 200 | 3,300 |
| Store and sell | 4,000 | 500 | 3,500 |
| Value addition | — | — | `INSUFFICIENT_DATA` |

Correct conversion: 3,500 ÷ 100 = 35 INR/kg; 35 × 100 kg = 3,500 INR.

---

## 5. Browser verification (performed)

- Logged in as farmer and opened `/post-harvest` → **Decision Advisor** tab.
- Storage Advisor: verified research status, real tomato temperature parameters, pending fields
  listed.
- Harvesting Advisor: `PENDING_VERIFICATION` with explicit "No verified harvesting indicators
  available."
- Quality Decision: no analysis → honest empty message + internal-quality disclaimer.
- Value Addition: tomato products `VERIFIED_OFFICIAL`; ratios unavailable.
- Industry Matching: "No verified industries or procurement requirements are currently available."
- Profit Comparison UI produced raw 6,000 / storage 2,500 / value addition 4,000 for 100 kg with the
  entered costs; no missing fields in that scenario.
- Buyer role correctly received 403 on farmer-only advisory APIs.

---

## 6. Defects found and fixed during acceptance

| Defect | Symptom | Fix | Regression test |
| --- | --- | --- | --- |
| Duplicate `evaluate_scenarios` | Later definition shadowed the first | Consolidated to one definition | `test_evaluate_scenarios_single_definition` |
| INR/quintal vs INR/kg | Figures 100× too large | Convert to INR/kg; declare unit/basis | `test_profit_comparison_converts_quintal_to_kg` |
| `MarketKpiSummary` treated as dict | Live 500 error | Attribute access on Pydantic model | Live API + arithmetic tests |
| Verified storage fields flagged pending | Misleading pending list | Pending logic excludes verified fields | `test_storage_advisor_does_not_flag_verified_temperature_as_pending` |
| Quality analysis not auto-linked | Empty state despite owned analysis | Backend auto-links the latest owned analysis for the crop; frontend helper retained | `test_quality_latest_analysis_is_auto_linked` |
| Transport cost omitted | Understated expenses | Optional `transport_cost_total` in request + all scenarios | Arithmetic test |
| Industry advisor imported non-existent `IndustriesService` | Verified matches could never be returned | Use `MatchingService`; exclude demo/not_matched; crop-specific counts | `test_industry_matching_only_uses_verified_active_non_demo_requirements` |
| Explicit quality analysis not crop-scoped | A tomato analysis could be shown under another crop | Filter explicit id by `crop_id` | `test_quality_rejects_analysis_from_a_different_crop` |
| Omitted storage/processing cost treated as zero | Overstated net returns | Omitted cost → `INSUFFICIENT_DATA` + `missing_information` | `test_profit_comparison_missing_storage_cost_is_not_assumed_zero` |
| Unknown crop accepted by profit comparison | HTTP 200 with empty data | Validate crop knowledge and return 404 | `test_profit_comparison_unknown_crop_404` |

---

## 7. Final acceptance audit (2026-11-27)

A dedicated audit suite (`backend/tests/test_phase4_acceptance_audit.py`, 22 tests) verified every
Phase 4 acceptance criterion:

| Module | Audit result |
| --- | --- |
| Storage | PASS — tomato verified values exact; 10 crops pending; duration null |
| Harvesting | PASS — all 11 pending; no dates, thresholds or methods invented |
| Quality | PASS — no analysis, one, multiple, latest, own, other-farmer, cross-crop, buyer/admin, anonymous |
| Value Addition | PASS — tomato official; other crops pending; ratios/costs null |
| Industry Matching | PASS — verified-only; demo/pending/inactive/expired/onion excluded; empty message explicit |
| Profit Comparison | PASS — documented example exact; missing future/storage/processing inputs reported; 0/negative/invalid rejected; unknown crop 404 |

Live re-verification after the fixes:

- Documented example: raw 3,500 / 200 / 3,300 and storage 4,000 / 500 / 3,500.
- Missing storage cost: `storage.status = INSUFFICIENT_DATA`, `storage_cost_total` listed.
- Unknown crop: HTTP 404.
- Industry advisor: 0 verified, 1 demo, 0 requirements, 0 matches, explicit message.

Full details: `reports/ANVAYA_PHASE4_FINAL_ACCEPTANCE_AUDIT.md`.

---

## 8. Known limitations

- Harvesting guidance is `PENDING_VERIFICATION` for all 11 crops.
- Only tomato has verified storage research and official value-addition products.
- No verified industries exist; matching remains empty until real verified data is added.
- Value-addition conversion ratios and costs remain unavailable by design.
- Live DB has 0 quality analyses, so Module C shows its empty state until one is created.
- Market observations are historical, latest 2026-11-18.
