# ANVAYA UNVERIFIED DATA REGISTER

**Project:** ANVAYA NOVA
**Date:** 2026-11-18

## Pending-verification data
1. Value-addition product catalogues for 10 non-tomato crops (qualitative, PENDING_VERIFICATION).
2. Post-harvest storage guidance for 10 non-tomato crops (temperature, humidity, duration pending).
3. Conversion ratios (all crops, including tomato) — user-entered only.
4. Processing/labour/electricity/packaging/transport costs — user-entered only.
5. Industry requirements — none exist (industry_requirements table empty).
6. Storage recommendations table — empty (served from JSON for tomato only).

## Simulated/demonstration data
1. Industry "[DEMO] Sample Tomato Processing Unit" (data_origin=demonstration, verification=pending).
2. Buyer profile "[DEMO] Sample Processing Pvt Ltd".
3. Procurement requests (4) and buyer offers (3) — demo transactions.
4. Demo user accounts.

## Historical/stale data
1. Market records (50) from 17/11/2026 — HISTORICAL; staleness depends on use date.

## Missing data
1. No AI quality analyses stored (0 rows).
2. No contracts, deliveries, settlements (0 rows).
3. No retail price references (0 rows) — by design.
4. No market ingestion runs recorded.
5. No crop varieties (0 rows).
6. No B2C selling plans (0 rows).
7. No decision scenarios (computed, not stored).

## Unsupported claims to avoid
- Do not claim AI grading works for crops other than tomato.
- Do not present the demo industry as a real buyer.
- Do not present demo procurement/offers as real transactions.
- Do not present market records as current if stale.
- Do not present pending-verification catalogue entries as scientifically verified.
- Do not present calculator estimates as guaranteed profit.
PY