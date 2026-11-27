# ANVAYA PHASE 1 IMPLEMENTATION REPORT — DATA PROVENANCE FRAMEWORK

**Project:** ANVAYA NOVA
**Date:** 2026-11-18

## 1. What was implemented
- A standardised `ProvenanceStatus` enum with 11 statuses: VERIFIED_OFFICIAL, VERIFIED_RESEARCH,
  REAL_TIME, LATEST_AVAILABLE, FARMER_ENTERED, USER_ENTERED, EXPERT_VERIFIED, ESTIMATE,
  DEMONSTRATION, PENDING_VERIFICATION, STALE.
- A generic, additive `provenance_metadata` table that complements (does not duplicate) the
  source fields already present on market_records, industries and retail_price_references.
- Pydantic validation for provenance input/output, including status validation, URL scheme
  validation, non-empty identifiers and optional date fields.
- A freshness classifier (`classify_freshness`) with explicit per-family thresholds
  (market 7d, industry 90d, retail_price 30d, post_harvest/value_addition 365d).
- Admin-only provenance writes with audit logging; farmer-scoped reads.
- Reusable frontend provenance helpers and a `ProvenanceInfo` display component, integrated
  (without layout redesign) into IndustryConnectPage and MandiMarketAnalysisPage.

## 2. Database changes / migration
- Migration `0017_provenance_metadata` (down_revision `0016_farmer_storage_records`) applied.
- New table `provenance_metadata`: id, entity_type, entity_id, source_name, source_url,
  source_reference, observed_at, retrieved_at, last_verified_at, verification_status, data_origin,
  notes, created_by_user_id, created_at, updated_at; unique (entity_type, entity_id); indexes on
  entity_type, entity_id, verification_status.
- No existing table or record modified or deleted. Alembic current: 0017_provenance_metadata (head).

## 3. Modified/created files
Backend:
- backend/app/database/domain/enums.py — added ProvenanceStatus.
- backend/app/database/domain/provenance.py — new model.
- backend/app/database/domain/__init__.py — registered model.
- backend/alembic/versions/0017_provenance_metadata.py — new migration.
- backend/app/schemas/provenance.py — new schemas.
- backend/app/services/provenance_service.py — new service.
- backend/app/routes/provenance.py — new routes.
- backend/app/routes/__init__.py, backend/app/main.py — registered router.
- backend/tests/test_provenance.py — 7 tests.

Frontend:
- src/lib/provenance.ts — statuses, labels, tones, date formatting.
- src/components/common/ProvenanceInfo.tsx — reusable display component.
- src/services/api.ts — getProvenanceStatuses, getProvenanceMetadata, ProvenanceMetadata type.
- src/pages/IndustryConnectPage.tsx — compact provenance badge.
- src/pages/MandiMarketAnalysisPage.tsx — provenance/freshness badge by mode.
- src/test/provenance.test.ts — 3 tests.

## 4. API changes
- GET /api/v1/provenance/statuses — public list of the 11 statuses with descriptions.
- POST /api/v1/provenance/metadata — admin-only upsert (audit logged).
- GET /api/v1/provenance/metadata/{entity_type}/{entity_id} — authenticated read.

## 5. Test results
- backend/tests/test_provenance.py: 7 passed.
- Full backend suite: 310 passed.
- Vitest: 49 passed (8 files).
- npx tsc --noEmit: 0 errors.
- npm run build: success.
- DB integrity: alembic current 0017 head; provenance_metadata table created; existing counts unchanged.

## 6. Remaining limitations
- Provenance metadata is attached on demand by an administrator; existing records are not
  auto-populated (no fabricated source information was inserted).
- Freshness thresholds are explicit defaults and can be tuned per source policy.
- Only IndustryConnect and Mandi pages currently render the new component; other pages can adopt it
  incrementally.
- REAL_TIME status exists in the enum but is not assigned anywhere until genuine live ingestion is
  implemented (Phase 2).

## 7. AI model confirmation
No AI model weights, inference code, training scripts or model files were touched in this phase.
The tomato AI grading pipeline remains unchanged.
PY