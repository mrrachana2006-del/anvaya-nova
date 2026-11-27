# PHASE E — CROP-SPECIFIC POST-HARVEST MANAGEMENT: GAP ANALYSIS

**Project:** ANVAYA NOVA
**Date:** 2026-11-18

## 1. Existing implementation (verified)

- Backend: `backend/app/routes/post_harvest.py` (3 endpoints), `backend/app/services/post_harvest_service.py`.
- Only `crop_tomato` has a verified protocol file (`data/reference/post_harvest/tomato_handling_and_storage.json`).
- `get_protocol_for_crop` returns `None` for all other 10 crops.
- `generate_farmer_action_plan` is tomato-specific (storage directives, loss checkpoints reference tomato).
- Frontend: `src/pages/PostHarvestManagementPage.tsx` is a real, large page; for non-tomato crops it
  shows "Please switch to Tomato to explore verified … protocols" (honest empty state).
- Frontend service `src/services/api.ts` exposes `getPostHarvestProtocol`, `getChillingInjuryDetails`,
  `generateFarmerActionPlan`.

## 2. Gaps against the roadmap

| # | Requirement | Current state | Gap |
|---|---|---|---|
| 1 | All 11 crops represented | Only tomato | 10 crops missing |
| 2 | Crop-specific post-harvest info (harvest maturity, handling, sorting, cleaning, drying/curing, pre-cooling, packaging, temp, RH, ventilation, duration, precautions, transport, defects, loss prevention, storage facilities, processing for lower grade) | Tomato only | Missing for 10 crops |
| 3 | Crop-specific storage recommendation engine (crop, variety, type, grade, freshness, harvest date, quantity, facility, environment, selling date, channel) | Tomato action plan only | Not generalised; no engine for other crops |
| 4 | Storage decision calculator (sell now vs store vs process) | None | No endpoint, no UI |
| 5 | Source recording per recommendation | Tomato has source | Others none |
| 6 | No shelf-life guarantees | Tomato disclaimer present | Must extend |
| 7 | Print/download report | Partial (page has printer icon) | Not fully wired |

## 3. Honesty constraints

- Temperature, humidity, storage duration and shelf-life figures are **verified only for tomato**.
  For the other 10 crops, no numeric storage conditions will be invented; they will be marked
  `PENDING_VERIFICATION` and the page will direct the user to ICAR/KVK/government sources.
- The storage decision calculator uses only user-entered or explicitly sourced values and labels
  results ESTIMATE / scenario.
- No future market price prediction; if the farmer enters an expected future price it is
  labelled USER_ENTERED.

## 4. Implementation plan (Phase E)

1. Data: create `data/reference/post_harvest/crop_<crop>.json` for all 11 crops with qualitative
   guidance and honest pending states (tomato retains its verified protocol file unchanged).
2. Schema: add `CropStorageIndexResponse` and `StorageDecisionRequest/Response`.
3. Service: generalise `PostHarvestService` with `get_crop_storage_index(crop_id)` and
   `calculate_storage_decision(...)`.
4. Route: add `GET /api/v1/post-harvest/{crop_id}/storage-index` and
   `POST /api/v1/post-harvest/storage-decision`.
5. Frontend: extend `PostHarvestManagementPage` to show the pending state + qualitative guidance
   for non-tomato crops, and add a storage decision calculator.
6. Tests: backend (11 crops present, pending states, calculator arithmetic/guards, auth) + frontend.
7. Reports: PHASE_E_*.

## 5. Out of scope
- Verified storage parameters for the 10 non-tomato crops (requires sourcing; pending).
- Real shelf-life guarantees.
- Phase F integrated decision support.
PY