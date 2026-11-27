# ANVAYA NOVA — Agricultural Data Foundation Repository

This directory (`data/`) contains the foundational schemas, scientific crop reference master files, statutory grading standards, post-harvest handling specifications, value-addition processing parameters, and market telemetry definitions for the ANVAYA NOVA platform.

---

## Directory Architecture

```
data/
├── schemas/                    # JSON Schemas (Draft 2020-12) defining data contracts
│   ├── provenance_metadata.schema.json
│   ├── crop_reference.schema.json
│   ├── grading_standard.schema.json
│   ├── post_harvest.schema.json
│   ├── market_record.schema.json
│   ├── value_addition.schema.json
│   └── lot_assessment.schema.json
├── reference/                  # Authoritative scientific & statutory standards
│   ├── crops/                  # Master crop reference files (9 crops + registry)
│   ├── grading/                # AGMARK, research baselines, and experimental heuristics
│   ├── post_harvest/           # Storage, RH, and chilling injury specifications
│   └── value_addition/         # FSSAI & CFTRI processing pathways
├── market/                     # Mandi market telemetry definitions & headers-only CSV
│   ├── README.md               # Mandi market governance policy
│   ├── data_dictionary.md      # Field-level dictionary
│   ├── agmarknet_daily_arrivals_headers.csv # Zero fake rows, headers only
│   └── source_metadata.json    # Agmarknet / OGD Data.gov.in resource definition
├── samples/                    # Verified example test fixtures
└── metadata/                   # Platform data governance & provenance policies
    ├── data_governance.json    # Machine-readable governance policy
    └── provenance_policy.md    # Epistemological boundary & provenance standards
```

---

## Epistemological Rules

1. **Provenance Types:** Every record must be tagged with one of:
   - `REAL_DATA`: Empirical telemetry from verified instruments, gazettes, or live APIs.
   - `SIMULATED_DATA`: Synthetic data for offline UI/testing.
   - `AI_PREDICTION`: Inferences from deep learning or statistical models.
   - `USER_ENTERED_DATA`: Farmer/trader self-reported values pending verification.
   - `UNAVAILABLE_DATA`: Placeholder for missing or offline sensor telemetry.
2. **Sensor vs Vision Boundary:** Computer vision evaluates surface color, blemishes, and calibrated diameter. Computer vision **cannot** measure weight, Brix, firmness, or chemical residues.
3. **No Synthetic Price Fabrication:** Market prices must reflect real physical APMC transactions or be explicitly noted as empty.

