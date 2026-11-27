# PHASE D — PROCESSING CALCULATION RULES

**Project:** ANVAYA NOVA
**Date:** 2026-11-18
**Label:** ESTIMATE

## Formula

```
usable_raw       = raw_material_quantity_kg * (1 - wastage_pct / 100)
finished_qty     = usable_raw * conversion_ratio          (only if ratio supplied)
raw_material_cost = raw_material_cost_total
processing_expenses = processing + labour + electricity + packaging + transport + other
total_investment = raw_material_cost + processing_expenses
gross_revenue    = finished_qty * selling_price_per_kg    (only if price supplied)
net_return       = gross_revenue - total_investment
net_return_per_kg = net_return / finished_qty
break_even_price_per_kg = total_investment / finished_qty
estimated_wastage_quantity_kg = raw_material_quantity_kg * wastage_pct / 100
```

## Guards
- raw_material_quantity_kg > 0 (else 422).
- 0 <= wastage_pct < 100 (else 422).
- conversion_ratio, if supplied, in (0, 10].
- all costs non-negative.
- selling_price_per_kg, if supplied, > 0.

## Missing data
- If conversion_ratio is not supplied, finished_quantity_kg, gross_revenue, net_return,
  net_return_per_kg and break_even_price_per_kg are null and conversion_ratio_status is
  PENDING_VERIFICATION. Raw-material and processing costs are still reported.
- If selling_price_per_kg is not supplied, revenue fields are null.
- Losses (negative net_return) are preserved and flagged in assumptions.

## Assumptions echoed
Every response includes an `assumptions` list describing each input and its status, plus a
disclaimer stating the result is an ESTIMATE.
PY