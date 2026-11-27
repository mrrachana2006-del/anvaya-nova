# PHASE D — VALUE ADDITION AND PROCESSING INTELLIGENCE: GAP ANALYSIS

**Project:** ANVAYA NOVA — Bio-Quality AI Core
**Date:** 2026-11-18
**Phase definition:** per the full implementation roadmap (Phase D = crop-wise value addition and
processing intelligence). Note: earlier internal documents used "Phase D" for the B2B-vs-B2C
comparison calculator; that work is retained as reusable infrastructure (`ComparisonService`,
`POST /api/v1/b2c/comparison`) and will feed Phase F. It is not a standalone phase under this
roadmap.

---

## 1. Existing implementation (verified)

### Backend
- `backend/app/routes/value_addition.py` — 3 GET endpoints, all tomato-only:
  - `GET /api/v1/value-addition/{crop_id}` (index)
  - `GET /api/v1/value-addition/{crop_id}/all`
  - `GET /api/v1/value-addition/{crop_id}/{pathway_id}`
- `backend/app/services/value_addition_service.py` — loads JSON from `data/reference/value_addition/`;
  returns `None` for any crop except `crop_tomato`.
- `backend/app/schemas/value_addition.py` — FSSAI-focused schemas (TSS, moisture, additives, break
  method, thermal treatment, raw-material suitability).
- Data files: `data/reference/value_addition/value_addition_index.json` + 4 tomato pathway JSONs
  (puree, paste, ketchup, dried). Only tomato has verified FSSAI standards.

### Frontend
- `src/pages/planned/index.tsx` exports `ValueAdditionPage` as a `PlannedModulePage` placeholder.
- Route `/value-addition` is registered and guarded only by auth (not farmer-only); nav item
  "Processing ideas" exists under "Store & add value".
- `src/services/apiClient` exposes `getValueAdditionIndex`, `getAllValueAdditionPathways`,
  `getValueAdditionPathway` (used by `PostHarvestManagementPage`).

### Database
- No value-addition tables. The module is reference-data driven (JSON), which is appropriate:
  no farmer-specific persistence is required beyond the existing listing.

## 2. Gaps against the roadmap

| # | Roadmap requirement | Current state | Gap |
|---|---|---|---|
| 1 | All 11 registered crops represented | Only tomato | 10 crops missing |
| 2 | Crop-specific product catalogue | Tomato only | Missing for 10 crops |
| 3 | Product info: crop, name, category, method, raw material, grade/freshness, equipment, stages, labour, water/energy, conversion ratio, by-products, packaging, storage, buyer categories, market opportunities, source/verification | Tomato pathways have FSSAI standards + technical processing params + raw-material suitability | No structured product card for any crop; no buyer categories; no conversion ratio anywhere |
| 4 | Processing calculator (interactive) | None | No endpoint, no UI, no formula |
| 5 | B2B/B2C product channels | None | Not represented |
| 6 | Industry connection (reuse Phase B) | None on this page | No link from value-addition to industries |
| 7 | Frontend Value Addition page (replace placeholder) | Placeholder only | Must be replaced with a real page |
| 8 | Source and verification status on every item | Tomato has provenance/verification | Other crops have nothing |
| 9 | No fabricated conversion ratios/costs | — | Must enforce user-entered assumptions + ESTIMATE label |

## 3. Honesty constraints for this phase

- Conversion ratios, processing costs, labour, energy, yields and machinery prices are **not**
  verified for any crop in the repository. They must be user-entered assumptions labelled ESTIMATE.
- FSSAI standards exist only for tomato (verified). Other crops will be represented with product
  names and qualitative processing descriptions, with numeric/standard fields marked
  `PENDING_VERIFICATION` — never invented.
- Product names for the 11 crops are taken from the roadmap's suggested catalogue (common
  agricultural products), not from a verified database; each entry carries
  `verification_status = PENDING_VERIFICATION` for anything not backed by a source file.
- No company names, contact details or demand figures will be invented for buyer categories;
  only generic categories (e.g. "flour mills", "food manufacturers") are shown, matching the
  roadmap's allowed B2B/B2C channel lists.

## 4. Implementation plan (Phase D)

1. **Data**: create `data/reference/value_addition/<crop>.json` index files for all 11 crops.
   Each index lists products with: `product_id`, `product_name`, `product_category`,
   `processing_method_summary`, `required_raw_material_grade`, `required_freshness`,
   `equipment`, `processing_stages`, `by_products`, `packaging_options`, `storage_requirements`,
   `b2b_buyer_categories`, `b2c_channels`, `conversion_ratio_status` (verified/pending/user-entered),
   `source_name`, `source_url`, `provenance_type`, `verification_status`, `collected_at`.
   Tomato retains its existing verified FSSAI pathway files; other crops are qualitative.
2. **Schema**: extend `ValueAdditionIndexResponse` usage / add a `ValueAdditionProductCard` schema
   and a `ProcessingCalculationRequest/Response` schema.
3. **Service**: generalise `ValueAdditionService` to load any crop's index; add
   `calculate_processing(...)` implementing the transparent formula with guards.
4. **Route**: add `POST /api/v1/value-addition/calculate` (farmer + anonymous? farmer-only to keep
   auth consistent) and keep existing GETs.
5. **Frontend**: replace the placeholder `ValueAdditionPage` with a real page: crop selector,
   product cards, B2B/B2C channels, industry-match link, processing calculator, assumptions.
6. **Industry connection**: link to `/industry-connect?crop=...` (or navigate) reusing Phase B.
7. **Tests**: backend unit+API tests for all 11 crops (index present, no fabricated numbers),
   calculator arithmetic/guards, auth; frontend tests; tsc/vitest/build.

## 5. Out of scope for Phase D (handled later)

- Verified FSSAI standards for the 10 non-tomato crops (requires sourcing; marked pending).
- Verified conversion ratios (user-entered only).
- Consumer marketplace / ordering (not part of this phase).
- Phase E storage and Phase F integrated decision support.

## 6. Risks

| Risk | Mitigation |
|---|---|
| Product list mistaken for verified capability | Every entry carries `verification_status` and the page shows a "data status" badge |
| Calculator results treated as profit guarantees | Labelled ESTIMATE, assumptions echoed, disclaimer on every response |
| Scope creep into Phase E/F | No storage calculator or cross-option comparison here |
| 11-crop data volume | Qualitative entries only; numbers are never invented |
