# ANVAYA PHASE 2 IMPLEMENTATION REPORT — OFFICIAL MARKET DATA INTEGRATION

**Project:** ANVAYA NOVA
**Date:** 2026-11-18

## 1. Official source
- AGMARKNET / Open Government Data (OGD) India
- Dataset: Current Daily Price of Various Commodities from Various Markets
- Resource ID: `9ef84268-d588-465a-a308-a864a43d0070`
- API host: `https://api.data.gov.in`
- Key: read from backend `OGD_API_KEY` only; never exposed to frontend or logs.

## 2. What was implemented
- Replaced the ad-hoc ingestion CLI with `MarketIngestionService` shared by admin API and CLI.
- Pagination, controlled retries (exponential backoff), 30s timeout, auth-failure short-circuit.
- Validation: required state/district/market/commodity, valid observation date, positive modal price,
  non-negative prices; questionable records preserved with `quality_flags` rather than silently changed.
- Crop→commodity mapping for all 11 supported crops; mismatches rejected.
- Duplicate prevention on (state, district, market, commodity, variety, observation date).
- Ingestion run tracking via `market_ingestion_runs` with counts, latest observation, errors.
- Overlap prevention using RUNNING status.
- Provenance metadata attached (`LATEST_AVAILABLE`, never `REAL_TIME`).
- New analysis endpoints: market comparison, 7/30/90-day windowed trends, ingestion runs, admin-triggered ingestion.
- Frontend: removed fabricated "Synced 18 mins ago", "Live Market", "Awaiting live trades"; added accurate wording and provenance badge.

## 3. Database changes
- Migration `0018_market_ingestion_enhancements` applied (head).
- Added run statistics columns to `market_ingestion_runs`; added `source_resource_id`, `retrieved_at`,
  `quality_flags` to `market_records`; added indexes on commodity, arrival_date, district, market.
- No records deleted; historical 50 records preserved.

## 4. Files changed
Backend: `market_service.py` (fixed orphaned `get_market_locations`, added comparison/windowed trend),
`market_ingestion_service.py` (new), `scripts/ingest_market.py` (rewritten), `routes/market.py`,
`schemas/market.py`, `database/models.py`, `database/domain/market.py`, migration 0018,
`tests/test_market_ingestion.py`.
Frontend: `services/api.ts` (comparison/trend API), `pages/MandiMarketAnalysisPage.tsx` (accurate labels).

## 5. Live ingestion results (actually executed)
- Dry run: 14 records fetched, 0 inserted, latest observation 2026-11-18.
- Real run: 14 records fetched, 14 inserted, 0 rejected, 0 duplicates, status success.
- Repeat run: 14 fetched, 0 inserted, 14 duplicates — duplicate prevention confirmed.
- `market_records` total: 50 → 64. All 14 new rows carry `source_resource_id`.
- Latest observation date: 2026-11-18.
- Data freshness: LATEST_AVAILABLE (not REAL_TIME).

## 6. Tests
- Backend: 324 passed (14 new market-ingestion tests).
- Frontend: Vitest 49 passed; tsc 0 errors; build success.
- Browser: market page shows "Official Observations (64 Records)" and "Latest available" badge; no console errors.

## 8. Browser-review corrections (after screenshots)
The user's screenshots revealed stale hardcoded empty states in live mode. Corrected:
- "4 Mandis Synced" → dynamic "15 Mandis Observed" from real rows.
- "Live Ingestion Pipeline Pending" / "Awaiting daily batch ingestion…" → removed; real table now renders.
- "0 Verified Mandi Records" → real mandi table.
- "No Live Price Trajectory Available" → actual 7-day observation table from `/market/trend-window`.
- "Ingestion Pending", "Awaiting mandi arrivals", "Prev Avg: —" → real source/arrival status.
- "No verified observation available" for primary desk → actual modal price, market and observation date.
- Hardcoded KPI stats (+18.2%, ₹112, 5.4%) → computed from real observations in live mode.
- "Real-time freight-adjusted price spreads" → "Latest available official modal price comparison".
Browser re-verified: page now shows 64 records, 15 mandis, real modal values and observation dates.

## 10. All-district / all-crop ingestion and cascading filters (follow-up)
- Ingested ALL 11 supported crops from OGD (no state filter), 4,344 total records across
  28 states, 438 districts, 1,345 markets, 22 commodities (latest observation 2026-11-18).
- Per-crop inserted: wheat 496, rice 106, maize 437, ragi 15, tomato 565, potato 667,
  onion 758, ginger 269, mango 129, banana 658, apple 180.
- Filter dropdowns now populated from `/market/locations` (no hardcoded lists) and cascade:
  state → districts → markets. Invalid combinations (e.g. Chamarajanagar + Chintamani APMC)
  are no longer offered, which was the cause of the "blocks not updating" complaint.
- Browser verified: selecting Chamarajanagar narrows markets to Chamarajanagar APMC and
  Gundlupet APMC, and KPI cards immediately show ₹2,400 modal, 2 mandis compared, etc.

## 11. KPI accuracy check (final)
- Primary desk renamed "Primary Market Desk" (no false Kolar label) and uses an actual latest-date
  observation with its real market name and date.
- Day Trading Band uses genuine source `min_price`/`max_price` from observations sharing the
  primary observation date — not a range of modal prices.
- "Top Arbitrage Node" renamed "Highest Observed Modal (Same Date)" and selected only from
  same-date comparable observations; no cross-date comparison.
- Explicit disclaimer added: "Price difference only — transport, handling and commission are not
  included; actual return may differ." No guaranteed-arbitrage claim.

## 12. Backend KPI guarantees (final check)
- Added `GET /api/v1/market/kpi-summary` — single server-side source for all three KPI cards.
- Uses `CROP_COMMODITY_MAP` (same as ingestion) and one shared observation date (latest valid date).
- Excludes records with missing/invalid/zero modal prices; min/max only used when > 0.
- Multiple observations per market collapsed to the latest valid one.
- Response includes `observation_date`, real market name and source; no "real-time" wording.
- Disclaimer explicitly states observed modal prices are **not guaranteed farmer revenue** and that
  transport, handling, commission and quality differences may change actual return.
- Test added (`test_kpi_summary_uses_shared_mapping_and_date`): verifies shared date, genuine
  min/max, zero-price exclusion and disclaimer.

## 9. Limitations
- Scheduled ingestion not implemented (no reliable in-process scheduler); manual CLI + admin API only.
- Only Karnataka/Tomato ingested in this session; other crops require separate runs.
- Missing arrivals/min/max are stored as 0.0 with explicit quality flags; UI must treat flagged values as unavailable.
- Grade-wise estimate still uses indicative adjustment factors labelled ESTIMATE (unchanged).

## 8. AI models
No AI weights, inference code or training assets were touched.
PY