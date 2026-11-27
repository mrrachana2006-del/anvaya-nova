# ANVAYA PHASE 4 — API DOCUMENTATION

**Base prefix:** `/api/v1/decision-support`
**Auth:** Farmer role only (Bearer JWT). Buyer/admin receive 403; unauthenticated receive 401.
**Last verified:** 2026-11-27

All endpoints return honest empty/pending states when verified data is unavailable. No price, cost,
yield, conversion ratio or industry is fabricated.

---

## Endpoint summary

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/storage/{crop_id}` | Storage conditions from verified knowledge + the farmer's own storage records; pending fields listed |
| GET | `/harvesting/{crop_id}` | Harvesting guidance; currently `PENDING_VERIFICATION` for all 11 crops |
| GET | `/quality/{crop_id}?analysis_id=...` | The farmer's own AI/farmer grade counts with source labels and internal-quality limits |
| GET | `/value-addition/{crop_id}` | Crop products, verification status, unavailable ratios/costs |
| GET | `/industries/{crop_id}` | Verified/demo industry counts, active requirements, matches or honest empty message |
| POST | `/profit-comparison/{crop_id}` | Raw sale vs storage vs value addition using observed market modal price + entered costs |

---

## A. Storage Advisor

`GET /api/v1/decision-support/storage/{crop_id}`

Response fields:

| Field | Type | Notes |
| --- | --- | --- |
| `crop_id`, `crop_name` | string | |
| `verification_status` | string | Section-level provenance |
| `temperature_parameters` | array | Verified numeric parameters only |
| `relative_humidity_percent` | number/null | Null when unverified |
| `storage_duration_days` | any/null | Null when unverified (tomato is null) |
| `handling_precautions`, `risks` | string[] | |
| `farmer_records` | array | The caller's own storage records |
| `pending_fields` | string[] | Fields with no verified source |
| `sources` | array | Citations |
| `disclaimer` | string | |

Only verified temperature/humidity fields are treated as present; they are never listed as pending.

---

## B. Harvesting Advisor

`GET /api/v1/decision-support/harvesting/{crop_id}`

Response fields: `crop_id`, `crop_name`, `verification_status`, `maturity_indicators`, `methods`,
`precautions`, `initial_handling`, `pending_fields`, `sources`, `disclaimer`.

**Current result:** `PENDING_VERIFICATION` for all 11 crops. No harvest date or maturity threshold is
invented.

---

## C. Quality Decision Support

`GET /api/v1/decision-support/quality/{crop_id}?analysis_id=123`

- `analysis_id` is optional. When omitted, the latest analysis owned by the caller for that crop is
  auto-linked.
- Another farmer's analysis returns 404.
- Response: `analysis_id`, `analysis_code`, `crop_id`, `source`, `grade_counts` (A/B/C/reject),
  `grade_source_label`, `external_quality_note`, `internal_quality_note`, `advice`, `provenance`.
- The response states that AI grading is an experimental tomato pilot and that RGB imagery cannot
  establish internal quality, Brix, firmness, residues or microbial contamination.

**Current live DB:** 0 quality analyses, so the honest empty state is returned until an analysis is
run.

---

## D. Value Addition

`GET /api/v1/decision-support/value-addition/{crop_id}`

Response fields: `crop_id`, `crop_name`, `verification_status`, `products`, `pending_fields`,
`calculator_available`, `disclaimer`.

- Tomato products are `VERIFIED_OFFICIAL`.
- Conversion ratios, yields and processing costs are unavailable by design and listed as pending.
- `calculator_available: true` points to the existing Value Addition tab calculator.

---

## E. Industry Matching

`GET /api/v1/decision-support/industries/{crop_id}`

Response fields: `crop_id`, `verified_industry_count`, `demonstration_industry_count`,
`active_requirements_count`, `matches`, `message`, `disclaimer`.

- Only active requirements are considered.
- Demonstration industries are counted separately and never presented as verified.
- **Current live DB:** 0 verified industries, 1 `[DEMO]` industry, 0 requirements → honest empty
  message.

---

## F. Profit Comparison

`POST /api/v1/decision-support/profit-comparison/{crop_id}`

### Request

```json
{
  "quantity_kg": 100,
  "state": "Karnataka",
  "storage_cost_total": 300,
  "handling_cost_total": 0,
  "packaging_cost_total": 0,
  "processing_cost_total": 0,
  "transport_cost_total": 200,
  "expected_future_price_per_kg": 40,
  "conversion_ratio": null,
  "value_addition_selling_price_per_kg": null
}
```

| Field | Required | Constraint |
| --- | --- | --- |
| `quantity_kg` | yes | > 0, <= 1,000,000 |
| `state` | no | Used for market context/filtering |
| `storage_cost_total` | no | >= 0, default null; required for a storage estimate |
| `handling_cost_total` | no | >= 0, default 0 |
| `packaging_cost_total` | no | >= 0, default 0 |
| `processing_cost_total` | no | >= 0, default null; required for a value-addition estimate |
| `transport_cost_total` | no | >= 0, default null; added to every scenario when supplied |
| `expected_future_price_per_kg` | no | > 0; required for the storage option |
| `conversion_ratio` | no | > 0, <= 10; required for value addition |
| `value_addition_selling_price_per_kg` | no | > 0; required for value addition |

### Response

Top-level fields: `crop_id`, `quantity_kg`, `observation_date`, `unit`, `price_basis`, `raw_sale`,
`storage`, `value_addition`, `missing_information`, `disclaimer`.

Each option contains:

- `status`: `ESTIMATED` or `INSUFFICIENT_DATA`
- `gross_revenue`
- `expenses`
- `estimated_net`
- assumptions / market context as applicable

### Unit handling (important)

AGMARKNET observes prices in **INR per quintal**. The service converts to **INR per kilogram**
(`1 quintal = 100 kg`) before any comparison. Responses declare:

- `unit: "INR"`
- `price_basis`: explanation of the conversion
- `raw_sale.market_context`: market, district, state, source

### Verified example (2026-11-27)

100 kg tomato, Karnataka, storage 300, transport 200, expected future price 40/kg.
Observed modal price 3,500 INR/quintal at Ramanagara APMC, observation date 2026-11-18.

| Option | Gross | Expenses | Estimated net |
| --- | --- | --- | --- |
| Raw sale | 3,500 | 200 | 3,300 |
| Store and sell | 4,000 | 500 | 3,500 |
| Value addition | — | — | `INSUFFICIENT_DATA` |

Missing information reported: `conversion_ratio_and_value_addition_selling_price`.

### Guarantees

- Gross revenue and estimated net are separate.
- Missing inputs produce `INSUFFICIENT_DATA` for that option, never an invented value.
- An omitted storage cost is **not** treated as zero; the storage option is `INSUFFICIENT_DATA`
  and `storage_cost_total` is listed in `missing_information`. An explicit `0` is accepted as a
  farmer-declared zero cost.
- An omitted processing cost similarly makes the value-addition option `INSUFFICIENT_DATA`.
- Future price is a farmer-entered assumption, not a prediction.
- Net excludes unlisted costs and is not guaranteed profit.
- Unknown crops return 404 rather than an empty comparison.

---

## Errors

| Code | Meaning |
| --- | --- |
| 401 | Unauthenticated |
| 403 | Authenticated but not a farmer |
| 404 | Unknown crop, or quality analysis not owned by caller |
| 422 | Invalid quantity/cost/percentage/conversion ratio |

---

## Known limitations

- Harvesting guidance is `PENDING_VERIFICATION` for all 11 crops.
- Only tomato has verified storage research and official value-addition products.
- No verified industries exist; matching remains empty until real data is added.
- Value-addition conversion ratios/costs remain unavailable by design.
- Market observations are historical (`LATEST_AVAILABLE`), never real-time.
