# PHASE 3.3 — SECURITY FINDINGS

## Findings by severity

### HIGH
1. **Evidence path injection (path traversal)** — `DeliveryDispatch.dispatch_evidence_path` and `DeliveryAcknowledge.receipt_evidence_path` accepted arbitrary client strings.
   - Remediation: rejected with 400 `invalid_delivery`; evidence paths are server-managed only.
   - Status: FIXED (Phase 3.2.2.4 audit).

2. **Payment recorded conflated with verified** — marking `payment_status=paid` implied verification.
   - Remediation: added `payment_verified` boolean + `verified_at` + `verified_by_user_id`; separate `POST .../verify-payment` endpoint.
   - Status: FIXED (Phase 3.2.2.5 audit).

### MEDIUM
3. **Over-allocation under concurrent delivery creation** — delivered deliveries excluded from quantity check.
   - Remediation: only cancelled excluded; `BEGIN IMMEDIATE` (SQLite) + `with_for_update()` (Postgres).
   - Status: FIXED.

4. **Concurrent settlement creation race** (one settlement per delivery).
   - Remediation: `BEGIN IMMEDIATE` + `with_for_update()` on delivery lookup.
   - Status: FIXED.

5. **Float precision in financial calculations** (deductions, net_payable).
   - Remediation: switched to `Decimal` with `ROUND_HALF_UP`.
   - Status: FIXED.

### LOW
6. **Audit history missing previous status** — transition metadata lacked `previous_status`.
   - Remediation: captured `_previous_status` on every transition.
   - Status: FIXED.

7. **Convoluted delivery scoping** (`get_mine`/`get_incoming` fallback).
   - Remediation: simplified to ownership-scoped queries.
   - Status: FIXED.

### INFORMATIONAL
8. **No Git repository** — change tracking relies on file timestamps and DB backups.
9. **Chunk size warning** in production build (708 kB main bundle) — pre-existing, not a defect.
10. **Starlette deprecation warning** — `httpx` with `TestClient`; cosmetic.

## Verified secure
- Authentication: bearer JWT, 401 on missing/invalid token.
- RBAC: FarmerUser/ApprovedBuyerUser guards; 403 on wrong role or unapproved buyer.
- IDOR: ownership enforced on every delivery/settlement/contract operation (404 on inaccessible).
- SQL injection: SQLAlchemy ORM parameterized queries; no raw SQL with user input.
- Secrets: API key in `.env` (not committed; no git repo). Not printed in reports.
- CORS: restricted to localhost origins.
- Password hashing: existing security module (bcrypt).
- Audit logs: record actor, role, entity, metadata for all state transitions.