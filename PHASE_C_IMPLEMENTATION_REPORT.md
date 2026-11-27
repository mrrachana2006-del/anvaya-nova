# PHASE C IMPLEMENTATION REPORT — B2C DIRECT SELLING

**Project:** ANVAYA NOVA
**Date:** 2026-11-18
**Status:** Implemented, tested, pending manual browser acceptance

---

## 1. What was built

A farmer can now take one of their own produce listings and plan a direct sale:
pick a selling channel, supply a retail price (only from a cited administrator reference or
their own typed observation), enter real costs, and receive an `ESTIMATE` of gross revenue,
expenses, net return, net per kg and break-even price.

Nothing is invented. The retail price table ships empty because no verifiable retail source
exists in this deployment, and the UI states that plainly instead of showing a placeholder
number.

---

## 2. Database changes (additive only)

Migration `0015_b2c_direct_selling` (down_revision `0014_industry_requirement_location`):

| Table | Purpose | Rows after migration |
| --- | --- | --- |
| `retail_price_references` | Cited retail price observations (admin-entered, source + date mandatory) | 0 (deliberate) |
| `b2c_selling_plans` | Per-listing cost inputs, one row per listing (`UNIQUE listing_id`) | 0 |

Indexes: crop, grade, channel, state, district, observed_on, is_active on references;
listing and farmer on plans. No column was added to `produce_listings` or any other existing
table. Downgrade drops both new tables and their indexes; it deletes no existing data.

Verified on the development database:

```
alembic_version = 0015_b2c_direct_selling
retail_price_references = 0
b2c_selling_plans = 0
```

---

## 3. Backend

### 3.1 Files created

| File | Purpose |
| --- | --- |
| `backend/alembic/versions/0015_b2c_direct_selling.py` | Additive migration |
| `backend/app/database/domain/b2c.py` | `RetailPriceReference`, `B2CSellingPlan` |
| `backend/app/schemas/b2c.py` | Request/response contracts with field validation |
| `backend/app/services/b2c_service.py` | Reference, plan, estimate and catalogue logic |
| `backend/app/routes/b2c.py` | Nine endpoints under `/b2c` |
| `backend/tests/test_b2c.py` | 49 tests |

### 3.2 Files modified

| File | Change |
| --- | --- |
| `backend/app/database/domain/enums.py` | Added `RetailChannel`, `RetailPriceProvenance` |
| `backend/app/database/domain/__init__.py` | Registered the two new models |
| `backend/app/routes/__init__.py` | Exported `b2c` |
| `backend/app/main.py` | Registered the router |

### 3.3 Endpoints

| Method | Path | Auth | Purpose |
| --- | --- | --- | --- |
| GET | `/api/v1/b2c/channels` | Public | Fixed channel taxonomy, no price/fee claims |
| GET | `/api/v1/b2c/reference-prices` | Public | Active cited references, filterable; honest empty note |
| POST | `/api/v1/b2c/reference-prices` | Admin | Create a reference (source, date, positive price required) |
| POST | `/api/v1/b2c/reference-prices/{id}/deactivate` | Admin | Retire a reference (soft, never deleted) |
| GET | `/api/v1/b2c/catalogue` | Farmer | Own listings + applicable references + saved plan |
| GET | `/api/v1/b2c/catalogue/{listing_id}` | Farmer (owner) | One catalogue entry |
| GET | `/api/v1/b2c/plans/{listing_id}` | Farmer (owner) | Saved inputs or `null` |
| PUT | `/api/v1/b2c/plans/{listing_id}` | Farmer (owner) | Upsert inputs |
| POST | `/api/v1/b2c/plans/{listing_id}/estimate` | Farmer (owner) | Recompute the estimate from stored inputs + optional overrides |

Admin writes record an audit row (`b2c.reference_price.create`, `b2c.reference_price.deactivate`,
`b2c.plan.upsert`).

### 3.4 Validation and permission rules

- `source_name` (3–255 chars), `observed_on` (not in the future) and `price_per_kg > 0` are
  mandatory; a missing field is rejected with HTTP 422 before any write.
- Unknown crop → 400. Unknown channel value → 422.
- Reference for a different crop than the listing → 400.
- Inactive reference → 400.
- Supplying both `expected_retail_price_per_kg` and `retail_price_reference_id` → 400.
- `wastage_pct` and `commission_pct` must be `>= 0` and `< 100`; costs must be `>= 0`.
- A farmer who does not own a listing receives 404, not 403, so listing existence does not leak.
- Buyers and admins receive 403 from the farmer-only catalogue/plan/estimate endpoints.
- Only inputs are stored. Estimates are recomputed on every request, so a stored net return can
  never drift from the inputs.

---

## 4. Frontend

### 4.1 Files created

| File | Purpose |
| --- | --- |
| `src/lib/b2c.ts` | Types and pure presentation helpers (labels, formatting, loss display) |
| `src/services/b2cApi.ts` | Typed API client for all nine endpoints |
| `src/pages/B2CSellingPage.tsx` | Farmer page at `/b2c-selling` |
| `src/test/b2cApi.test.ts` | 14 tests |

### 4.2 Files modified (additive)

| File | Change |
| --- | --- |
| `src/data/types.ts` | `PageId` gains `'b2c-selling'` |
| `src/app/paths.ts` | `ROUTES.b2cSelling`, `PAGE_PATHS` entry, prefix map entry |
| `src/app/navigation.ts` | `ShoppingBasket` import + nav item "Sell direct" in "Sell my produce" |
| `src/app/AppRouter.tsx` | Farmer-only guarded route |

No existing page, layout, nav entry or responsive breakpoint was altered. The new nav item is
the only addition and follows the existing section pattern.

### 4.3 Page behaviour

- Loads the farmer's own catalogue and the channel taxonomy in parallel.
- Lot selector; empty state links to "My produce listings" when no lot exists.
- Reference list shows price, channel, source, place and observation date, with "Use this price".
- Manual price input is the only alternative; selecting one clears the other.
- Cost inputs: channel, quantity, wastage, packaging type and cost, transport, marketing,
  labour, other, commission, notes.
- One action saves inputs then recomputes the estimate, so what is shown is exactly what is stored.
- Result panel: gross revenue, deductions, net return (losses shown as "Loss of …"), net per kg,
  break-even price, sellable quantity, `ESTIMATE` badge, price-source line and the full
  assumptions list plus the disclaimer.
- No estimate is shown until a price exists.

---

## 5. Live smoke test (development server)

Read-only plus one non-persisting estimate call, using the demo farmer:

```
GET /b2c/catalogue            -> total 1, listing PL-20261116-1EB7E0C3, refs 0, plan false
POST /b2c/plans/1/estimate    -> sellable 4.5 kg, gross 180, expenses 98,
                                 net 82, net/kg 18.22, break-even 20.82,
                                 provenance ESTIMATE, price USER_ENTERED
POST /b2c/reference-prices    -> 403 for a farmer
GET  /b2c/reference-prices    -> total 0 with the explanatory note
GET  /b2c/catalogue (buyer)   -> 403
```

No row was written by the smoke test; both new tables still contain zero rows.

---

## 6. Known limitations

1. **No retail price data exists.** The reference table is empty by design. Until an
   administrator records a cited observation, the only price path is the farmer's own input.
2. No bulk import of retail references; each is entered through the admin API. There is no admin
   UI for it in this phase (the API is the supported path).
3. The estimate deliberately ignores mandi fees, GST, platform fees and spoilage beyond the
   stated wastage; this is disclosed in the assumptions rather than modelled.
4. No B2B-versus-B2C comparison here; that is Phase D.
5. Browser automation is unavailable in this sandbox, so visual acceptance is manual (checklist
   in `PHASE_C_TEST_RESULTS.md`).
6. Pre-existing, out of scope: `src/pages/FarmerDecisionSupportPage.tsx` still contains unlabelled
   invented figures (₹11,200 gross, ₹160/kg buy-back, "Guaranteed local retail buy-back"). It was
   reported in the audit and is unchanged.
