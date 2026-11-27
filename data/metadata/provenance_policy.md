# Data Governance & Provenance Policy — ANVAYA NOVA

**Document Reference:** `data/metadata/provenance_policy.md`  
**Applicability:** All data files, API schemas, AI models, and database records across the ANVAYA NOVA platform.  
**Effective Date:** November 12, 2026  

---

## 1. Core Principles

1. **Truth in Agriculture:**  
   Agricultural data directly impacts farmers' livelihood, fair pricing, and institutional trust. ANVAYA NOVA strictly forbids fabricating market prices, inventing unverified quality grades, or misleading users regarding what AI models can and cannot observe.

2. **Epistemological Boundary Between Sensors and Computer Vision:**  
   - **Computer Vision (RGB):** Measures external surface features (color distribution, visible defect percentage, contour sizing when calibrated).  
   - **Hardware Scales / Weighbridges:** Measure payload mass ($\text{kg}$). Computer vision CANNOT measure weight.  
   - **Refractometers:** Measure Total Soluble Solids ($^\circ\text{Bx}$). Computer vision CANNOT measure Brix.  
   - **Penetrometers:** Measure flesh resistance ($\text{kg/cm}^2$). Computer vision CANNOT measure internal firmness.  
   - **Chemical Chromatography (GC-MS / HPLC):** Measures pesticide residue (ppm). Computer vision CANNOT detect chemical residues.

---

## 2. Mandatory Provenance Attributes

Every JSON file, schema instance, and database row must specify:
1. `source_name`: Official contributing agency or module.
2. `source_url`: Verifiable URL or schema identifier.
3. `collected_at`: ISO 8601 timestamp of local ingestion.
4. `published_at`: ISO 8601 date or timestamp of official external publication.
5. `provenance_type`: Must be one of five supported types:
   - `REAL_DATA`: Empirical telemetry from physical instruments, official gazettes, or verified API endpoints.
   - `SIMULATED_DATA`: Synthetic data created for offline testing and UI demonstration.
   - `AI_PREDICTION`: Machine learning inferences (e.g., YOLO bounding boxes, color segmentation).
   - `USER_ENTERED_DATA`: Declarative inputs submitted by farmers, traders, or packhouse staff pending verification.
   - `UNAVAILABLE_DATA`: Explicit placeholder for absent, offline, or unmeasured telemetry to prevent false assumptions.
6. `verification_status`: Must be one of `VERIFIED_OFFICIAL`, `VERIFIED_RESEARCH`, `EXPERIMENTAL_PROTOTYPE`, `PENDING_VERIFICATION`, or `UNVERIFIED`.
7. `unit`: Measurement unit where applicable (e.g., `mm`, `deg_C`, `percent`, `INR_per_quintal`).

---

## 3. Strict Separation of Grading Tiers

- **Tier 1 (Statutory):** AGMARK (Fruits & Vegetables Rules, 2004) — Extra Class, Class I, Class II.
- **Tier 2 (Research):** ICAR-IIHR / CSIR-CFTRI — Ripeness color stages 1 through 6, post-harvest chilling injury thresholds (<10°C).
- **Tier 3 (Experimental):** ANVAYA Prototype Sandbox — Bounding box confidence heuristics, composite freshness scores. **Never present experimental prototype thresholds as statutory AGMARK grades.**

