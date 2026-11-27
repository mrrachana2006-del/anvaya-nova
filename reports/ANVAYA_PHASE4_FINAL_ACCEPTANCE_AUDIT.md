# ANVAYA NOVA — PHASE 4 FINAL ACCEPTANCE AUDIT

**Project:** ANVAYA NOVA — Bio-Quality AI Platform
**Scope:** Phase 4 — Six-Module Decision Advisor
**Audit date:** 2026-11-27
**Auditor role:** Independent verification against the acceptance criteria
**Phase 5 status:** Not started

---

## 1. Verdict

**PASS — recommended for acceptance.**

All six modules behave honestly and consistently with the project's provenance rules. Four
implementation defects were found during the audit and fixed with regression coverage:

1. Module E imported a non-existent `IndustriesService`, so verified matching could never return a
   result.
2. Module C did not auto-link the latest analysis and did not scope an explicit analysis to the
   requested crop.
3. Module F silently treated omitted storage and processing costs as zero, which could overstate net
   returns.
4. Module F accepted an unknown crop and returned HTTP 200 with an insufficient-data payload instead
   of rejecting the request.

After the fixes, the full backend suite passes **367 tests** (including **22 new acceptance tests**),
the frontend passes **49 tests**, TypeScript reports **0 errors**, and the production bundle builds
successfully.

| Module | Result | Notes |
| --- | --- | --- |
| A. Storage Advisor | PASS | Tomato verified values correct; 10 crops pending; no invented numbers |
| B. Harvesting Advisor | PASS | All 11 crops honestly pending; no dates/thresholds invented |
| C. Quality Decision | PASS | Latest auto-link, crop scoping, cross-farmer isolation, role guards |
| D. Value Addition | PASS | Tomato verified; other crops pending; ratios/costs unavailable |
| E. Industry Matching | PASS | Verified-only matching; demo/pending/inactive/expired excluded |
| F. Profit Comparison | PASS | Documented example exact; missing inputs reported, not assumed |

---

## 2. Method

- Inspected the Phase 4 service, routes, schemas, crop-knowledge JSON and frontend advisor code.
- Ran the pre-existing Phase 4 tests (18 passed before changes).
- Added `backend/tests/test_phase4_acceptance_audit.py` with 22 acceptance tests covering every
  criterion below.
- Ran the audit file alone, then the full backend suite in three groups.
- Restarted the live backend and re-verified the critical paths over HTTP.
- Ran frontend tests, TypeScript checking and the production build.
- Confirmed Alembic head remains `0018_market_ingestion_enhancements`; no migration was added.

---

## 3. Module A — Storage Advisor

**Endpoint:** `GET /api/v1/decision-support/storage/{crop_id}`

### Results

| Check | Result | Evidence |
| --- | --- | --- |
| All 11 crops respond | PASS | `test_storage_other_crops_pending_without_numeric_recommendations` |
| Tomato temperature values correct | PASS | Returns 13.0, 12.5, 11.0 and 21.0 °C with maturity conditions |
| Tomato humidity correct | PASS | `relative_humidity_percent = 90.0` |
| Tomato storage duration unavailable | PASS | `storage_duration_days = null`; listed in `pending_fields` |
| Other 10 crops pending | PASS | `verification_status = PENDING_VERIFICATION` |
| Verified fields not marked pending | PASS | `temperature_c` and `relative_humidity_pct` absent from `pending_fields` |
| No unsupported numeric recommendations | PASS | Non-tomato crops return empty `temperature_parameters`, null humidity and null duration |

Tomato's verified parameters retain their source citations and risks. The advisor does not invent a
shelf life; duration remains explicitly unavailable.

---

## 4. Module B — Harvesting Advisor

**Endpoint:** `GET /api/v1/decision-support/harvesting/{crop_id}`

### Results

| Check | Result | Evidence |
| --- | --- | --- |
| Correct crop mapping | PASS | All 11 responses return the requested `crop_id` and a non-empty `crop_name` |
| Pending status honest | PASS | All 11 return `PENDING_VERIFICATION` |
| No fabricated harvest dates | PASS | No date fields are produced |
| No fabricated maturity thresholds | PASS | `maturity_indicators = []` for all crops |
| No fabricated methods/precautions | PASS | `methods`, `precautions`, `initial_handling` all empty |
| Source information when available | PASS (none available) | `sources = []` because no verified harvesting source exists in the repository |

The response explicitly lists `maturity_indicators`, `methods`, `precautions` and
`initial_handling` as pending. No guidance is invented.

---

## 5. Module C — Quality Decision

**Endpoint:** `GET /api/v1/decision-support/quality/{crop_id}?analysis_id=...`

### Scenario matrix

| Scenario | Result | Behaviour |
| --- | --- | --- |
| Farmer with no analyses | PASS | Returns `analysis_id = null`, empty counts, "No grade available" |
| Farmer with one analysis | PASS | Returns exact A/B/C/reject counts and analysis code |
| Farmer with multiple analyses | PASS | Latest by `created_at` then `id` is selected |
| Farmer requesting own latest | PASS | Omit `analysis_id`; latest owned analysis for the crop is auto-linked |
| Farmer requesting own explicit analysis | PASS | Validated for ownership **and** crop |
| Farmer accessing another farmer's analysis | PASS | HTTP 404; no counts leak |
| Farmer using a tomato analysis for wheat | PASS | HTTP 404 after crop scoping fix |
| Buyer access | PASS | HTTP 403 |
| Admin access | PASS | HTTP 403 |
| Anonymous access | PASS | HTTP 401/403 |

### Disclaimer preservation

- AI source label remains "Experimental AI grade (tomato pilot)".
- Advice includes "Experimental computer-vision grade — not AGMARK certification."
- `internal_quality_note` states that RGB images cannot determine internal defects, Brix, firmness,
  chemical residues, microbial contamination or food safety.

No AI model, weight or inference code was touched.

---

## 6. Module D — Value Addition

**Endpoint:** `GET /api/v1/decision-support/value-addition/{crop_id}`

### Results

| Check | Result | Evidence |
| --- | --- | --- |
| All 11 crops respond | PASS | Loop over all crop IDs |
| Tomato verification retained | PASS | Section `VERIFIED_OFFICIAL`; all 5 products `VERIFIED_OFFICIAL` |
| Tomato products correct | PASS | Puree, Paste, Ketchup, Powder, Dehydrated tomato |
| Other crops do not claim verification | PASS | All 10 return `PENDING_VERIFICATION`; every product pending |
| Conversion ratios unavailable | PASS | Every tomato and non-tomato product returns `conversion_ratio = null` |
| Processing costs not fabricated | PASS | Every product returns `processing_cost = null` |
| Pending fields explicit | PASS | `conversion_ratio`, `processing_cost`, `processing_steps`, `equipment` listed |
| Calculator distinction | PASS | Existing calculator is titled "Processing calculator (ESTIMATE)", uses user-entered inputs, and displays assumptions/disclaimer; product cards show `verification_status` and `provenance_type` |
| No profitability claim without inputs | PASS | Calculator requires user-supplied ratio, costs and selling price; advisor itself computes no profit |

No yield, conversion ratio or cost was invented.

---

## 7. Module E — Industry Matching

**Endpoint:** `GET /api/v1/decision-support/industries/{crop_id}`

### Defect found and fixed

The advisor attempted to import `IndustriesService`, which does not exist (the implementation class
is `MatchingService`). The broad `except` swallowed the failure, so verified matching could never
return a result. Fixed by importing `MatchingService` and by tightening the matching flow.

Additional corrections:

- `verified_industry_count` now counts only **active, verified, non-demonstration** facilities.
- `active_requirements_count` is now **crop-specific**; an onion requirement no longer inflates the
  tomato count.
- Demonstration records are excluded even if a database row is incorrectly marked verified.
- `not_matched` results are excluded from the opportunity list.
- Empty states now distinguish "no verified industries", "no active requirements for this crop",
  "none match", and "matching unavailable".

### Acceptance evidence

A test fixture created all of the following at once:

| Record | State | Expected | Result |
| --- | --- | --- | --- |
| Verified active industry with tomato requirement | verified / user_registered / active | Included | PASS |
| Verified active industry with expired tomato requirement | valid_to in the past | Excluded | PASS |
| Demonstration industry marked verified with tomato requirement | demonstration / verified | Excluded | PASS |
| Pending industry with tomato requirement | pending | Excluded | PASS |
| Inactive verified industry with tomato requirement | verified / inactive | Excluded | PASS |
| Verified industry with onion requirement | active / crop_onion | Not counted for tomato | PASS |
| Crop with no verified requirement (ginger) | — | Empty matches + explicit message | PASS |

- All returned matches have `verification = "verified"` and `data_origin != "demonstration"`.
- Match status is `matched` or `partial`; incompatible `not_matched` results are not presented as
  opportunities.
- The disclaimer states "A match is not a purchase."

**Live database:** 0 verified industries, 1 `[DEMO]` industry, 0 requirements → explicit message
"No verified industries or procurement requirements are currently available."

No procurement opportunity is invented.

---

## 8. Module F — Profit Comparison

**Endpoint:** `POST /api/v1/decision-support/profit-comparison/{crop_id}`

### A. Documented 100 kg tomato example — PASS

Observed modal price 3,500 INR/quintal → 35 INR/kg. Storage cost 300, transport 200, future price
40/kg.

| Measure | Expected | Actual | Result |
| --- | --- | --- | --- |
| Raw gross | 3,500 | 3,500 | PASS |
| Raw expenses | 200 | 200 | PASS |
| Raw net | 3,300 | 3,300 | PASS |
| Storage gross | 4,000 | 4,000 | PASS |
| Storage expenses | 500 | 500 | PASS |
| Storage net | 3,500 | 3,500 | PASS |

The response declares `unit = "INR"`, explains the quintal-to-kg conversion, and includes market
context (Ramanagara APMC, Bengaluru South, Karnataka, Agmarknet/OGD India).

### B. Missing future price — PASS

Storage option returns `INSUFFICIENT_DATA`; `expected_future_price_per_kg` is listed in
`missing_information`. Raw sale remains estimated.

### C. Missing storage cost — PASS after fix

Previously an omitted storage cost was treated as zero, overstating the storage net. Now:

- `storage.status = "INSUFFICIENT_DATA"`
- `storage_cost_total` is listed in `missing_information`

An explicit `0` is still accepted as a farmer-declared zero cost.

### D. Invalid and zero quantity — PASS

`quantity_kg = 0`, `-1`, `-100.5` all return HTTP 422.

### E. Negative and out-of-range inputs — PASS

Negative storage, transport, processing, future price, conversion ratio and VA selling price all
return HTTP 422. Conversion ratio `0` and `11` also return 422.

### Additional checks

| Check | Result |
| --- | --- |
| Missing processing cost is not assumed zero | PASS — VA becomes `INSUFFICIENT_DATA` |
| Unknown crop returns 404 | PASS after fix |
| Missing market observation | PASS — raw sale `INSUFFICIENT_DATA`; `current_verified_mandi_price` listed |
| Missing transport | PASS — flagged in `missing_information` |
| Buyer/admin access | PASS — HTTP 403 |
| Anonymous access | PASS — HTTP 401/403 |
| Gross, expenses and net separated | PASS |
| No guaranteed-profit wording | PASS — disclaimer states net is not guaranteed profit |

### Live HTTP verification (2026-11-27)

- Documented example returned raw 3,500 / 200 / 3,300 and storage 4,000 / 500 / 3,500.
- Missing storage cost returned `storage.status = INSUFFICIENT_DATA` and listed
  `storage_cost_total`.
- Unknown crop returned HTTP 404.
- Industry advisor returned 0 verified, 1 demo, 0 requirements, 0 matches with an explicit message.

---

## 9. Defects found and fixed

| # | Module | Defect | Fix | Regression coverage |
| --- | --- | --- | --- | --- |
| 1 | E | Non-existent `IndustriesService` import swallowed by broad `except`; verified matches always empty | Import and use `MatchingService`; exclude demo/not_matched; crop-specific counts | `test_industry_matching_only_uses_verified_active_non_demo_requirements` |
| 2 | C | Latest analysis not auto-linked; explicit analysis not crop-scoped | Auto-link latest owned analysis for the crop; filter explicit id by `crop_id` | `test_quality_latest_analysis_is_auto_linked`, `test_quality_rejects_analysis_from_a_different_crop` |
| 3 | F | Omitted storage/processing cost silently treated as zero | Omitted cost → `INSUFFICIENT_DATA` + `missing_information`; explicit 0 remains valid | `test_profit_comparison_missing_storage_cost_is_not_assumed_zero`, `..._missing_processing_cost...` |
| 4 | F | Unknown crop returned HTTP 200 with insufficient data | Validate crop knowledge and return 404 | `test_profit_comparison_unknown_crop_404` |

No unrelated modules, AI weights, Phase 1 provenance or Phase 2 ingestion/KPI logic were changed.

---

## 10. Regression results

### Backend

| Group | Modules | Result |
| --- | --- | --- |
| 1 | api, auth, b2c, buyer_approval, comparison, contracts, crop_knowledge | **146 passed** |
| 2 | decision, decision_support, deliveries, industries, listings, market_ingestion, offers, **phase4_acceptance_audit** | **154 passed** |
| 3 | post_harvest, procurement, provenance, quality_persistence, settlements, value_addition, vision | **67 passed** |
| **Total** | | **367 passed** |

- New acceptance file: `backend/tests/test_phase4_acceptance_audit.py` — **22 passed**.
- Pre-existing Phase 4 tests remain green (18 passed in the focused run).

### Frontend

| Check | Result |
| --- | --- |
| Vitest (8 files) | **49 passed** |
| `npx tsc --noEmit` | **0 errors** |
| `npx vite build` | **success** (17.25 s) |

### Database

- Alembic head remains `0018_market_ingestion_enhancements`.
- No migration, table or column was added by this audit.
- Live DB remains 4,344 market records, 11 crops, 1 demo industry, 0 verified industries,
  0 quality analyses.

---

## 11. Residual limitations (data, not code)

1. Harvesting guidance remains pending for all 11 crops because no verified source exists.
2. Only tomato has verified storage research and official value-addition products.
3. Value-addition conversion ratios, yields and processing costs remain unavailable by design.
4. No verified industries or requirements exist in the live database, so Module E correctly shows an
   empty state.
5. The live database has 0 quality analyses, so Module C shows its empty state until one is created.
6. AGMARKNET observations are historical (latest 2026-11-18), never real-time.
7. Market date formats remain inconsistent (`17/11/2026` vs `2026-11-18`).
8. The profit-comparison UI sends explicit `0` for blank storage/processing cost fields; the API
   distinguishes an omitted value from an explicit zero, but the UI could make this clearer.

These are data-availability and UX observations, not Phase 4 functional failures.

---

## 12. Files changed during the audit

| File | Change |
| --- | --- |
| `backend/app/services/decision_support_service.py` | Fixed Module E matching; quality latest/crop scoping; missing-cost handling; unknown-crop validation |
| `backend/app/routes/decision_support.py` | Optional storage/processing cost fields; 404 for unknown crop |
| `backend/tests/test_phase4_acceptance_audit.py` | New 22-test acceptance suite |
| `reports/ANVAYA_PHASE4_FINAL_ACCEPTANCE_AUDIT.md` | This report |
| `reports/ANVAYA_PHASE4_API.md` | Updated missing-cost semantics |
| `reports/ANVAYA_PHASE4_TEST_RESULTS.md` | Updated totals and audit results |
| `reports/ANVAYA_PHASE4_IMPLEMENTATION_REPORT.md` | Updated defect register |
| `reports/ANVAYA_COMPLETE_PROJECT_REPORT.md` | Updated test totals and audit findings |

---

## 13. Acceptance statement

Phase 4 — Six-Module Decision Advisor meets the acceptance criteria:

- verified data is returned where it exists;
- pending fields are explicit where it does not;
- cross-farmer and role boundaries hold;
- demonstration records never become verified buyers;
- profit comparisons use observed prices correctly and never assume missing costs;
- no fabricated agricultural, financial or industry data is produced.

**Recommendation: ACCEPT Phase 4.** Phase 5 has not been started and requires separate approval.
