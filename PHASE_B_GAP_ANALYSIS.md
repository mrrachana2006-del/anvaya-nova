# PHASE B — B2B INDUSTRY DISCOVERY AND MATCHING: GAP ANALYSIS

**Project:** ANVAYA NOVA
**Date:** 2026-11-17 (factual corrections applied 2026-11-18 after implementation)

> This document records the state of the codebase **before** Phase B implementation. It was
> corrected after implementation because two claims in the first draft did not match the code.

## Existing implementation (verified against source)

### `industries` table (`backend/app/database/domain/identity.py`)

Original columns: `id`, `buyer_id`, `industry_name`, `category`, `address_line`, `state`,
`district`, `pin_code`, `latitude`, `longitude`, `annual_capacity_mt`, `data_origin`,
`verification`, `is_active`, `created_at`, `updated_at`.

Relationships: `BuyerProfile.industries`, `Industry.requirements`.

### `industry_requirements` table

Original columns: `id`, `industry_id`, `crop_id`, `variety`, `required_grades`,
`min_freshness_pct`, `min_quantity_kg`, `max_quantity_kg`, `offered_price_per_kg`,
`procurement_frequency`, `delivery_terms`, `valid_from`, `valid_to`, `is_active`, timestamps.

### Enums (verified)

`IndustryCategory` — `food_processing`, `flour_mill`, `rice_mill`, `oil_processing`,
`fruit_processing`, `vegetable_processing`, `dehydration`, `pulp_and_puree`,
`wholesale_buyer`, `retail_buyer`. (The first draft listed `cold_storage`, `export`,
`wholesale`, `retail`, `other`; those values do not exist.)

`DataOrigin` — `user_registered`, `demonstration` only. (The first draft listed `imported`;
that value does not exist.)

`VerificationStatus` — `pending`, `verified`, `rejected`, `suspended`.

### Data and code

- One demonstration industry row exists: `[DEMO] Sample Tomato Processing Unit`
  (`data_origin = demonstration`, `verification = pending`).
- No routes, services or schemas for industries existed.
- No frontend industry implementation: `IndustryConnectPage` was a `PlannedModulePage`
  placeholder exported from `src/pages/planned/index.tsx`.
- Buyer registration (`auth_service.register_buyer`) already auto-creates one `Industry` row
  per buyer organisation in `pending` state.

## Gaps identified

| Area | Gap |
| --- | --- |
| Industry directory | No list/filter/get API; no directory UI |
| Industry profile | No detail fields (description, city, contact, website, defects, purpose, pickup) |
| Requirements | No CRUD API for procurement requirements |
| Matching | No matching service at all |
| Farmer experience | Placeholder page only |
| Industry (buyer) experience | No self-service profile or requirement editor |
| Admin management | Buyer approval existed; industry verification did not |
| Data quality | Demonstration rows labelled, but no rule preventing their verification |
| Tests | None for industries |

## Reuse plan (as implemented)

- Reuse `industries` and `industry_requirements`; **no new tables**.
- Additive migrations only:
  - `0013_industry_discovery` — 9 nullable columns on `industries`: `description`, `city`,
    `contact_person`, `contact_phone`, `contact_email`, `website`, `acceptable_defects`,
    `processing_purpose`, `pickup_available`.
  - `0014_industry_requirement_location` — 4 nullable columns on `industry_requirements`:
    `preferred_state`, `preferred_district`, `max_distance_km`, `processing_purpose`.
- Reuse the existing buyer-approval and audit-logging patterns for industry verification.
- Reuse `BuyerProfile` ownership for authorisation instead of adding a new owner table.

## Implementation order (as executed)

1. Migration 0013 (industry detail columns), migration 0014 (requirement location columns).
2. Schemas: `IndustryCreate/Update/Out`, `IndustryRequirementCreate/Update/Out`,
   `MatchRequest`, `MatchCriterion`, `MatchResult`, `ContactDetailsOut`.
3. Services: `IndustryService`, `RequirementService`, `MatchingService`.
4. Routes under `/api/v1/industries`.
5. Frontend: `IndustryConnectPage`, `IndustryProfilePage`, `lib/industries.ts`,
   `services/industriesApi.ts`.
6. Tests: 43 backend, 11 frontend.
7. Reports (implementation, matching logic, data verification, test results).

## Classification after implementation

- Industry directory: **COMPLETE**
- Industry requirements: **COMPLETE**
- Smart matching: **COMPLETE** (heuristic, explainable, no invented data)
- Farmer experience: **COMPLETE**
- Industry experience: **COMPLETE**
- Admin management: **COMPLETE** (verification queue + audit)
- Data quality: **COMPLETE** (demonstration rows can never be verified)
