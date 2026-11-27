# PHASE F — DECISION ENGINE RULES

**Project:** ANVAYA NOVA
**Date:** 2026-11-18

## Options and availability

| Option | Available when |
| --- | --- |
| Mandi sale | `current_market_price` supplied (>0) |
| B2C direct selling | `b2c_price_per_kg` supplied (>0) |
| B2B industry sale | `buyer_offer_price` supplied (>0) |
| Store and sell later | `expected_future_price_per_kg` supplied (>0) |
| Value addition | `processing_conversion_ratio` and `processing_selling_price_per_kg` supplied |

If an option lacks inputs, it is reported with `data_status = "not_enough_data"` and its
revenue fields are null. No value is fabricated.

## Formulas (reuse, no duplication)
- Mandi: gross = Q × price; expenses = transport + handling; net = gross − expenses.
- B2C: `compute_return` (Phase C/D) with wastage, packaging, commission, fixed costs.
- B2B: gross = Q × offer; expenses = transport + handling; net = gross − expenses.
- Storage: future_gross = saleable × expected_future_price; expenses = storage_cost_per_day × days
  + transport + handling; net = future_gross − expenses.
- Value addition: finished = Q × conversion_ratio; gross = finished × selling_price;
  expenses = processing_cost_per_kg × Q + transport + handling; net = gross − expenses.

## Recommendation
The option with the highest estimated net return among available options. If none available,
recommendation = "none" with an explanation. The recommendation is arithmetic over supplied
inputs, not a guarantee.

## Honesty
- No storage price appreciation, no processing premium, no yield factor is invented.
- Industry match is not a confirmed purchase.
- AI quality assessment is used only for validated crops (tomato).
- All figures labelled ESTIMATE / SCENARIO.
PY