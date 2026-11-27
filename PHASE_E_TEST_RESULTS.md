# PHASE E — TEST RESULTS

**Project:** ANVAYA NOVA
**Date:** 2026-11-18

## Backend
Command: `.venv\Scripts\python.exe -m pytest backend/tests/test_post_harvest.py -q`
Result: 8 passed, 1 warning.

Full regression: `.venv\Scripts\python.exe -m pytest backend/tests -q`
Result: 295 passed, 1 warning.

## Frontend
- `npx tsc --noEmit`: 0 errors.
- `npx vitest run`: 46 passed.
- `npm run build`: success.

## Live API smoke
- `GET /api/v1/post-harvest/crops` → 11 crops.
- `GET /api/v1/post-harvest/{crop}/storage-index` → 200 for all 11; tomato verified, others pending.
- `POST /api/v1/post-harvest/storage-decision` → correct arithmetic (verified).

## Browser
Not automated in this sandbox; manual verification required.
PY