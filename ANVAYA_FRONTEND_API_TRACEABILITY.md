# ANVAYA FRONTEND API TRACEABILITY

**Project:** ANVAYA NOVA
**Date:** 2026-11-18

## Traceability (key modules)

| UI Page | API endpoint | Backend service | Data source | Provenance |
| --- | --- | --- | --- | --- |
| FarmerDashboard | /farmers/me/dashboard | farmer service | produce_listings, market_records | REAL_DATA |
| TomatoQualityAnalyzer | /quality/analyze | vision_service, quality_service | best.pt, tomato_quality_model.pth, tomato_grading_model.pth | AI_PREDICTION (tomato only) |
| MandiMarketAnalysis | /market/prices | market_service | market_records | REAL_DATA / VERIFIED_OFFICIAL |
| FarmerDecisionSupport | /decision/integrated | decision_service | user inputs + market/industry/storage/VA | ESTIMATE |
| IndustryConnect | /industries, /industries/match | industries_service | industries, industry_requirements | SIMULATED (demo industry) |
| B2CSelling | /b2c/catalogue, /b2c/plans, /b2c/comparison | b2c_service, comparison_service | produce_listings, retail_price_references (empty) | USER_ENTERED / VERIFIED_REFERENCE |
| ValueAddition | /value-addition/{crop}/index, /calculate | value_addition_service | JSON catalogue (qualitative) | PENDING_VERIFICATION / ESTIMATE |
| PostHarvest | /post-harvest/{crop}/storage-index, /storage-decision, /storage-records | post_harvest_service | JSON guidance (tomato verified) + user records | VERIFIED_RESEARCH / PENDING_VERIFICATION / USER_ENTERED |
| Procurement/Contracts/Deliveries/Settlements | /procurement, /offers, /contracts, /deliveries, /settlements | commerce services | procurement_requests, buyer_offers | Demo transactions |

## Hardcoded frontend constants
- Earlier FarmerDecisionSupportPage had hardcoded ₹11,200 gross, ₹160/kg buy-back, "Guaranteed local retail buy-back", named SHG unit. Removed in Phase F rewrite.
- No other obvious hardcoded profit figures found in the audited pages; dashboard KPIs derive from API responses.

## Empty-state honesty
- Retail price references: empty → honest empty state with note.
- Storage recommendations / post_harvest_protocols / value_added_products tables: empty → served from JSON with pending status.
- Market ingestion runs: empty → no fabricated ingestion history.
PY