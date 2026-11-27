# PHASE F — INTEGRATION REPORT

**Project:** ANVAYA NOVA
**Date:** 2026-11-18

## Cross-module integration
- Phase C B2C calculation (`compute_return`) reused for the B2C option.
- Phase D processing calculator formula reused for the value-addition option.
- Phase E storage decision formula reused for the store option.
- Phase B industry matching concept referenced for B2B (offered price user-entered).
- Phase A market price concept referenced for mandi option (user-entered/sourced price).

## Reuse verification
- No duplicate financial formulas introduced in Phase F; all reuse `compute_return` or the
  documented formulas from Phases D/E.
- No new database tables or migrations.

## Known limitations
- B2C retail reference resolution, B2B industry auto-matching, and AI quality grading are not
  wired into this endpoint; inputs must be supplied by the farmer.
- Exportable decision report (PDF) not implemented.
PY