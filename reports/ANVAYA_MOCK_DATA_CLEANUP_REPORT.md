# ANVAYA MOCK DATA CLEANUP REPORT

**Project:** ANVAYA NOVA
**Date:** 2026-11-18

## Files inspected
- src/data/mockData.ts
- src/app/LotContext.tsx
- src/components/navigation/TopHeader.tsx
- src/layouts/AppLayout.tsx
- src/pages/MultiBuyerProcurementPage.tsx
- src/pages/FarmerDashboardPage.tsx (uses currentLot)

## Mock data identified
- CURRENT_LOT / AVAILABLE_LOTS: fabricated lot (#402, weights, freshness, grade breakdown).
- MANDI_BENCHMARKS: fabricated mandi prices (₹2350–2600), volumes, distances.
- INSTITUTIONAL_BUYERS: fabricated company names, contract codes, rates (24.00, 21.50), progress.
- RECENT_ACTIVITIES: fabricated activity log entries (NABARD escrow, etc.).

## Consumers identified
- LotContext.tsx: currentLot, lots.
- TopHeader.tsx: AVAILABLE_LOTS (lot switcher).
- AppLayout.tsx: AVAILABLE_LOTS (lot modal), RECENT_ACTIVITIES (notification modal).
- MultiBuyerProcurementPage.tsx: INSTITUTIONAL_BUYERS (unused import).

## Changes made
- mockData.ts: replaced fabricated values. CURRENT_LOT/AVAILABLE_LOTS now point to DEMO_LOT (clearly labelled "DEMONSTRATION LOT"). MANDI_BENCHMARKS, INSTITUTIONAL_BUYERS, RECENT_ACTIVITIES are now empty arrays.
- LotContext.tsx: now fetches real listings from /listings/mine and maps to LotInfo; falls back to DEMO_LOT when none.
- AppLayout.tsx: notification modal shows "No notifications yet" empty state when no activities.
- MultiBuyerProcurementPage.tsx: removed unused INSTITUTIONAL_BUYERS import.
- RECENT_ACTIVITIES type changed to proper shape (was never[]).

## Genuine data sources connected
- Lots: /listings/mine (real farmer listings).
- Mandi prices: /market/prices (real Agmarknet data, already used elsewhere).
- Industries: /industries (real/demonstration records).

## Remaining demonstration data
- DEMO_LOT (labelled "DEMONSTRATION LOT — not a real harvest", 0 kg). Used only when no real listing exists.
- Demo industry/buyer/procurement records (labelled in DB and UI).
- Demo accounts.

## Tests performed
- npx tsc --noEmit: 0 errors.
- npx vitest run: 46 passed.
- npm run build: success.

## Additional frontend hardcoded commercial figures found and corrected
- `src/pages/FarmerDashboardPage.tsx`: "₹19,200 Locked" → "DEMONSTRATION"; "Lock Kissan Agro Contract" escrow claim → explicit no-payment disclaimer; "3 Live RFP" → "Sample buyers".
- `src/pages/SettlementSlipPage.tsx`: added a highly visible "DEMONSTRATION DATA — NOT A REAL SETTLEMENT" banner; replaced "NABARD Escrow Released & APMC Gateway Cleared" badge with "DEMONSTRATION — no real payment occurred".
- `src/pages/MultiBuyerProcurementPage.tsx`: added "DEMONSTRATION DATA — NOT REAL COMMERCIAL ACTIVITY" banner clarifying escrow/NABARD/e-NAM references are illustrative.
- `src/pages/MandiMarketAnalysisPage.tsx`: "Live Backend (n Records)" → "Official Observations (n Records)" to avoid implying real-time.
- `src/layouts/AppLayout.tsx`: notification modal subtitle changed from "Simulated Agmarknet & Vision Camera Feeds" to "Notifications (when available)".
- `LotContext.tsx`: skip /listings/mine fetch for non-farmer roles (avoids 403 console errors).

## Browser verification performed
- Logged-in session restored; dashboard shows "DEMONSTRATION LOT — not a real harvest" and 0 kg.
- Settlement slip page shows the DEMONSTRATION banner before any figures.
- No console errors other than expected 403 for a buyer hitting /listings/mine (fixed by role guard).

## Unresolved issues
- FarmerDashboardPage still contains hardcoded SIMULATED_DATA figures (e.g. ₹2,450/Qtl, ₹66,450, buyer cards). They are visibly labelled SIMULATED_DATA and sit below a "DEMONSTRATION / SAMPLE DATA" notice, but could be replaced with real backend data in a later pass.
- FarmerDashboardPage still displays currentLot weightKg/freshnessScore which may be 0 (demonstration) when no listing exists. Recommend replacing with real listing data or empty state in a future pass.
- Grade breakdown (gradeA/B/C/culls) is not available from listings; set to 0. Quality analyzer grade breakdown should use real analysis data when available.
PY