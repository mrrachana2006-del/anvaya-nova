# PHASE D — B2B vs B2C COMPARISON: AUDIT AND PLAN

**Project:** ANVAYA NOVA
**Date:** 2026-11-18
**Prerequisite:** Phase C accepted by the user.

---

## 1. Scope from the master plan

1. Comparison endpoint: inputs are crop, quantity, grade, location, B2B price, B2C price and
   costs; outputs are gross revenue, expenses, net return, cost per kg, break-even and the
   difference between the two routes.
2. Frontend: comparison form plus results with the assumptions displayed.
3. Tests: calculation accuracy and missing inputs.

Out of scope: rewriting decision support (Phase G), value addition (Phase E), settlements (Phase H).

---

## 2. Current-state audit

| Area | Existing | Verdict |
| --- | --- | --- |
| B2C return calculation | `EstimateService` in `b2c_service.py`, formula documented in `PHASE_C_CALCULATION_RULES.md` | Reusable numeric core, must not be duplicated |
| B2B price source | Buyer offers / industry requirements store `offered_price_per_kg`; contracts store agreed prices | Real values exist only after a buyer acts; there is no B2B reference table |
| Retail price source | `retail_price_references`, empty by design | Reusable for the B2C side only |
| Comparison endpoint | **None** | Must be created |
| Comparison page | **None** — "What to do?" is the Phase-3 heuristic decision engine, not a B2B/B2C calculator | Must be created |
| `decision_scenarios` table | Exists with `inputs_json` / `results_json`, but **no route or service writes to it** | Not reused; see §3 |
| Tests | None for comparison | Must be created |

Live database: 11 crops, 2 listings (one tomato, one sold rice), 0 retail references, 0 B2C plans.

---

## 3. Data and storage decision

**The comparison is computed, not stored. No migration is added.**

Reasoning:

- A comparison produces no new fact about the world. It is arithmetic over inputs the farmer
  already supplied plus a listing they already own.
- Persisting it would duplicate B2C plan inputs and create a second source of truth that can go
  stale, which Phase C deliberately avoided by storing inputs only.
- The existing `decision_scenarios` table is unused and belongs to the Phase-3 heuristic engine;
  reusing it for a different calculation would overload its meaning.
- The database is still part of the feature: the endpoint reads the caller's own
  `produce_listings` row for crop, quantity, grade and location defaults, and validates any
  cited retail reference against `retail_price_references`.

If saved comparisons are requested later, they belong in a dedicated additive table, not here.

---

## 4. Honesty rules for prices

| Side | Allowed price source | Label |
| --- | --- | --- |
| B2B | Farmer-entered price only | `USER_ENTERED` |
| B2C | Farmer-entered price **or** a cited retail reference | `USER_ENTERED` / `VERIFIED_REFERENCE` |

A retail reference is a **retail** observation and must never be accepted as a B2B price, so the
B2B input schema rejects unknown fields (including a smuggled `retail_price_reference_id`).

No B2B price is generated, defaulted, or inferred from mandi data. If the farmer has a real buyer
offer, they type it in; the label says it is their input.

The result states which route has the higher **calculated** net return. That is arithmetic, not a
recommendation, and the disclaimer says so.

---

## 5. Calculation contract (ESTIMATE)

Both routes use the same core that Phase C already ships, extracted into one shared function so
the two features cannot drift:

```
sellable       = Q × (1 − w/100)
gross          = p × sellable
packaging      = k × sellable
commission_amt = gross × c/100
fixed          = transport + marketing + labour + other
total_expenses = packaging + commission_amt + fixed
net_return     = gross − total_expenses
net_per_kg     = net_return / sellable
cost_per_kg    = total_expenses / sellable
break_even     = (fixed + k × sellable) / (sellable × (1 − c/100))
```

Comparison output:

```
net_return_difference = b2c.net_return − b2b.net_return
net_per_kg_difference = b2c.net_per_kg − b2b.net_per_kg
higher_net_return     = "b2c" | "b2b" | "tie"
```

Guards: quantity > 0, both prices > 0, `0 <= wastage < 100`, `0 <= commission < 100`,
non-negative costs, sellable quantity > 0 on each side, at most one B2C price source.

Losses stay negative and are labelled as losses.

---

## 6. API design

`POST /api/v1/b2c/comparison` — farmer only.

Request:

```jsonc
{
  "listing_id": 1,                  // optional; must be owned by the caller
  "crop_id": "crop_tomato",         // required without listing_id
  "quantity_kg": 100,               // required without listing_id, else defaults to listing
  "grade": "A",
  "state": "Karnataka",
  "district": "Kolar",
  "b2b": { "price_per_kg": 28, "transport_cost_total": 300, "commission_pct": 2, ... },
  "b2c": { "retail_price_reference_id": 4, "packaging_cost_per_kg": 4, ... }
}
```

Both `b2b` and `b2c` accept: `price_per_kg`, `wastage_pct`, `packaging_cost_per_kg`,
`transport_cost_total`, `marketing_cost_total`, `labour_cost_total`, `other_cost_total`,
`commission_pct`. B2C additionally accepts `retail_price_reference_id`.

Response: `crop_id`, `quantity_kg`, `grade`, two side objects (price, source label, sellable,
gross, packaging, commission, fixed, expenses, net, net/kg, cost/kg, break-even, assumptions),
`difference` block, `provenance = ESTIMATE`, shared assumptions and disclaimer.

Errors: 422 for invalid fields; 400 for unknown crop, wrong-crop or inactive reference, both price
sources, zero sellable quantity; 404 for a listing the caller does not own; 403 for non-farmers.

---

## 7. Frontend plan

| Piece | Detail |
| --- | --- |
| Route | `/compare-selling` → `B2BvsB2CPage`, farmer-only guard |
| Nav | New item "Compare B2B vs B2C" in "Sell my produce" (icon `Scale`), additive |
| Page id | `b2b-b2c-compare` in `PageId`, `PAGE_PATHS`, prefix map |
| Data | Reuses `getCatalogue()` for lots and retail references; new `compareB2BvsB2C()` client call |
| Layout | Existing `PageHeader`, `SectionCard`, `Field`, `Input`, `Select`, `StatCard`, `Notice`, `EmptyState`, `ProvenanceBadge`, `SourceLine` |
| Flow | Pick lot → quantity/grade shown from the listing → enter B2B price and costs → choose B2C reference or type a price and enter costs → compare → side-by-side results and difference |
| Honest states | No lot → empty state; no reference → note plus manual price only; until both prices exist, no result is shown |

No existing page or nav entry is modified.

---

## 8. Test plan

Backend `backend/tests/test_comparison.py` (~28):
- Permissions: farmer only; buyer/admin 403; unauthenticated rejected.
- Ownership: other farmer's listing 404.
- Defaults: crop, grade, quantity and location come from the listing; explicit quantity overrides.
- Validation: missing B2B price, missing B2C price, both B2C sources, wrong-crop reference,
  inactive reference, smuggled reference on the B2B side, zero/negative prices, wastage and
  commission bounds, zero quantity.
- Arithmetic: exact figures for both sides, difference sign, tie, per-kg costs, break-even.
- Loss: negative net return preserved and labelled.
- Provenance: `ESTIMATE`, price source labels, assumptions, disclaimer.
- No persistence: table counts unchanged after a comparison.

Frontend `src/test/comparisonApi.test.ts` (~10):
- Difference labels and tones, route-aware labels, currency/percent formatting.
- API URL, method, auth header, payload, error surface.

---

## 9. Risks and mitigations

| Risk | Mitigation |
| --- | --- |
| Two divergent return formulas (B2C page vs comparison) | Extract one shared calculator; Phase C's 49 tests guard the refactor |
| A retail reference silently used as a B2B price | Separate schema with `extra="forbid"`; test proves rejection |
| Result read as a recommendation | `higher_net_return` is phrased as arithmetic; disclaimer and assumptions on every response |
| Comparison looks authoritative with guessed prices | Both prices labelled with their source; no defaults; no mandi-derived B2B price |
| Scope creep into decision support | No changes to `decision_service.py` or `FarmerDecisionSupportPage.tsx` |

---

## 10. Execution order

1. Extract shared calculator, refactor `EstimateService`, re-run Phase C tests.
2. Comparison schemas + service + route.
3. Backend tests + full suite.
4. Frontend types/helpers → API client → page → route/nav/page id.
5. Frontend tests, `tsc`, `vitest`, `build`.
6. Reports: implementation, calculation rules, test results.
7. Manual browser checklist for acceptance.
