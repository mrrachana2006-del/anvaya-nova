# ANVAYA NOVA — Grading Standards Reference Directory

This directory enforces a strict epistemological separation between **official statutory standards**, **scientific research reference values**, and **project experimental software heuristics**.

---

## Standards Hierarchy & Taxonomy

```
                          Agricultural Grading Standards
                                        │
         ┌──────────────────────────────┼──────────────────────────────┐
         │                              │                              │
    Tier 1: STATUTORY              Tier 2: RESEARCH              Tier 3: EXPERIMENTAL
 (Official Gazette / APMC)     (ICAR-IIHR / CSIR-CFTRI)     (ANVAYA Prototype Sandbox)
         │                              │                              │
 ├── official_agmark_standards.json ├── research_reference_standards.json ├── project_experimental_thresholds.json
```

### 1. Tier 1: Official Statutory Standards (`official_agmark_standards.json`)
- **Authority:** Directorate of Marketing & Inspection (DMI), Ministry of Agriculture & Farmers Welfare, Government of India.
- **Legal Basis:** *Fruits and Vegetables Grading and Marking Rules, 2004* (amended) under the *Agricultural Produce (Grading and Marking) Act, 1937*.
- **Classification:** Extra Class, Class I, Class II.
- **Enforceability:** Legally binding standard used across national APMC yards and official dispute resolution.
- **Provenance Tag:** `REAL_DATA` | `VERIFIED_OFFICIAL`

### 2. Tier 2: Scientific Research Reference Values (`research_reference_standards.json`)
- **Authority:** ICAR - Indian Institute of Horticultural Research (IIHR), Bengaluru & USDA Agricultural Marketing Service.
- **Scientific Basis:** Physiological maturity stages (Stages 1 through 6), firmness correlation curves, and cultivar-specific packing dimensions for South Indian hybrids (Arka Rakshak, Shivam, Vaishnavi).
- **Enforceability:** Non-statutory scientific advisory benchmarks for packhouse operators and cold-storage managers.
- **Provenance Tag:** `REAL_DATA` | `VERIFIED_RESEARCH`

### 3. Tier 3: Project Experimental Thresholds (`project_experimental_thresholds.json`)
- **Authority:** ANVAYA NOVA Internal Agritech Sandbox.
- **Purpose:** Engineering thresholds for testing Computer Vision bounding-box inferences, automated UI score meters, and synthetic trade routing.
- **Classification:** Grade A, Grade B, Grade C, Reject.
- **Strict Guardrail:** **NEVER** present or advertise these thresholds to farmers or institutional buyers as official AGMARK standards or FSSAI certifications.
- **Provenance Tag:** `SIMULATED_DATA` | `EXPERIMENTAL_PROTOTYPE`

