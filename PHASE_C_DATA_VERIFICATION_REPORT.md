# PHASE C DATA VERIFICATION REPORT — B2C DIRECT SELLING

**Project:** ANVAYA NOVA
**Date:** 2026-11-18
**Scope:** What data the B2C module holds, where it came from, and what it refuses to invent.

---

## 1. Summary

| Data | Count | Origin | Label |
| --- | --- | --- | --- |
| `retail_price_references` | 0 | None exists | N/A — deliberately empty |
| `b2c_selling_plans` | 0 | No plan saved yet | Farmer input when created |
| Produce listings available to B2C | 1 owned by the demo farmer | Existing `produce_listings` | `REAL_DATA` (farmer-entered) |
| Selling channels | 5 | Fixed code taxonomy | Descriptive only, no prices |
| Wholesale market records | 50 (Tomato, Onion) | Agmarknet ingest | `VERIFIED_REFERENCE` / wholesale, **not retail** |

---

## 2. Why the retail price table is empty

No verifiable retail price source exists in this deployment. The only external price data is
Agmarknet/OGD **wholesale mandi** data (`market_records`). Wholesale modal prices are not retail
prices, and converting one into the other would require an unsupported markup assumption.

Therefore:

- `retail_price_references` is created empty and no seed, fixture or default inserts a row.
- Only an administrator can add a row, and the API requires a named source, an observation date
  and a positive price. Missing fields are rejected (422).
- The table is never populated by migration, demo data, or the estimate code.
- References are soft-deactivated, never deleted, so a past citation remains auditable.

This is the data-integrity rule applied literally: **no fabricated market prices.**

---

## 3. Two legitimate price paths

| Path | `price_provenance` | Who supplies it | What the platform asserts |
| --- | --- | --- | --- |
| Administrator records a citation | `VERIFIED_REFERENCE` | Admin, with source + date | "An administrator recorded this price from the named source on the named date" |
| Farmer types an observed price | `USER_ENTERED` | The farmer | "This is the farmer's own figure" — explicitly not verified |

No third path exists. The two cannot be combined in one plan or estimate (HTTP 400).

---

## 4. Runtime verification (development database)

Read-only checks plus one non-persisting estimate call against the running server:

```
GET /api/v1/b2c/channels
  -> 200, 5 channels; note states channels carry no fee, price or availability claim

GET /api/v1/b2c/catalogue          (demo farmer)
  -> 200, total 1
     listing PL-20261116-1EB7E0C3, crop_tomato, grade A, 5 kg, references 0, plan false

GET /api/v1/b2c/reference-prices
  -> 200, total 0
     note: "No verified retail price reference has been recorded for these filters.
            The platform does not generate or estimate retail prices. ..."

POST /api/v1/b2c/reference-prices  (demo farmer)
  -> 403 insufficient_role

GET /api/v1/b2c/catalogue          (demo buyer)
  -> 403 insufficient_role

POST /api/v1/b2c/plans/1/estimate  (demo farmer, overrides only, nothing saved)
  -> 200, provenance ESTIMATE, price_provenance USER_ENTERED,
     sellable 4.5 kg, gross 180, expenses 98, net 82, net/kg 18.22, break-even 20.82
```

Database counts after the checks:

```
retail_price_references = 0
b2c_selling_plans       = 0
alembic_version         = 0015_b2c_direct_selling
```

The estimate call persisted nothing because it used request overrides and never wrote a plan.

---

## 5. Honest empty states

| Situation | What the user sees |
| --- | --- |
| No retail reference for the crop | Warning notice explaining that the platform does not generate retail prices, plus the manual-price input |
| No produce listing | Empty state linking to "My produce listings" |
| No estimate yet | Four-step instructions; no placeholder numbers |
| Estimate is a loss | "Loss of ₹…" and an explicit assumption sentence |

No screen displays a placeholder price, a "typical" price, or a default value.

---

## 6. Auditability

- Every admin reference write and every plan upsert writes an `audit_logs` row with actor, role,
  entity and a small metadata payload (crop, price, listing, channel).
- References carry `created_by_user_id`, `source_name`, `source_url`, `observed_on` and
  timestamps.
- Plans carry `created_at` / `updated_at`; the estimate response echoes the price source, the
  reference id, the source name and the observation date.

---

## 7. Residual data risks

| Risk | Status |
| --- | --- |
| Someone later seeds invented retail prices | Migration and seed contain no retail rows; adding one requires an explicit admin API call with a source |
| A farmer's own price is mistaken for a platform price | Labelled `USER_ENTERED` in the API, the badge row, the price-source card and the assumptions list |
| Stale reference used after a price move | `observed_on` is always shown; admins can deactivate; the estimate cites the date |
| Stored figures drifting from inputs | Only inputs are stored; estimates are recomputed on every request |

---

## 8. Conclusion

Phase C introduces no fabricated data. The retail price table is empty because the project has
no verifiable retail source, and the module is designed to work honestly in that state: it asks
the farmer for their own observation, labels it as theirs, and never dresses a planning estimate
up as a market quotation.
