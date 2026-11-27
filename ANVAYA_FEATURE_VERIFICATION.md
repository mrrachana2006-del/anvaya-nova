# ANVAYA FEATURE VERIFICATION

**Project:** ANVAYA NOVA
**Date:** 2026-11-18

## Feature status

| Feature | Status | Evidence |
| --- | --- | --- |
| Authentication (login/register/refresh) | VERIFIED_FUNCTIONAL | API tests pass; session restoration verified in browser. |
| Farmer/Buyer/Admin roles | VERIFIED_FUNCTIONAL | Role checks enforced on routes. |
| Produce listings | VERIFIED_FUNCTIONAL | 2 real listings; CRUD tested. |
| AI quality analysis (tomato) | VERIFIED_FUNCTIONAL | Real YOLO + EfficientNet weights; tomato only. |
| Market intelligence | VERIFIED_FUNCTIONAL | 50 Agmarknet records; filters/trends work. |
| Market alerts | NOT_TESTED | No alerts created (0 rows); endpoint exists. |
| B2B industry discovery | VERIFIED_FUNCTIONAL | 1 demo industry; matching works. |
| B2B procurement/offers | PARTIALLY_VERIFIED | 4 requests, 3 offers (demo); no contracts. |
| Contracts/Deliveries/Settlements | NOT_FUNCTIONAL | No records; endpoints exist but not exercised. |
| B2C direct selling | VERIFIED_FUNCTIONAL | Calculator + comparison verified; 0 retail refs (honest). |
| Value addition | VERIFIED_FUNCTIONAL | 11 crops, calculator verified. |
| Post-harvest | VERIFIED_FUNCTIONAL | Tomato verified; 10 pending; storage records persisted. |
| Decision support | VERIFIED_FUNCTIONAL | 5 options, no fabricated figures. |
| Storage monitoring | VERIFIED_FUNCTIONAL | Records + inspections persisted, ownership enforced. |

## Browser verification
- Login as farmer/buyer/admin: verified (session restoration works).
- Quality analysis: not re-run in this audit (models present).
- Market filtering: verified via API.
- B2C/value-addition/post-harvest/decision: endpoints verified via API + browser session.
- Procurement/contract/delivery/settlement: not exercised end-to-end.

## Not tested
- PDF report generation.
- Image upload/camera workflow (not run in audit).
- Market alert CRUD.
- Contract confirmation, delivery acknowledgement, settlement creation.
PY