# ANVAYA PHASE 2 DATA QUALITY REPORT

**Project:** ANVAYA NOVA
**Date:** 2026-11-18

## Validation rules applied
- Required fields: state, district, market, commodity.
- Observation date parsed from dd/mm/yyyy or yyyy-mm-dd; invalid/missing dates rejected.
- Modal price must exist and be > 0.
- Minimum/maximum/arrivals must be non-negative when present.
- Crop↔commodity mapping must match the selected crop.
- Minimum above modal and maximum below modal are flagged (not silently corrected).
- Missing arrivals/min/max stored as 0.0 with `quality_flags` so they are never presented as real observations.

## Rejected records
- Live run: 0 rejected out of 14 fetched for Karnataka Tomato.
- Test suite covers missing modal price, negative price, invalid date, missing location, crop mismatch.

## Quality flags
- `arrivals_unavailable`, `min_price_unavailable`, `max_price_unavailable`, `min_above_modal`, `max_below_modal`.

## Units
- Stored exactly as returned by AGMARKNET (₹/quintal). No kg conversion in storage.
- API responses label unit as INR/quintal.

## Freshness
- 14 new observations dated 2026-11-18 → LATEST_AVAILABLE.
- Older 50 observations (17/11/2026) → still REAL_DATA/VERIFIED_OFFICIAL but should be treated as historical by consumers.

## Unresolved
- No automated cross-check that source `source_url` document still resolves (not required by source).
- Grade-wise price adjustment factors remain ESTIMATE.
PY