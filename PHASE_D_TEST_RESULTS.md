# PHASE D — TEST RESULTS

**Project:** ANVAYA NOVA
**Date:** 2026-11-18

## Backend
Command: `.venv\Scripts\python.exe -m pytest backend/tests/test_value_addition.py -q`
Result: 9 passed, 1 warning.

Full regression: `.venv\Scripts\python.exe -m pytest backend/tests -q`
Result: 301 passed, 1 warning.

## Frontend
- `npx tsc --noEmit`: 0 errors.
- `npx vitest run`: 46 passed.
- `npm run build`: success.

## Live API smoke
- `GET /api/v1/value-addition/crops` → 11 crops.
- `GET /api/v1/value-addition/{crop}/index` → 200 for all 11 crops, ≥1 product each.
- `POST /api/v1/value-addition/calculate` → correct arithmetic (verified 100 kg, ratio 0.35 → 31.5 kg finished, net -480).
- Missing ratio → finished null, status PENDING_VERIFICATION.

## Browser
Not automated in this sandbox; manual verification required at http://localhost:3000.
PY