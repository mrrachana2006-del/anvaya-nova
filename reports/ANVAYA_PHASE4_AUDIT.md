# ANVAYA PHASE 4 — STEP 1 AUDIT REPORT

**Project:** ANVAYA NOVA — Bio-Quality AI Core
**Date:** 2026-11-19
**Scope:** Audit only. No code was modified in this step.

## 1. Architecture inspected
- Backend: 22 route modules, 24 services, 21 schemas, FastAPI + SQLAlchemy + Alembic (head: 0018).
- Frontend: React + TypeScript + Vite, 21 page components, shared `components/ui` + `components/common`,
  central `services/api.ts` / `lib/apiClient.ts`.
- Database: 36 tables, 4,344 real AGMARKNET market records, 11 crops, 2 listings, 1 demonstration
  industry (unverified, 0 requirements), 0 retail references, 0 verified industries.
- Crop knowledge: 11 JSON records in `backend/app/data/crop_knowledge/`, exposed via
  `GET /api/v1/crops/knowledge/{crop_id}` and `/coverage`.
- Phase 1 provenance framework and Phase 2 market/KPI APIs are in place.

## 2. Existing Post-Harvest Management page
- File: `src/pages/PostHarvestManagementPage.tsx` (~1,650 lines).
- Tabs: `storage`, `shelf-life`, `handling`, `value-addition`, `loss-reduction`, `action-plan`.
- Existing backend calls: storage-index, storage records + inspections, storage-decision,
  action-plan, tomato protocol/chilling injury, value-addition index/pathways, crop knowledge.
- Already displays a read-only "Verified crop knowledge" card (Phase 3) with per-section statuses.
- Storage records and inspections are DB-backed (`farmer_storage_records`, `storage_inspections`).

## 3. Existing APIs relevant to Phase 4
| Area | Endpoint | Status |
| --- | --- | --- |
| Crop knowledge | `/crops/knowledge/{crop_id}`, `/coverage` | Complete (Phase 3) |
| Storage | `/post-harvest/{crop}/storage-index`, `/storage-records`, `/storage-decision`, `/action-plan` | Complete |
| Quality | `/quality/analyses`, `/{id}`, `/{id}/report.pdf` | Complete; AI grade counts available |
| Value addition | `/value-addition/{crop}/index`, `/calculate` | Complete |
| Market | `/market/kpi-summary`, `/comparison`, `/trend-window`, `/prices` | Complete |
| Decision | `/decision/evaluate`, `/decision/integrated` | Exists, not wired into Post-Harvest page |
| Industry | `/industries`, `/industries/match` | Complete but no verified industries to match |

## 4. Module-by-module gap analysis

### Module A — Intelligent Storage Advisor
**Exists:** Phase 3 `storage` knowledge section, Phase E storage-index, storage records, storage-decision.
**Incomplete:** No unified advisor that combines verified conditions, current farmer observations,
inspection history and risk warnings. Tomato has verified numeric parameters; other 10 crops are
PENDING_VERIFICATION with empty numeric fields.
**Needs implementation:** An additive advisory service/endpoint that returns only evidence-backed
conditions, flags pending fields, and never guesses shelf life.

### Module B — Harvesting Advisor
**Exists:** `harvesting` section in all 11 knowledge records.
**Incomplete:** For every crop, `maturity_indicators`, `methods`, `precautions`, `initial_handling`
are empty and status PENDING_VERIFICATION. There is no harvesting endpoint or UI section.
**Needs implementation:** Honest advisor that renders available (currently none) guidance and an
explicit pending state; must not invent harvest dates or methods.

### Module C — Quality-Based Decision Support
**Exists:** Quality analyses API returns grade counts (A/B/C/reject), freshness, source (`ai_tomato`
vs `manual_declared`), model id/version. Tomato AI pipeline untouched.
**Incomplete:** `decision_service.py` does not use stored quality analyses. Post-Harvest page does not
read them. No explicit statement that RGB cannot reveal internal quality/Brix/firmness/residues.
**Needs implementation:** Read-only linkage from a selected listing/analysis to post-harvest advice,
with grade-source labels and external-vs-internal quality disclaimer.

### Module D — Value Addition
**Exists:** Value-addition catalogue (qualitative, pending except tomato FSSAI), processing calculator,
crop knowledge `value_addition` section.
**Incomplete:** Post-Harvest page's value-addition tab currently shows only tomato FSSAI pathways;
it does not show the crop knowledge product list with per-product verification, nor link to the
calculator for a selected product.
**Needs implementation:** Product list from knowledge base + verified-only processing details +
link to existing calculator; conversion ratios/costs remain PENDING_VERIFICATION.

### Module E — Industry and Buyer Matching
**Exists:** `IndustriesService.match()` and directory/profile APIs, demo industry labelled.
**Incomplete:** 0 verified industries and 0 requirements exist, so matching always returns no results.
No unified "food processing industry" view combining name, location, products, source, status.
**Needs implementation:** Honest directory/advisor that distinguishes VERIFIED businesses from
DEMONSTRATION/unverified leads and shows a real empty state when none exist. No invented records.

### Module F — Profit Comparison
**Exists:** `/decision/integrated` (5 options), `/market/kpi-summary` (single-date genuine prices),
`/post-harvest/storage-decision`, `/value-addition/calculate`.
**Incomplete:** Not integrated into Post-Harvest page; no single view comparing raw sale vs storage
vs value addition using actual market observations plus farmer-entered costs; no gross-vs-net
distinction surfaced in that page.
**Needs implementation:** Additive comparison endpoint/UI reusing existing calculators and market
KPI data; clearly label ESTIMATE and separate gross revenue from net return.

## 5. Reusable components
- Backend: `compute_return`, `MarketService.get_kpi_summary`, `CropKnowledgeService`,
  `ProvenanceService`, `PostHarvestService`, `IndustriesService.match`, `ValueAdditionService.calculate`.
- Frontend: `ProvenanceInfo`, `SectionCard`, `Notice`, `EmptyState`, `StatCard`, `api` client.

## 6. Defects / observations (not fixed in audit)
- `backend/app/services/decision_service.py` defines `evaluate_scenarios` twice (line ~15 and ~378);
  the later duplicate shadows the first. Should be cleaned in implementation.
- FarmerDashboard still contains labelled SIMULATED_DATA figures (previous audit finding).
- No verified industries/requirements exist, so any "matching opportunities" claim would be false.

## 7. Recommended implementation order (additive only)
1. Add a single Phase 4 advisory service that composes crop knowledge + storage records + quality
   analysis + market KPI + value addition + industry status.
2. Add one route group `/api/v1/decision-support/*` (new prefix, no changes to Phase 1/2 routes).
3. Extend Post-Harvest page with new read-only sections; keep existing tabs and layout.
4. Add tests for pending states, verified-only values, unknown crops and missing market data.
5. Document; do not mark ACCEPTED without browser verification.

## 8. Readiness
Audit complete. No implementation performed in this step, as instructed.
PY