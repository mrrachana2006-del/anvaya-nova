# ANVAYA SECURITY AUDIT

**Project:** ANVAYA NOVA
**Date:** 2026-11-18

## Authentication
- JWT access + refresh tokens; refresh rotation works.
- Demo passwords are `AnvayaDemo#2026` (documented; not a secret leak in code).
- No passwords or secrets in frontend bundle (API_BASE_URL only).

## Authorization
- Farmer-only routes enforced (catalogue, plans, comparison, storage records, decision).
- Admin-only reference writes enforced (403 for farmers).
- Cross-farmer storage record access returns 404 (ownership check).
- Buyer cannot access farmer catalogue (403).

## Data isolation
- Produce listings scoped to farmer_id.
- Storage records scoped to farmer_id.
- Market records are global (read-only, public-ish).

## Demo data identification
- Industry row marked data_origin=demonstration, verification=pending.
- Buyer profile marked "[DEMO] Sample Processing Pvt Ltd".
- Demo accounts: admin@anvaya.local, farmer@anvaya.local, buyer@anvaya.local.

## Audit logging
- 90 audit log entries (auth events). Ingestion/buyer approval audit not exercised.

## Destructive tests
- None performed. No records modified or deleted during audit.

## Findings
- No secrets exposed in frontend config.
- No cross-farmer data leakage observed in storage records.
- Market price unit (per quintal) could be misinterpreted as per-kg if frontend doesn't convert; verify conversion in UI.
PY