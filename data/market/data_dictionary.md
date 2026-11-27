# Agmarknet Mandi Market Price & Arrivals — Data Dictionary

**Resource Name:** `agmarknet_daily_arrivals`  
**Governing Standard:** Agmarknet / OGD India Standard Commodity Schema  
**Target Crop (Pilot):** Tomato (*Solanum lycopersicum*)  
**Unit of Quotation:** Indian Rupee (₹) per Quintal (100 kg)  
**Unit of Volume:** Quintals (Qtl)  

---

## Field Specifications

| Column Name | Data Type | Nullable | Example Value | Description & Validation Rules |
|---|---|---|---|---|
| `state` | `VARCHAR(64)` | No | `"Karnataka"` | Name of the Indian State. Must be a valid State / UT recognized in Census of India. |
| `district` | `VARCHAR(64)` | No | `"Kolar"` | District administrative unit where the market is physically situated. |
| `market` | `VARCHAR(128)` | No | `"Kolar APMC"` | Official name of the regulated Agricultural Produce Market Committee (APMC) yard. |
| `commodity` | `VARCHAR(64)` | No | `"Tomato"` | Standardized commodity name matching the crop registry master. |
| `variety` | `VARCHAR(64)` | No | `"Hybrid"` | Specific cultivar trade group reported by the mandi (e.g. `Hybrid`, `Local/Desi`, `Shimla`, `Other`). |
| `arrival_date` | `DATE` | No | `"2026-11-12"` | Date of physical intake across market gate checkposts. Format: `YYYY-MM-DD`. Must not be a future date. |
| `min_price` | `NUMERIC(10,2)` | No | `1600.00` | Minimum recorded auction wholesale price in ₹ per Quintal. Constraint: `min_price >= 0` and `min_price <= modal_price`. |
| `max_price` | `NUMERIC(10,2)` | No | `2400.00` | Maximum recorded auction wholesale price in ₹ per Quintal. Constraint: `max_price >= modal_price`. |
| `modal_price` | `NUMERIC(10,2)` | No | `2100.00` | Most frequent (modal) transaction price in ₹ per Quintal. Constraint: `min_price <= modal_price <= max_price`. |
| `arrivals_qtl` | `NUMERIC(10,2)` | No | `3420.00` | Cumulative volume received across all checkposts for that commodity on the date in Quintals (1 Qtl = 100 kg). Constraint: `arrivals_qtl >= 0`. |
| `source_name` | `VARCHAR(128)` | No | `"Agmarknet / OGD Data.gov.in"` | Contributing agency name. |
| `source_url` | `VARCHAR(255)` | No | `"https://api.data.gov.in/resource/9ef84268-d588-465a-a308-a864a43d0070"` | Authoritative endpoint URL. |
| `collected_at` | `TIMESTAMPTZ` | No | `"2026-11-12T18:30:00Z"` | Local system ingestion timestamp. |
| `published_at` | `TIMESTAMPTZ` | Yes | `"2026-11-12T17:00:00Z"` | Mandi secretary / Agmarknet official publication timestamp. |
| `provenance_type` | `VARCHAR(32)` | No | `"REAL_DATA"` | Strict provenance enum: `REAL_DATA`, `SIMULATED_DATA`, `AI_PREDICTION`. |
| `verification_status` | `VARCHAR(32)` | No | `"VERIFIED_OFFICIAL"` | Verification enum: `VERIFIED_OFFICIAL`, `PENDING_VERIFICATION`, `UNVERIFIED`. |

---

## Validation & Anomaly Detection Rules

1. **Spread Consistency:**
   $$\text{min\_price} \le \text{modal\_price} \le \text{max\_price}$$
   Any record violating this inequality must be flagged as corrupted and excluded from downstream arbitrage algorithms.
2. **Extreme Price Fluctuation Alert:**
   If $\text{modal\_price}_t > 2.5 \times \text{modal\_price}_{t-1}$ without a corresponding $70\%$ collapse in arrivals, flag as a potential data entry clerical error pending verification.
3. **Arrival Volume Bounds:**
   Arrivals of zero ($\text{arrivals\_qtl} = 0$) indicate market holiday, bandh, or zero reporting; price quotes must be marked as nominal carry-over.

