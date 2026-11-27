# ANVAYA REAL VS SIMULATED DATA AUDIT

**Project:** ANVAYA NOVA
**Date:** 2026-11-18

## Classification of key data

### Market prices (market_records: 50 rows)
- Provenance: REAL_DATA, VERIFIED_OFFICIAL (Agmarknet OGD India).
- Status: HISTORICAL (arrival 17/11/2026). Stale if represented as current for later dates.
- Unit: per quintal (modal ~2300–4166). Frontend must not treat as per-kg without conversion.

### Industries (industries: 1 row)
- "[DEMO] Sample Tomato Processing Unit" — data_origin=demonstration, verification=pending.
- Must never be presented as a real buyer. No verified industry requirements exist (industry_requirements: 0).

### Produce listings (2 rows)
- Listing 1: tomato, 5 kg, grade A, farmer 1, active (REAL_DATA, user-entered).
- Listing 2: rice, 18 kg, grade B, farmer 3, sold (REAL_DATA, user-entered).

### Quality analyses (0 rows)
- No AI analyses stored. AI grading available only for tomato.

### Retail price references (0 rows)
- Empty by design. No fabricated retail prices.

### Storage recommendations / post_harvest_protocols (0 rows)
- Empty. Tomato protocol served from verified JSON file, not DB table.

### Value-added products (0 rows)
- Empty. Catalogue served from JSON files (qualitative, PENDING_VERIFICATION for non-tomato).

### Farmer storage records (0 rows)
- Table exists (migration 0016). Empty until farmer creates records.

### Decision scenarios (0 rows)
- Computed, not stored.

### B2C selling plans (0 rows)
- Empty.

### Procurement requests (4 rows) / Buyer offers (3 rows)
- Demo transactions (buyer is "[DEMO] Sample Processing Pvt Ltd").
- Offers: 26, 29, 27 INR/kg. Statuses: countered, accepted, pending.
- No contracts, deliveries, or settlements exist.

### Users (5 rows)
- 1 admin, 2 farmers (demo + 2 registered), 1 buyer (demo). Demo accounts use password AnvayaDemo#2026.

## Hardcoded/simulated frontend content
- Earlier FarmerDecisionSupportPage had hardcoded ₹11,200 gross, ₹160/kg buy-back, "Guaranteed local retail buy-back", named SHG unit. These were removed in the Phase F rewrite.
- FarmerDashboard and other pages may contain demo figures; not exhaustively audited here.

## Hidden simulated data identified (mockData.ts)
- `src/data/mockData.ts` contains hardcoded `CURRENT_LOT`, `AVAILABLE_LOTS`, `MANDI_BENCHMARKS`,
  `INSTITUTIONAL_BUYERS`, `RECENT_ACTIVITIES` with fabricated prices, buyer names, contract codes,
  and activity logs.
- Consumers: `LotContext.tsx` (current lot), `TopHeader.tsx`, `AppLayout.tsx` (recent activities),
  `MultiBuyerProcurementPage.tsx` (institutional buyers).
- These must be reclassified as SIMULATED_DATA or replaced with backend data. Not fixed in this audit pass.
- REAL_DATA: market_records (50), produce_listings (2), farmer_profiles (3), procurement_requests (4), buyer_offers (3).
- VERIFIED_OFFICIAL/RESEARCH: tomato storage protocol (JSON), tomato FSSAI value-addition (JSON), market records.
- USER_ENTERED: listing prices, farmer storage observations.
- ESTIMATE: all calculator outputs (B2C, value-addition, storage, decision).
- SIMULATED_DATA: the 1 demonstration industry; demo procurement/offers; any remaining hardcoded dashboard figures.
- PENDING_VERIFICATION: value-addition and post-harvest guidance for 10 non-tomato crops.
- HISTORICAL/STALE: market records from 17/11/2026 if used as current later.
PY