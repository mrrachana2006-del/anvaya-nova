# PHASE C — B2C DIRECT SELLING: AUDIT AND PLAN

**Project:** ANVAYA NOVA
**Date:** 2026-11-18
**Prerequisite:** Phase B accepted by the user.

---

## 1. Scope from the master plan

1. Add a retail price reference table (verified prices with source and date) — additive migration.
2. B2C catalogue endpoints (produce + quality + retail price + channels).
3. Cost/expense inputs (transport, packaging, marketing) stored per listing.
4. Revenue / net return calculation, labelled ESTIMATE, with assumptions.
5. Frontend: a B2C selling page wired to the backend.
6. Tests.

Out of scope (later phases): B2B vs B2C comparison calculator (Phase D), decision-support
integration (Phase G), settlement wiring (Phase H).

---

## 2. Current state audit

| Area | Existing | Verdict |
| --- | --- | --- |
| Produce catalogue | `produce_listings` + `/listings` + `FarmerListingsPage` | Reusable as the lot source |
| Quality/freshness | `produce_listings.grade`, `freshness_score`, `quality_analysis_id` | Reusable |
| Quantity | `quantity_kg` normalised to kg | Reusable |
| Retail price data | **None.** `market_records` holds Agmarknet wholesale (mandi) prices only | Must be created, and starts empty |
| Selling channels | **None** | Must be created as a fixed taxonomy |
| Cost inputs | **None** | Must be created |
| Revenue calculation | **None** | Must be created |
| B2C page | **None** (no route, no nav entry, no page id) | Must be created |
| Tests | **None** for B2C | Must be created |

Database reality check at plan time: 11 crops, 50 wholesale market records (Tomato, Onion),
2 listings, 0 retail price records. There is **no retail price source** anywhere in the system.

---

## 3. Data-integrity decision (important)

**The retail price table will ship empty.**

There is no verifiable retail price source in this project. Seeding "₹40/kg tomato retail in
Kolar" would be fabrication, and the project rules forbid it. Therefore:

- `retail_price_references` starts with **zero rows**.
- Only an **administrator** can add a reference, and the API requires a **source name**, an
  **observation date** and a positive price. Without those, the request is rejected.
- References are never generated, interpolated or defaulted.
- The UI shows an honest empty state: *"No verified retail price reference exists for this crop
  and grade. Enter your own observed price to estimate — it will be labelled as your input."*

Consequently there are two legitimate price paths in the calculator:

| Path | Label | Meaning |
| --- | --- | --- |
| Verified reference selected | `VERIFIED_REFERENCE` | Price entered by an admin with a cited source and observation date |
| Farmer types a price | `USER_ENTERED` + `ESTIMATE` | The farmer's own observation; not asserted by the platform |

No third path exists. The system never invents a retail price.

---

## 4. Data model (all additive)

### 4.1 `retail_price_references` (new table, migration 0015)

| Column | Type | Rule |
| --- | --- | --- |
| `id` | Integer PK | |
| `crop_id` | String(64) FK `crops.crop_id` | required, indexed |
| `variety` | String(120) | nullable |
| `grade` | String(12) | nullable (A/B/C) |
| `channel` | String(32) | required enum-like value |
| `state` | String(64) | nullable |
| `district` | String(64) | nullable |
| `price_per_kg` | Numeric(12,2) | required, > 0 |
| `currency` | String(8) | default `INR` |
| `source_name` | String(255) | **required** |
| `source_url` | String(512) | nullable |
| `observed_on` | Date | **required** |
| `provenance` | String(32) | `VERIFIED_REFERENCE` |
| `is_active` | Boolean | default true |
| `notes` | Text | nullable |
| `created_by_user_id` | Integer FK `users.id` | required |
| `created_at`, `updated_at` | DateTime | TimestampMixin |

### 4.2 `b2c_selling_plans` (new table, migration 0015)

One plan per listing (`UNIQUE(listing_id)`), holding only **inputs**; results are always
recomputed so stored numbers can never drift from the inputs.

| Column | Type | Rule |
| --- | --- | --- |
| `id` | Integer PK | |
| `listing_id` | Integer FK `produce_listings.id`, unique | required |
| `farmer_id` | Integer FK `farmer_profiles.id` | required, indexed |
| `channel` | String(32) | required, default `direct_consumer` |
| `selling_quantity_kg` | Numeric(12,2) | nullable → defaults to listing quantity |
| `expected_retail_price_per_kg` | Numeric(12,2) | nullable |
| `retail_price_reference_id` | Integer FK `retail_price_references.id` | nullable |
| `wastage_pct` | Numeric(5,2) | default 0, range 0–100 |
| `packaging_type` | String(120) | nullable |
| `packaging_cost_per_kg` | Numeric(12,2) | default 0 |
| `transport_cost_total` | Numeric(12,2) | default 0 |
| `marketing_cost_total` | Numeric(12,2) | default 0 |
| `labour_cost_total` | Numeric(12,2) | default 0 |
| `other_cost_total` | Numeric(12,2) | default 0 |
| `commission_pct` | Numeric(5,2) | default 0, range 0–99.99 |
| `notes` | Text | nullable |
| `created_at`, `updated_at` | DateTime | TimestampMixin |

No column is added to `produce_listings`, so no existing listing behaviour changes.

---

## 5. API design (`/api/v1/b2c`)

| Method | Path | Auth | Purpose |
| --- | --- | --- | --- |
| GET | `/channels` | Public | Fixed channel taxonomy + guidance (no fees, no prices) |
| GET | `/reference-prices` | Public | Verified retail references, filterable; honest empty state |
| POST | `/reference-prices` | Admin | Add a cited reference (source + date required) |
| POST | `/reference-prices/{id}/deactivate` | Admin | Retire a reference |
| GET | `/catalogue` | Farmer | Own listings enriched with references, channels, plan |
| GET | `/catalogue/{listing_id}` | Farmer (owner) | One catalogue entry |
| GET | `/plans/{listing_id}` | Farmer (owner) | Stored plan or `null` |
| PUT | `/plans/{listing_id}` | Farmer (owner) | Upsert inputs (validated) |
| POST | `/plans/{listing_id}/estimate` | Farmer (owner) | Compute net return from stored inputs + optional overrides |

Everything is scoped to the caller's own `FarmerProfile`; another farmer's listing returns 404.

---

## 6. Calculation contract (ESTIMATE)

Given quantity `Q`, wastage `w`, retail price `p`, packaging cost per kg `k`, fixed costs
`F = transport + marketing + labour + other`, commission `c`:

```
sellable_qty   = Q * (1 - w/100)
gross_revenue  = p * sellable_qty
packaging_cost = k * sellable_qty
commission_amt = gross_revenue * c/100
total_expenses = packaging_cost + F + commission_amt
net_return     = gross_revenue - total_expenses
net_per_kg     = net_return / sellable_qty
break_even_p   = (F + k * sellable_qty) / (sellable_qty * (1 - c/100))
```

Guards: `sellable_qty > 0`, `0 <= w < 100`, `0 <= c < 100`, `p > 0` (from input or reference).

Every response carries `provenance = ESTIMATE`, the list of assumptions, the price source label,
and a disclaimer that this is not a quotation. Negative net return is returned as a negative
number, not clamped to zero — a loss is information.

---

## 7. Frontend plan

| Piece | Detail |
| --- | --- |
| Route | `/b2c-selling` → `B2CSellingPage` (farmer-only guard) |
| Nav | New item "Sell direct" in the `Sell my produce` section (additive, icon `ShoppingBasket`) |
| Page id | `b2c-selling` added to `PageId`, `PAGE_PATHS`, prefix map |
| Layout | Existing `PageHeader`, `SectionCard`, `Card`, `Field`, `Input`, `Select`, `StatCard`, `Notice`, `EmptyState`, `ProvenanceBadge` only |
| Flow | Pick listing → view references (or empty state) → enter costs → save plan → calculate → read breakdown + assumptions |
| Honest states | No listing → empty state linking to My produce listings; no reference → explicit note; estimate never shown without inputs |

No existing page, layout, navigation entry or responsive behaviour is modified; the single nav
addition follows the existing pattern.

---

## 8. Test plan

Backend (`backend/tests/test_b2c.py`, target ~30):
- Reference prices: admin-only create, missing source rejected, missing date rejected, negative
  price rejected, unknown crop rejected, public list filtering, empty list honest, deactivate.
- Plans: farmer-only, ownership isolation, upsert idempotence, negative costs rejected, invalid
  wastage/commission rejected.
- Estimate: exact arithmetic, wastage effect, commission effect, break-even value, reference price
  used and cited, missing price rejected, zero sellable quantity rejected, loss reported as
  negative, provenance/assumptions present.
- Catalogue: own listings only, includes channels and references, empty-state note.

Frontend (`src/test/b2cApi.test.ts`, target ~10):
- Channel labels, price-source labels, currency/percent formatting.
- API client URLs, methods, auth header.
- Error surface.

---

## 9. Risks and mitigations

| Risk | Mitigation |
| --- | --- |
| Someone assumes the estimate is a market price | `ESTIMATE` badge + assumptions block on every result |
| Empty reference table looks broken | Explicit explanatory empty state, not a spinner |
| Stored results drift from inputs | Only inputs are stored; results recomputed |
| Farmer enters impossible costs | Server-side validation with clear messages |
| Scope creep into Phase D comparison | B2C page shows only B2C; no B2B-vs-B2C block |

---

## 10. Finding outside Phase C scope (reported, not changed)

`src/pages/FarmerDecisionSupportPage.tsx` contains a hard-coded "SHG Solar Puree" scenario with
specific invented figures (₹11,200 gross, ₹160/kg buy-back, "Guaranteed local retail buy-back",
a named unit). It is pre-existing and not labelled as demonstration data. It conflicts with the
project rule against presenting fabricated prices. I am **not** changing it in Phase C because it
is unrelated to B2C selling and may be intentional demo content; it should be either labelled
DEMONSTRATION or removed in a dedicated fix.

---

## 11. Execution order

1. Migration 0015.
2. Domain models + registration.
3. Schemas → service → routes → router registration.
4. Backend tests, run full suite.
5. Frontend lib → API client → page → route/nav/page id.
6. Frontend tests, tsc, build.
7. Reports: implementation, calculation rules, data verification, test results.
8. Manual browser checklist for user acceptance.
