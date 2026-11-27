# ANVAYA DATABASE PROVENANCE AUDIT

**Project:** ANVAYA NOVA
**Date:** 2026-11-18
**Database:** SQLite (anvaya_nova.db), 36 tables, alembic head 0016_farmer_storage_records.

## Table counts and provenance

| Table | Count | Provenance notes |
| --- | --- | --- |
| users | 5 | 3 demo + 2 registered farmers. Passwords hashed. |
| farmer_profiles | 3 | Real user-entered profiles. |
| buyer_profiles | 1 | Demo buyer "[DEMO] Sample Processing Pvt Ltd", verified. |
| industries | 1 | Demonstration record (data_origin=demonstration, verification=pending). |
| industry_requirements | 0 | Empty (no verified requirements). |
| produce_listings | 2 | Real farmer-entered listings. |
| quality_analyses | 0 | Empty (no AI analyses run/stored). |
| ai_predictions | 0 | Empty. |
| market_sources | 1 | Agmarknet OGD India (real source metadata). |
| market_records | 50 | REAL_DATA, VERIFIED_OFFICIAL (Agmarknet). |
| market_ingestion_runs | 0 | No ingestion runs recorded. |
| retail_price_references | 0 | Empty by design (honest). |
| b2c_selling_plans | 0 | Empty. |
| value_added_products | 0 | Empty (catalogue is JSON-based). |
| storage_recommendations | 0 | Empty. |
| post_harvest_protocols | 0 | Empty (tomato protocol served from JSON). |
| farmer_storage_records | 0 | Empty (available after farmer creates records). |
| storage_inspections | 0 | Empty. |
| decision_scenarios | 0 | Computed, not stored. |
| procurement_requests | 4 | Demo transactions. |
| buyer_offers | 3 | Demo transactions (countered/accepted/pending). |
| contracts | 0 | None created. |
| deliveries | 0 | None. |
| delivery_acknowledgements | 0 | None. |
| settlements | 0 | None. |
| transactions | 0 | None. |
| audit_logs | 90 | Auth events recorded. |
| refresh_tokens | 79 | Session tokens (not secrets). |
| crops | 11 | Seeded crop registry. |
| grading_standards | 3 | Seeded grading standards. |
| system_settings | 4 | Seeded settings. |
| data_source_metadata | 1 | Source metadata. |
| market_alerts | 0 | Empty. |
| notifications | 0 | Empty. |
| crop_varieties | 0 | Empty. |
| farmer_crops | 3 | Real farmer-crop links. |

## Missing provenance
- market_ingestion_runs is empty, so ingestion provenance is not tracked in DB (records carry source_name/source_url directly).
- Quality analyses empty (no AI results to audit).
- No records in storage_recommendations / post_harvest_protocols / value_added_products (reference data served from JSON files with their own provenance).
PY