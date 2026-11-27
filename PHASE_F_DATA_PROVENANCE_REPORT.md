# PHASE F — DATA PROVENANCE REPORT

**Project:** ANVAYA NOVA
**Date:** 2026-11-18

## Data sources used by the integrated decision endpoint

| Input | Source | Status |
| --- | --- | --- |
| Mandi price | User-entered (`current_market_price`) or cited market price | USER_ENTERED / REAL_DATA |
| B2C price | User-entered or verified retail reference (Phase C) | USER_ENTERED / VERIFIED_REFERENCE |
| B2B offer price | User-entered buyer offer | USER_ENTERED |
| Storage costs, transport, handling | User-entered | USER_ENTERED |
| Expected future price | User-entered (not a prediction) | USER_ENTERED |
| Processing conversion ratio, selling price | User-entered (not verified) | USER_ENTERED / ESTIMATE |
| Industry match | Phase B matching (not a confirmed purchase) | VERIFIED_REFERENCE / PENDING_VERIFICATION |
| AI quality grade | Tomato only (validated crop) | AI_PREDICTION |

## Honesty statement
No mandi price, retail price, industry name, buyer contact, processing cost, yield, machinery
price, storage duration, temperature, humidity, demand figure, or profit prediction was
invented. Missing inputs produce "not_enough_data" instead of fabricated values.
PY