# PHASE E — RECOMMENDATION RULES

**Project:** ANVAYA NOVA
**Date:** 2026-11-18

## Storage decision calculator formula
```
current_gross = quantity_kg * current_price_per_kg
storage_expenses = storage_cost_per_day * storage_duration_days + transport_cost + handling_cost
saleable = quantity_kg * (1 - wastage_pct/100)
if expected_future_price_per_kg supplied:
    future_gross = saleable * expected_future_price_per_kg
    net_return = future_gross - storage_expenses
    break_even_future_price = storage_expenses / saleable
    difference_vs_sell_now = net_return - current_gross
```

## Guards
- quantity_kg > 0; current_price_per_kg > 0.
- 0 <= wastage_pct < 100.
- storage_duration_days 0..365; costs non-negative.

## Missing data
- If expected_future_price_per_kg is not supplied, future revenue, net return, break-even and
  difference are null; scenario_note reports incomplete.
- No future market price is predicted; farmer-entered expected price is labelled USER_ENTERED.
- Losses preserved and flagged.

## Assumptions echoed
Every response includes assumptions list and disclaimer. Provenance = ESTIMATE.
PY