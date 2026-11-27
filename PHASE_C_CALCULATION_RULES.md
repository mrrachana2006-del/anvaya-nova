# PHASE C CALCULATION RULES — RETAIL RETURN ESTIMATE

**Project:** ANVAYA NOVA
**Date:** 2026-11-18
**Module:** B2C direct selling

Every number produced by this module is an **ESTIMATE**. It is computed only from figures the
farmer entered (or a cited reference) at request time. Nothing is fetched, inferred, benchmarked
or defaulted from a market average.

---

## 1. Inputs

| Symbol | Input | Source | Rule |
| --- | --- | --- | --- |
| `Q` | Quantity sold (kg) | Plan, else listing `quantity_kg` | Must be > 0 |
| `w` | Wastage (%) | Plan | `0 <= w < 100` |
| `p` | Retail price (₹/kg) | Verified reference **or** farmer input | `> 0`, exactly one source |
| `k` | Packaging cost (₹/kg) | Plan | `>= 0` |
| `F` | Fixed costs (₹) | transport + marketing + labour + other | each `>= 0` |
| `c` | Commission (%) | Plan | `0 <= c < 100` |

A price is mandatory. If neither a verified reference nor a farmer-entered price exists, the
request is rejected with HTTP 400 and the message:

> No retail price supplied. Select a verified reference or enter your own observed price before calculating.

---

## 2. Formulas

```
sellable_qty    = Q × (1 − w / 100)
gross_revenue   = p × sellable_qty
packaging_cost  = k × sellable_qty
commission_amt  = gross_revenue × c / 100
fixed_costs     = transport + marketing + labour + other
total_expenses  = packaging_cost + commission_amt + fixed_costs
net_return      = gross_revenue − total_expenses
net_per_kg      = net_return / sellable_qty
break_even_p    = (fixed_costs + k × sellable_qty) / (sellable_qty × (1 − c / 100))
```

### Rounding

- `sellable_qty` is held at 4 decimal places during calculation.
- Money outputs are rounded to 2 decimals at the end, never mid-chain.
- `net_per_kg` and `break_even_p` are rounded to 2 decimals.
- Quantity, wastage and channel labels are echoed back for display and traceability.

### Guards

| Condition | Result |
| --- | --- |
| `Q <= 0` | 400 "The listing has no sellable quantity." |
| `w >= 100` | 400 (and schema 422 for the field) |
| `sellable_qty <= 0` after wastage | 400 "Wastage leaves no sellable quantity." |
| `c >= 100` | 400 / 422 |
| `p <= 0` | 400 "The retail price must be greater than zero." |
| Both price paths supplied | 400 |
| Reference belongs to another crop | 400 |
| Reference deactivated | 400 |

A negative `net_return` is returned as-is. It is never clamped to zero, because a loss is
decision-relevant information. The UI renders it as "Loss of ₹…".

---

## 3. Provenance attached to every response

| Field | Value |
| --- | --- |
| `provenance` | `ESTIMATE` (constant) |
| `price_provenance` | `VERIFIED_REFERENCE` or `USER_ENTERED` |
| `price_source_label` | `Verified retail reference: <source name>` or `Your declared retail price` |
| `reference_source_name`, `reference_observed_on` | Present only for a verified reference |
| `assumptions[]` | Human-readable list of every modelling choice |
| `disclaimer` | "This is an estimate for planning only. It is not a market quotation, a guaranteed price, or a promise that anyone will buy the produce." |

Assumptions always state:

1. All values are calculated from the figures entered; nothing is fetched or assumed.
2. The sellable quantity and the wastage deduction.
3. The exact price and its source, plus observation date when cited.
4. Packaging is charged per kg on the sellable quantity.
5. Commission is charged on gross revenue.
6. Transport, marketing, labour and other costs are treated as fixed for the lot.
7. No mandi fee, GST, platform fee, or spoilage beyond the stated wastage is assumed.
8. If the result is a loss, an explicit sentence says so.

---

## 4. Worked example (live response)

Inputs: `Q = 5 kg`, `w = 10%`, `p = 40 ₹/kg` (farmer-entered), `k = 2 ₹/kg`,
transport 50, marketing 20, labour 10, other 0, `c = 5%`.

```
sellable_qty   = 5 × 0.90            = 4.50 kg
gross_revenue  = 40 × 4.50           = 180.00
packaging_cost = 2 × 4.50            = 9.00
commission_amt = 180 × 0.05          = 9.00
fixed_costs    = 50 + 20 + 10 + 0    = 80.00
total_expenses = 9 + 9 + 80          = 98.00
net_return     = 180 − 98            = 82.00
net_per_kg     = 82 / 4.50           = 18.22
break_even_p   = (80 + 2×4.50) / (4.50 × 0.95)
               = 89 / 4.275          = 20.82
```

The live API returned exactly `sellable 4.5`, `gross 180`, `expenses 98`, `net 82`,
`net/kg 18.22`, `break-even 20.82`.

### Why break-even excludes packaging from the numerator differently

Break-even asks: at what retail price does net return become zero, given fixed costs, packaging
per kg and commission on revenue? Setting `p·s − k·s − c·p·s − F = 0` and solving gives
`p = (F + k·s) / (s·(1 − c))`, which is the formula above. Packaging scales with quantity, not
with price, so it sits in the numerator.

---

## 5. What the estimate deliberately does not model

- Mandi/APMC commission, GST, marketplace commission beyond the entered percentage.
- Spoilage during transport beyond the stated wastage.
- Working-capital cost, depreciation, family labour that is not paid.
- Demand, price realisation risk, or the probability that anyone buys at `p`.

These omissions are stated in the assumptions and disclaimer rather than silently modelled.
