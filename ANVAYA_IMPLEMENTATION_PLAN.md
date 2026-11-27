# ANVAYA IMPLEMENTATION PLAN

**Project:** ANVAYA NOVA — Bio-Quality AI Core
**Date:** 2026-11-17
**Based on:** ANVAYA_FULL_FEATURE_GAP_ANALYSIS.md

---

## Guiding principles
- Preserve all existing Stitch UI; additive changes only.
- No AI model weight changes.
- No fabricated data; distinguish REAL_DATA / VERIFIED_REFERENCE / ESTIMATE / DEMONSTRATION / PENDING_VERIFICATION.
- Each phase: audit → implement → test → report before next phase.
- Backend + DB + validation + permissions + tests must all work; UI alone is not complete.

---

## Phase A — Market Intelligence Completion (Phase 2 of requirements)
**Goal:** Complete market data features without fabricating prices.

Tasks:
1. Add price-alerts backend (table `market_price_alerts`, routes, service) — additive migration.
2. Add grade-wise price estimation endpoint (uses verified mandi records + grade adjustment factors from reference data; marked ESTIMATE).
3. Add historical trend endpoint (aggregates market_records by date; returns empty state when <2 days).
4. Add retry/timeout robustness to ingest script (already 120s; add retry with backoff).
5. Frontend: wire market page to consume real records for trajectory when ≥2 days available; show honest empty state otherwise.
6. Add tests.

**Deliverables:** migration, service, routes, schemas, frontend wiring, tests.

## Phase B — B2B Industry Discovery & Matching (Phase 3)
**Goal:** Real industry directory with verification and matching.

Tasks:
1. Audit `industries`/`industry_requirements` tables; add missing columns (pickup, processing purpose, verification status, source, last_updated) via additive migration.
2. Create industry CRUD routes (admin: register/verify/update/deactivate; public: list/filter).
3. Create matching service (crop/quality/qty/freshness/location/price/processing/pickup scoring with explanation).
4. Frontend: IndustryConnectPage wired to backend (list, filter, match results, contact where verified).
5. Admin industry management UI.
6. Tests (validation, authorization, matching logic, data isolation).

## Phase C — B2C Direct Selling (Phase 4)
**Goal:** Dedicated B2C workflow.

Tasks:
1. Add retail price reference table (verified prices with source/date) — additive migration.
2. B2C catalogue endpoints (produce + quality + retail price + channels).
3. Cost/expense inputs (transport, packaging, marketing) stored per listing.
4. Revenue/net return calculation (ESTIMATE, with assumptions).
5. Frontend: B2C selling page wired to backend.
6. Tests.

## Phase D — B2B vs B2C Comparison (Phase 5)
**Goal:** Comparison calculator.

Tasks:
1. Comparison endpoint (inputs: crop, qty, grade, location, B2B price, B2C price, costs; outputs: gross revenue, expenses, net return, cost/kg, break-even, difference).
2. Frontend: comparison form + results with assumptions display.
3. Tests (calculation accuracy, missing inputs).

## Phase E — Multi-Crop Value Addition (Phase 6)
**Goal:** Value-addition for all 11 crops (currently tomato only).

Tasks:
1. Expand `value_added_products` reference data for all 11 crops (verified sources only; unverified = PENDING_VERIFICATION).
2. Admin management endpoints for value-added products.
3. Cost/revenue calculations with source attribution.
4. Frontend: ValueAdditionPage wired to backend, crop/product filters.
5. Tests.

## Phase F — Post-Harvest for All Crops (Phase 7)
**Goal:** Crop-specific post-harvest for all 11 crops.

Tasks:
1. Expand `post_harvest_protocols` for all 11 crops (verified references).
2. Source attribution + general vs crop-specific distinction.
3. Frontend wiring (already partially done for tomato).
4. Tests.

## Phase G — Decision Support Integration (Phase 8)
**Goal:** Integrate market/B2B/B2C/value-addition/post-harvest into decision support.

Tasks:
1. Extend decision service to accept optional B2B/B2C/value-addition/post-harvest inputs.
2. Do not recommend when required inputs missing.
3. Show assumptions, sources, calculation details.
4. Frontend: extended decision support page.
5. Tests.

## Phase H — Frontend Integration & Settlements Wiring (Phase 9)
**Goal:** Wire remaining backend features to frontend.

Tasks:
1. Wire SettlementSlipPage to real settlement data (list, detail, create, PDF).
2. Wire IndustryConnectPage, ValueAdditionPage to backend.
3. Ensure loading/empty/error states, RBAC, responsive layout.
4. Remove placeholder buttons or wire them.

## Phase I — Testing & Documentation (Phase 10-11)
**Goal:** Comprehensive tests + docs.

Tasks:
1. Backend tests for all new modules.
2. Frontend tests for new pages.
3. Run full regression suite.
4. Create ANVAYA_FEATURE_IMPLEMENTATION_REPORT.md, ANVAYA_DATA_SOURCE_AND_VERIFICATION_REPORT.md, ANVAYA_TEST_RESULTS.md.

---

## Execution order
A → B → C → D → E → F → G → H → I

Each phase produces its own audit+plan doc, implementation, tests, and report before the next.

## Immediate next step
Phase A (Market Intelligence Completion) — pending user approval.