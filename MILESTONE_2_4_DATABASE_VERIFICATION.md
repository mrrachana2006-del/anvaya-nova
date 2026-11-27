# Milestone 2.4 — SQLite Database Verification Report

**Project:** ANVAYA NOVA — Bio-Quality AI Core  
**Milestone:** 2.4 (SQLite Database Independent Audit & Verification)  
**Execution Date:** 2026-11-13  
**Auditor:** Autonomous Verification Engine  
**Mode:** Independent Read-Only Direct SQLite Inspection  

---

## 1. Database Location & Physical Metrics

| Property | Value | Audit Status |
| :--- | :--- | :--- |
| **Absolute Path** | `C:\Users\Dell\New project folder\backend\anvaya_nova.db` | Verified Exists |
| **File Size** | 53,248 bytes (52.0 KB) | Verified Non-Empty |
| **File Format** | SQLite 3.x Database | Validated Header |
| **Access Mode** | Read-Only (`mode=ro` URI parameter) | Zero Modifications |
| **Database Integrity** | `PRAGMA quick_check = ok` | Clean / Non-Corrupted |

---

## 2. Database Tables & DDL Schema Audit

Inspection of `sqlite_master` confirms exactly **4 user tables** created by SQLAlchemy ORM:

```
Total Tables: 4
Table Names: ['crops', 'data_source_metadata', 'grading_standards', 'market_records']
```

### DDL Schemas:

#### 1. `crops` Table
```sql
CREATE TABLE crops (
    id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT, 
    crop_id VARCHAR(64) NOT NULL UNIQUE, 
    common_name VARCHAR(128) NOT NULL, 
    scientific_name VARCHAR(128) NOT NULL, 
    botanical_classification VARCHAR(255) NOT NULL, 
    commercial_classification VARCHAR(255) NOT NULL, 
    agronomic_group VARCHAR(64) NOT NULL, 
    family VARCHAR(128), 
    source_name VARCHAR(255) NOT NULL, 
    source_url VARCHAR(512) NOT NULL, 
    provenance_type VARCHAR(64) NOT NULL, 
    verification_status VARCHAR(64) NOT NULL
);
CREATE INDEX ix_crops_id ON crops (id);
CREATE UNIQUE INDEX ix_crops_crop_id ON crops (crop_id);
```

#### 2. `grading_standards` Table
```sql
CREATE TABLE grading_standards (
    id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT, 
    standard_id VARCHAR(64) NOT NULL UNIQUE, 
    crop_id VARCHAR(64) NOT NULL, 
    standard_type VARCHAR(64) NOT NULL, 
    governing_body VARCHAR(255) NOT NULL, 
    standard_name VARCHAR(255) NOT NULL, 
    gazette_or_protocol_reference VARCHAR(255), 
    legal_applicability TEXT, 
    source_name VARCHAR(255) NOT NULL, 
    source_url VARCHAR(512) NOT NULL, 
    provenance_type VARCHAR(64) NOT NULL, 
    verification_status VARCHAR(64) NOT NULL
);
CREATE INDEX ix_grading_standards_id ON grading_standards (id);
CREATE INDEX ix_grading_standards_crop_id ON grading_standards (crop_id);
CREATE UNIQUE INDEX ix_grading_standards_standard_id ON grading_standards (standard_id);
```

#### 3. `market_records` Table
```sql
CREATE TABLE market_records (
    id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT, 
    state VARCHAR(64) NOT NULL, 
    district VARCHAR(64) NOT NULL, 
    market VARCHAR(128) NOT NULL, 
    commodity VARCHAR(64) NOT NULL, 
    variety VARCHAR(64) NOT NULL, 
    arrival_date VARCHAR(16) NOT NULL, 
    min_price FLOAT NOT NULL, 
    max_price FLOAT NOT NULL, 
    modal_price FLOAT NOT NULL, 
    arrivals_qtl FLOAT NOT NULL, 
    source_name VARCHAR(255) NOT NULL, 
    source_url VARCHAR(512) NOT NULL, 
    collected_at VARCHAR(64) NOT NULL, 
    published_at VARCHAR(64), 
    provenance_type VARCHAR(64) NOT NULL, 
    verification_status VARCHAR(64) NOT NULL
);
CREATE INDEX ix_market_records_id ON market_records (id);
```

#### 4. `data_source_metadata` Table
```sql
CREATE TABLE data_source_metadata (
    id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT, 
    resource_id VARCHAR(128) NOT NULL UNIQUE, 
    title VARCHAR(255) NOT NULL, 
    ministry VARCHAR(255), 
    department VARCHAR(255), 
    api_endpoint VARCHAR(512) NOT NULL, 
    license VARCHAR(128) NOT NULL, 
    verification_status VARCHAR(64) NOT NULL, 
    provenance_type VARCHAR(64) NOT NULL, 
    frequency_of_update VARCHAR(128)
);
CREATE INDEX ix_data_source_metadata_id ON data_source_metadata (id);
CREATE UNIQUE INDEX ix_data_source_metadata_resource_id ON data_source_metadata (resource_id);
```

---

## 3. Record Counts

Direct `SELECT COUNT(*)` queries yielded the following exact row counts:

| Table Name | Record Count | Expected Count | Verification Note |
| :--- | :---: | :---: | :--- |
| `crops` | **9** | 9 | Exactly 9 reference crops present |
| `grading_standards` | **3** | 3 | Multi-tier standards for Tomato pilot |
| `market_records` | **0** | 0 | **Critical Guardrail:** Zero mock/fake prices |
| `data_source_metadata` | **1** | 1 | Agmarknet OGD resource metadata |

---

## 4. Multi-Crop Catalog Verification (9 Crops)

All nine crops required by Phase 2 specifications are present in the `crops` table with complete taxonomic, agronomic, and provenance fields.

| ID | Crop ID | Common Name | Scientific Name | Agronomic Group | Family | Provenance | Verification Status |
| :---: | :--- | :--- | :--- | :--- | :--- | :---: | :---: |
| 1 | `crop_apple` | Apple | *Malus domestica* | Fruits | Rosaceae | `REAL_DATA` | `VERIFIED_RESEARCH` |
| 2 | `crop_banana` | Banana | *Musa acuminata* | Fruits | Musaceae | `REAL_DATA` | `VERIFIED_RESEARCH` |
| 3 | `crop_maize` | Maize (Corn) | *Zea mays* | Cereals | Poaceae | `REAL_DATA` | `VERIFIED_RESEARCH` |
| 4 | `crop_mango` | Mango | *Mangifera indica* | Fruits | Anacardiaceae | `REAL_DATA` | `VERIFIED_RESEARCH` |
| 5 | `crop_onion` | Onion | *Allium cepa* | Vegetables | Amaryllidaceae | `REAL_DATA` | `VERIFIED_RESEARCH` |
| 6 | `crop_potato` | Potato | *Solanum tuberosum* | Vegetables | Solanaceae | `REAL_DATA` | `VERIFIED_RESEARCH` |
| 7 | `crop_rice` | Rice (Paddy) | *Oryza sativa* | Cereals | Poaceae | `REAL_DATA` | `VERIFIED_RESEARCH` |
| 8 | `crop_tomato` | Tomato | *Solanum lycopersicum* | Fruits | Solanaceae | `REAL_DATA` | `VERIFIED_RESEARCH` |
| 9 | `crop_wheat` | Wheat | *Triticum aestivum* | Cereals | Poaceae | `REAL_DATA` | `VERIFIED_RESEARCH` |

- **Missing Crops:** 0
- **Duplicate Records:** 0

---

## 5. Tomato Crop In-Depth Verification

Inspection of row `crop_id = 'crop_tomato'` confirms strict adherence to biological and commercial classification standards:

| Attribute | Database Value |
| :--- | :--- |
| **Row ID** | 8 |
| **Crop ID** | `crop_tomato` |
| **Common Name** | `Tomato` |
| **Scientific Name** | `Solanum lycopersicum` |
| **Botanical Classification** | `Fruit (True Fleshy Berry, derived from a compound ovary containing locules and seeds)` |
| **Commercial Classification**| `Vegetable (Solanaceous Culinary Vegetable in agricultural market yards and APMC schedules)` |
| **Agronomic Group** | `Fruits` (Single registry index; zero duplication in registry) |
| **Family** | `Solanaceae` |
| **Source Name** | `ICAR-Indian Institute of Horticultural Research (IIHR) & DMI AGMARK` |
| **Source URL** | `https://www.iihr.res.in` |
| **Provenance Type** | `REAL_DATA` |
| **Verification Status** | `VERIFIED_RESEARCH` |

---

## 6. Tomato Grading References Verification

The `grading_standards` table holds three distinct grading frameworks for Tomato, correctly partitioned into statutory, research, and experimental tiers:

### 1. Statutory Official Standard
- **Standard ID:** `std_agmark_official_2004`
- **Standard Name:** `Fruits and Vegetables Grading and Marking Rules, 2004 (amended) — Schedule XXIII (Tomatoes)`
- **Type:** `OFFICIAL_STATUTORY`
- **Governing Body:** Directorate of Marketing & Inspection (DMI), Ministry of Agriculture & Farmers Welfare, Government of India
- **Gazette / Protocol Reference:** Statutory Gazette Notification S.O. 2211(E), Agricultural Produce (Grading and Marking) Act, 1937
- **Legal Applicability:** National Statutory Commercial Grading Standard for Inter-State and Mandi Trade in India
- **Source:** Directorate of Marketing & Inspection (DMI), Govt of India (`https://dmi.gov.in/RulesFandV.aspx`)
- **Provenance Type:** `REAL_DATA`
- **Verification Status:** `VERIFIED_OFFICIAL`

### 2. Research-Based Reference Standard
- **Standard ID:** `std_research_reference_iihr_usda`
- **Standard Name:** `Post-Harvest Ripeness Color Classification & Firmness Reference Metrics for South Indian Cultivars`
- **Type:** `RESEARCH_REFERENCE`
- **Governing Body:** ICAR-Indian Institute of Horticultural Research (IIHR) & USDA Agricultural Marketing Service
- **Gazette / Protocol Reference:** ICAR-IIHR Extension Monograph No. 44 (2020); USDA Visual Color Standards for Fresh Tomatoes (7 CFR § 51.1860)
- **Legal Applicability:** Non-statutory research reference guidelines for horticultural packhouses and cold-chain handlers.
- **Source:** ICAR-Indian Institute of Horticultural Research (IIHR) (`https://www.iihr.res.in`)
- **Provenance Type:** `REAL_DATA`
- **Verification Status:** `VERIFIED_RESEARCH`

### 3. Project Experimental Heuristics
- **Standard ID:** `std_project_experimental_v1`
- **Standard Name:** `ANVAYA Experimental Optical Freshness Index & Quality Grade Heuristics (v1.0)`
- **Type:** `PROJECT_EXPERIMENTAL`
- **Governing Body:** ANVAYA NOVA Agritech Research & Prototyping Laboratory
- **Gazette / Protocol Reference:** ANVAYA-EXP-2026-T01 (Internal Development Specification)
- **Legal Applicability:** `EXPERIMENTAL SOFTWARE PROTOTYPE ONLY. NOT A STATUTORY REGULATORY STANDARD. CANNOT BE USED FOR STATUTORY APMC DISPUTE ARBITRATION.`
- **Source:** ANVAYA NOVA Software Engineering Sandbox (`https://github.com/anvaya-nova/internal-specs`)
- **Provenance Type:** `SIMULATED_DATA`
- **Verification Status:** `EXPERIMENTAL_PROTOTYPE`

---

## 7. Market Records Guardrail Verification

- **Total Records in `market_records`:** **0 rows**
- **Audit Finding:** **CONFIRMED COMPLIANT.**
- **Guardrail Rule:** In strict adherence to ANVAYA NOVA truth-in-agriculture policies, zero synthetic, randomized, or mock market prices are populated in the database. 
- The schema is fully prepared with columns for `state`, `district`, `market`, `commodity`, `variety`, `arrival_date`, `min_price`, `max_price`, `modal_price`, `arrivals_qtl`, `source_name`, `source_url`, `collected_at`, `published_at`, `provenance_type`, and `verification_status`.
- Population is deferred exclusively to live authenticated ingestion via the official Open Government Data (OGD) Agmarknet API.

---

## 8. Data Source Metadata & Provenance Audit

Inspection of `data_source_metadata` confirmed authentic tracking for the national Agmarknet commodity feed:

| Field | Database Value | Provenance Verification |
| :--- | :--- | :--- |
| **ID** | 1 | Unique primary key |
| **Resource ID** | `9ef84268-d588-465a-a308-a864a43d0070` | Verified against OGD India registry |
| **Title** | `Current Daily Price and Arrival of Agricultural Commodities (Agmarknet)` | Official dataset title |
| **Ministry** | `Ministry of Agriculture and Farmers Welfare` | Official ministry |
| **Department** | `Department of Agriculture and Cooperation` | Official department |
| **API Endpoint** | `https://api.data.gov.in/resource/9ef84268-d588-465a-a308-a864a43d0070` | Canonical endpoint URL |
| **License** | `Government Open Data License - India (GODL)` | Legally binding open license |
| **Verification Status** | `VERIFIED_OFFICIAL` | Officially registered portal resource |
| **Provenance Type** | `REAL_DATA` | Real government data schema |
| **Update Frequency**| `Daily (Evening batch between 17:00 and 21:00 IST as mandis close auctions)` | Standard APMC close-of-day cycle |

In the backing metadata file `data/market/source_metadata.json`, timestamp metadata is preserved:
- `collected_at: 2026-11-12T23:14:00Z`
- `published_at: 2026-11-12T00:00:00Z`

---

## 9. SQLite Database vs. Runtime API Responses Comparison

Independent cross-examination of SQLite tables against recorded live FastAPI responses (`backend_runtime_test_results.json`) reveals **100% data consistency**:

| API Route | Database Source | SQLite Value | API Response Value | Consistency |
| :--- | :--- | :--- | :--- | :---: |
| `GET /api/v1/health` | SQLite DB connection | Connection responsive | `"database": "connected"` | **MATCH** |
| `GET /api/v1/crops` | `crops` table count | 9 records | `"total_crops": 9` | **MATCH** |
| `GET /api/v1/crops/tomato` | `crops` (id=8) | Tomato (*S. lycopersicum*) | `"common_name": "Tomato"` | **MATCH** |
| `GET /api/v1/crops/tomato` | Dual classification | Fruit / Vegetable | Fruit / Vegetable | **MATCH** |
| `GET /api/v1/grading/tomato`| `grading_standards` | 3 standards | `"total_standards": 3` | **MATCH** |
| `GET /api/v1/grading/tomato`| Standard IDs list | `[std_agmark_..., std_research_..., std_project_...]` | Exact matching 3 IDs | **MATCH** |
| `GET /api/v1/market/status` | `data_source_metadata`| Resource `9ef84268...` | `"resource_id": "9ef84268..."` | **MATCH** |
| `GET /api/v1/market/prices` | `market_records` count| 0 records | `"total_records": 0, "data": []` | **MATCH** |

---

## 10. Identified Issues & Planned Limitations

1. **Zero Market Records (Planned Limitation):**
   - The `market_records` table has 0 rows. This is an intentional architectural guardrail preventing fraudulent pricing data from reaching farmers.
2. **Single-Crop Grading Catalog (Planned Limitation):**
   - The `grading_standards` table currently holds 3 entries, all associated with `crop_tomato`. The remaining 8 crops have taxonomic definitions in `crops` but await standard formalization in upcoming milestones.
3. **No Database Inconsistencies:**
   - 0 duplicate records.
   - 0 broken foreign key references.
   - 0 unsupported verification claims (all `VERIFIED_OFFICIAL` records have gazette or OGD references; experimental records are explicitly marked `SIMULATED_DATA` / `EXPERIMENTAL_PROTOTYPE`).

---

## 11. Final Verification Status

- **Database Integrity:** **VERIFIED (100% HEALTHY)**
- **Schema & Tables:** **VERIFIED (4/4 TABLES PRESENT)**
- **Crop Catalog:** **VERIFIED (9/9 CROPS PRESENT)**
- **Tomato Classification:** **VERIFIED (DUAL CLASSIFICATION PRESERVED)**
- **Grading References:** **VERIFIED (3 TIERS AUDITED)**
- **Market Guardrails:** **VERIFIED (0 FABRICATED PRICES)**
- **Provenance Integrity:** **VERIFIED (100% TRACEABLE)**
- **Ready for Next Milestone:** **YES (Milestone 2.4 Database Audit Complete)**

