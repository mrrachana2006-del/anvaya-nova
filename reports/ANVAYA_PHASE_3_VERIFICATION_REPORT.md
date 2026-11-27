# ANVAYA PHASE 3 VERIFICATION REPORT

## Verification performed
- 11/11 knowledge records load through `GET /api/v1/crops/knowledge/{crop_id}` with HTTP 200.
- `GET /api/v1/crops/knowledge/coverage` returns 11 crops × 7 sections.
- Unknown crop returns HTTP 404.
- Non-tomato storage records have `temperature_c = null`, `relative_humidity_pct = null`,
  `storage_duration_days = null` and status PENDING_VERIFICATION — no invented numbers.
- Tomato storage numerical parameters include source, unit, conditions and verification status.
- All records include the grade-distinction statement: AI A/B/C is experimental, not AGMARK certification.
- Schema validator rejects unknown provenance statuses.
- Frontend Post-Harvest page displays the knowledge card with per-section statuses and Phase 1
  `ProvenanceInfo` badge; browser verified.

## Tests
- `backend/tests/test_crop_knowledge.py`: 6 passed.
- Full backend suite: see final test run (recorded in implementation report).
- Frontend: Vitest 49 passed, tsc 0 errors, build success.

## Unverified / not available
- Harvesting methods and maturity indicators, seasons, varieties, producing regions.
- Official grade details for all crops.
- Storage temperature/RH/duration for 10 crops.
- Conversion ratios, processing costs and equipment details.
- Documented quantified post-harvest losses.

These are shown as PENDING VERIFICATION or NOT AVAILABLE. No fabricated records were inserted.
PY