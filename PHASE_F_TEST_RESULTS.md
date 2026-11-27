# PHASE F — TEST RESULTS

**Project:** ANVAYA NOVA
**Date:** 2026-11-18

## Backend
Command: `.venv\Scripts\python.exe -m pytest backend/tests/test_decision.py -q`
Result: 4 passed, 1 warning.

Full regression: `.venv\Scripts\python.exe -m pytest backend/tests -q`
Result: 299 passed, 1 warning.

## Frontend
- `npx tsc --noEmit`: 0 errors.
- `npx vitest run`: 46 passed.
- `npm run build`: success.

## Live API smoke
- `POST /api/v1/decision/integrated` with full inputs → 5 available options, recommendation selected.
- With no optional inputs → all options "not_enough_data", recommendation "none", missing_data populated.

## Browser
Not automated in this sandbox; manual verification required.
PY