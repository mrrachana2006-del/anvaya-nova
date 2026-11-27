# Mandi Market Data Foundation — ANVAYA NOVA

This directory manages wholesale market price quotes, arrival volumes, and historical price trajectories ingested from the official Government of India agricultural market information network.

---

## 1. Official Data Source

All mandi price telemetry is sourced from:
- **Registry:** Agmarknet (Agricultural Marketing Information Network)
- **Authorizing Body:** Directorate of Marketing & Inspection (DMI), Ministry of Agriculture & Farmers Welfare, Government of India
- **Open Data Portal:** Open Government Data (OGD) Platform India (`https://data.gov.in`)
- **API Resource ID:** `9ef84268-d588-465a-a308-a864a43d0070`
- **Permanent Endpoint:** `https://api.data.gov.in/resource/9ef84268-d588-465a-a308-a864a43d0070`

---

## 2. Strict Data Integrity Guardrails

1. **Zero Synthetic / Fake Price Generation:**
   - In accordance with Milestone 2.2 rules, **no fabricated market prices, fictitious arrival numbers, or invented trader bids are stored in this directory**.
   - Price records must reflect genuine physical APMC transactions or remain explicitly absent.
2. **Provenance Tagging:**
   - Any live ingested record is tagged `provenance_type: "REAL_DATA"`.
   - Any software demonstration data displayed on frontend mock screens is tagged `provenance_type: "SIMULATED_DATA"` and strictly sequestered from this authoritative data directory.
3. **No Embedded API Keys:**
   - API keys must never be committed to source code or git repositories.
   - Live ingestion scripts must read keys securely from the environment:
     ```bash
     export OGD_API_KEY="<YOUR_DATA_GOV_IN_API_KEY>"
     ```

---

## 3. Directory Contents

- `README.md`: This architecture and governance guide.
- `data_dictionary.md`: Complete field definitions, types, units, and validation constraints.
- `agmarknet_daily_arrivals_headers.csv`: Standardized schema CSV containing **headers only**.
- `source_metadata.json`: Machine-readable metadata describing the official OGD API resource, query parameters, licensing, and verification status.

---

## 4. Agmarknet API Verification Status

- **Status:** ✅ **VERIFIED OFFICIAL OGD RESOURCE**
- **Catalog Entry:** `Current Daily Price and Arrival of Agricultural Commodities (Agmarknet)`
- **Licensing:** National Data Sharing and Accessibility Policy (NDSAP) / Government Open Data License - India (GODL). Free commercial and analytical use with institutional attribution.
- **Verification Note:** The API endpoint was verified against the official OGD specification. Live paginated calls require a valid developer API key obtained from `https://data.gov.in`.

