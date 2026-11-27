# PHASE 3.3 — TEST RESULTS

## Backend (pytest)

Command: `pytest backend/tests -q`
Result: **169 passed**, 1 warning (Starlette deprecation), 0 failures.
Duration: ~116s.

Breakdown by module:
- test_api.py: pass (persistence assertion updated for real market records)
- test_buyer_approval.py: pass
- test_contracts.py: pass (143 baseline + delivery/settlement additions)
- test_deliveries.py: 17 passed (incl. concurrency + evidence-path tests)
- test_listings.py: pass
- test_offers.py: pass
- test_procurement.py: pass
- test_quality.py: pass
- test_settlements.py: 9 passed (incl. concurrency + authorization)
- test_vision.py: pass

## Frontend (vitest)

Command: `npx vitest run`
Result: **21 passed**, 0 failures.

## TypeScript

Command: `npx tsc --noEmit`
Result: **0 errors**.

## Production build

Command: `npm run build`
Result: **success** (708 kB main bundle, gzip 186 kB). Only warning: chunk size > 500 kB (pre-existing, not a defect).

## Linting / static analysis

No lint script configured in package.json. No additional static analysis tools found in repo.

## Browser E2E

See PHASE_3_3_BROWSER_VERIFICATION.md — NOT VERIFIED in this session (sandbox cannot keep long-running servers alive across tool calls; manual verification required).