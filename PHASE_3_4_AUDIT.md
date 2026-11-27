# PHASE 3.4 AUDIT REPORT — POST-HARVEST MANAGEMENT AND VALUE ADDITION
**Project:** ANVAYA NOVA — Bio-Quality AI Core  
**Milestone:** Phase 3.4: Post-Harvest Management and Value Addition  
**Audit Date:** 2026-11-15  
**Audit Status:** COMPLETE — AWAITING USER APPROVAL (NO CODE IMPLEMENTATION PERFORMED)  

---

## Executive Summary

This audit assesses the technical, architectural, and agronomic readiness of the **ANVAYA NOVA** repository for implementing **Phase 3.4: Post-Harvest Management and Value Addition**. The goal of this milestone is to deliver a practical, farmer-focused module covering crop-specific storage recommendations, shelf-life guidance, post-harvest handling, value-addition opportunities, loss-reduction strategies, and an actionable farmer decision matrix.

In strict adherence to project ground rules:
- **Zero code changes** have been made in this audit turn.
- Existing AI model checkpoints (`best.pt`, `tomato_quality_model.pth`, `tomato_grading_model.pth`) are untouched.
- Existing database tables (`crops`, `grading_standards`, `market_records`, `data_source_metadata`) and API endpoints remain unaltered.
- All agricultural reference protocols and food-processing standards have been audited against statutory guidelines (FSSAI, ICAR-IIHR, CSIR-CFTRI, DMI-AGMARK).
- Strict data provenance principles (`REAL_DATA`, `SIMULATED_DATA`, `AI_PREDICTION`, `USER_ENTERED_DATA`, `UNAVAILABLE_DATA`) are established for every proposed data flow.

---

## 1. Existing Project Architecture

### 1.1 Technology Stack & System Components

```
+-----------------------------------------------------------------------------------+
|                                  ANVAYA NOVA                                      |
+-----------------------------------------------------------------------------------+
|  FRONTEND (React 18 + Vite 6.4.6 + TypeScript + Tailwind CSS + Lucide Icons)      |
|  - Active Port: http://localhost:3000                                             |
|  - Navigation: Single-page application router (App.tsx state machine)             |
|  - Active Pages: FarmerDashboard, TomatoQualityAnalyzer, MandiMarketAnalysis,     |
|                  FarmerDecisionSupport, MultiBuyerProcurement, SettlementSlip     |
|  - Placeholder Route: 'post-harvest' (ready for full module injection)            |
+-----------------------------------------------------------------------------------+
                                         |  JSON REST / multipart/form-data
                                         v
+-----------------------------------------------------------------------------------+
|  BACKEND (FastAPI 0.115+ + Uvicorn ASGI + Python 3.12 Virtual Environment)        |
|  - Active Port: http://127.0.0.1:8000                                             |
|  - Entrypoint: backend/app/main.py                                                |
|  - Active Routers: /health, /crops, /grading, /market, /vision                    |
|  - CORS Configured: ['http://localhost:3000', 'http://localhost:5173']           |
+-----------------------------------------------------------------------------------+
         |                                                 |
         v                                                 v
+------------------------------------+    +-----------------------------------------+
| DATABASE & REFERENCE STORAGE       |    | COMPUTER VISION INFERENCE ENGINE        |
| - SQLite: backend/data/anvaya_nova.db|  | - YOLO11n Single-Class Tomato Detector  |
| - SQLAlchemy 2.0 ORM               |    | - EfficientNet-B0 Freshness Classifier  |
| - Seeded by init_db.py             |    | - EfficientNet-B0 AGMARK Grade Model    |
| - Canonical JSON in data/reference/|    | - PyTorch CPU Execution Pipeline        |
+------------------------------------+    +-----------------------------------------+
```

### 1.2 Serving Ports & Process Health
- **FastAPI Backend:** Verified running on `http://127.0.0.1:8000` (healthy, DB connected, Uvicorn worker live).
- **React/Vite Frontend:** Verified running on `http://localhost:3000` (Vite 6.4.6, HMR operational).
- **Test Baseline:** 25/25 automated tests passing (`12/12` API & DB tests, `13/13` Vision AI tests). TypeScript compiles with 0 errors (`npx tsc --noEmit`).

---

## 2. Available Crop Reference Data

The repository contains cataloged reference profiles for **9 agricultural commodities** located in `data/reference/crops/` and seeded into the SQLite `crops` table:

| Crop Identifier | Common Name | Scientific Name | Botanical Class | Commercial Class | Agronomic Group | Provenance | Verification |
|---|---|---|---|---|---|---|---|
| `crop_tomato` | Tomato | *Solanum lycopersicum* | Fruit (Berry) | Vegetable | Solanaceae / Horticulture | `REAL_DATA` | `VERIFIED_RESEARCH` |
| `crop_onion` | Onion | *Allium cepa* | Herbaceous Tuber | Vegetable / Spice | Amaryllidaceae | `REAL_DATA` | `VERIFIED_RESEARCH` |
| `crop_potato` | Potato | *Solanum tuberosum* | Stolon Tuber | Vegetable | Solanaceae | `REAL_DATA` | `VERIFIED_RESEARCH` |
| `crop_mango` | Mango | *Mangifera indica* | Drupe Fruit | Fruit | Anacardiaceae | `REAL_DATA` | `VERIFIED_RESEARCH` |
| `crop_banana` | Banana | *Musa acuminata* | Berry Fruit | Fruit | Musaceae | `REAL_DATA` | `VERIFIED_RESEARCH` |
| `crop_apple` | Apple | *Malus domestica* | Pome Fruit | Fruit | Rosaceae | `REAL_DATA` | `VERIFIED_RESEARCH` |
| `crop_rice` | Rice / Paddy | *Oryza sativa* | Caryopsis Grain | Foodgrain | Poaceae / Kharif Cereal | `REAL_DATA` | `VERIFIED_RESEARCH` |
| `crop_wheat` | Wheat | *Triticum aestivum* | Caryopsis Grain | Foodgrain | Poaceae / Rabi Cereal | `REAL_DATA` | `VERIFIED_RESEARCH` |
| `crop_maize` | Maize / Corn | *Zea mays* | Caryopsis Grain | Coarse Cereal | Poaceae / Kharif-Rabi | `REAL_DATA` | `VERIFIED_RESEARCH` |

Each crop specification defines:
- Sensory and physical evaluation attributes (color, skin firmness, defect thresholds).
- Non-destructive sensor attributes (firmness in N, TSS in °Brix, optical RGB grading).
- Laboratory chemical parameters (titratable acidity, moisture content, lycopene).
- Official research citations (ICAR, CFTRI, Agmarknet).

---

## 3. Existing Storage and Processing References

The repository already contains high-grade scientific and regulatory reference documents for post-harvest handling and value addition, governed by strict JSON schemas.

### 3.1 Post-Harvest Handling Protocol: Tomato
- **File:** `data/reference/post_harvest/tomato_handling_and_storage.json`
- **Schema:** `data/schemas/post_harvest.schema.json`
- **Protocol ID:** `ph_tomato_iihr_2024`
- **Source:** ICAR-Indian Institute of Horticultural Research (IIHR), Bengaluru & CSIR-CFTRI, Mysuru.
- **Provenance:** `REAL_DATA`, `VERIFIED_RESEARCH`.
- **Target Varieties:** Arka Rakshak, Arka Vikas, Shivam, Vaishnavi, Local Desi.

#### Temperature & Maturity Specifications:
1. **Breaker Stage (Color Class 2):** 12.5°C – 15.0°C (Optimal 13.0°C)
   - *Purpose:* Long-distance refrigerated transit (> 300 km) and holding prior to commercial ripening.
   - *Rationale:* Suppresses respiration rate and ethylene biosynthesis while remaining strictly above chilling injury threshold.
2. **Turning to Pink Stage (Color Classes 3-4):** 12.0°C – 14.0°C (Optimal 12.5°C)
   - *Purpose:* Inter-district transit (100–300 km) and short-term packhouse buffering.
   - *Rationale:* Maintains pericarp firmness and retards pectinase softening while permitting carotenoid development.
3. **Light Red to Table Red (Color Classes 5-6):** 10.0°C – 12.5°C (Optimal 11.0°C)
   - *Purpose:* Short-term cold holding before institutional distribution or processing line intake.
   - *Rationale:* Slows senescence and fungal hyphae proliferation in ripe fruit without immediate chilling shock.
4. **Commercial Ripening Chamber:** 20.0°C – 22.0°C (Optimal 21.0°C)
   - *Purpose:* Controlled commercial ripening chamber (with or without 100 ppm ethylene gas).
   - *Rationale:* Optimal enzymatic window for lycopene synthase; temperatures above 30°C halt lycopene synthesis.

#### Humidity & Handling Directives:
- **Relative Humidity:** 85.0% – 90.0% (Optimal 90.0%). RH <80% causes rapid transpirational weight loss and flaccidity; RH >95% causes surface condensation and spore germination (*Rhizopus stolonifer*, *Alternaria*).
- **Field Heat Removal:** Harvest before 10:00 AM; pre-cool with shaded forced-air ventilation within 4 hours.
- **Crating:** Rigid ventilated plastic crates (CFB/HDPE, 20 kg capacity); stack maximum 2 to 3 layers of fruit. Eliminates puncture wounds and compression rupture.
- **Sanitation:** Potable water at 2°C–5°C warmer than fruit pulp with 100–150 ppm sodium hypochlorite (pH 6.5–7.5). Prevents hydrostatic suction of wash water into stem scars.
- **Ethylene Segregation:** Prohibit co-storage with high-ethylene producers (ripe bananas, apples) unless accelerated ripening is intended.

#### Chilling Injury Warnings:
- **Critical Threshold:** 10.0°C.
- **Risk:** Prolonged exposure to <10.0°C (e.g., domestic refrigerator at 4°C–8°C) inflicts irreversible chilling injury.
- **Symptoms:** Sunken surface pitting, failure to ripen, mottled yellow-orange skin, locular gel collapse, accelerated secondary black mold (*Alternaria alternata*).
- **Scientific Limitation Notice:** Static temperature rules cannot guarantee exact shelf-life day counts without continuous real-time empirical data loggers.

---

### 3.2 Value-Addition Reference: 4 Supported Tomato Pathways
- **Master Index:** `data/reference/value_addition/value_addition_index.json`
- **Schema:** `data/schemas/value_addition.schema.json`
- **Governing Frameworks:** FSSAI Food Safety and Standards Regulations, 2011 (Section 2.3.28); CSIR-CFTRI Process Monographs.
- **Provenance:** `REAL_DATA`, `VERIFIED_OFFICIAL`.

| Pathway ID | Target Product | Statutory Min TSS (°Brix) | Key Technical Processing Parameters | Permitted Feedstock Quality | Prohibited Feedstock |
|---|---|---|---|---|---|
| `va_tomato_puree_01` | **Puree** | **≥ 9.0° Brix** (Acidity ≥ 0.4%) | Hot Break (85–92°C to inactivate pectin methylesterase); in-line pasteurization 92–95°C for 3–5 min; vacuum evaporation 60–65 kPa. | Ripe fruit (Stages 5–6), uniform red color, minor superficial russeting / healed cracks. | **Active rot, black mold rot, sour rot, maggot damage, green fruit.** |
| `va_tomato_paste_02` | **Paste** | **≥ 24.0° Brix** (Acidity ≥ 1.2%) | Hot Break (88–92°C); multiple-effect vacuum evaporation at 55–65°C; aseptic filling at ≥85°C. | Sound ripe tomatoes with high natural solids (≥4.5° Brix raw). | **Bacterial rot, internal mold, decayed fruit.** |
| `va_tomato_ketchup_03` | **Ketchup** | **≥ 25.0° Brix** (Acidity ≥ 1.0%) | Hot Break (85–90°C); spice extract infusion, sugar/salt/vinegar blending; deaeration and pasteurization at 88–90°C. | Fully ripe tomatoes with high pectin content and deep red lycopene pigment. | **Sunscald with rot, fungal lesions, spoiled fruit.** |
| `va_tomato_dried_04` | **Dried Products** | **Moisture ≤ 18.0%** (Max 24.0% for semi-dry) | Halving/slicing; pre-treatment with 0.5–1.0% potassium metabisulfite; cabinet / solar tunnel drying at 55–60°C. | Firm-fleshed cultivars (e.g. Arka Rakshak) with high pulp-to-seed ratio. | **Soft overripe fruit, diseased fruit, mold spores.** |

> [!CAUTION]
> **Strict Food Safety Rule:** Rotten, decayed, or fungus-infested produce is **strictly prohibited** from human food processing across all pathways under FSSAI Regulation 2.3.28. Grade C fresh produce with minor physical blemishes is suitable for pulping/puree, but "Reject" produce with surface or internal rot must be directed to bio-composting or animal feed, never human food.

---

## 4. Reusable Backend Components

The FastAPI backend has established modular components that will be directly reused for Phase 3.4:

1. **Pydantic Data Provenance Base Models (`backend/app/schemas/base.py`):**
   - `ProvenanceType` enum (`REAL_DATA`, `SIMULATED_DATA`, `AI_PREDICTION`, `USER_ENTERED_DATA`, `UNAVAILABLE_DATA`).
   - `VerificationStatus` enum (`VERIFIED_OFFICIAL`, `VERIFIED_RESEARCH`, `EXPERIMENTAL_PROTOTYPE`, etc.).
   - `DataProvenanceMetadata` class for transparent disclosure.
2. **Service Architecture Pattern (`backend/app/services/`):**
   - Clean static/singleton service classes (`CropsService`, `GradingService`, `MarketService`, `VisionService`) that handle data ingestion, JSON deserialization, validation, and error wrapping.
   - We will implement `PostHarvestService` and `ValueAdditionService` following this exact pattern.
3. **Database Integration & Session Management (`backend/app/database/`):**
   - `init_db()` lifecycle event in `main.py` that checks table existence and seeds reference datasets on startup.
   - `get_db()` dependency injection for SQLAlchemy sessions with clean connection pooling.
4. **Error Handling & Validation Middleware (`backend/app/main.py`):**
   - Global `RequestValidationError` (HTTP 422) returning structured JSON with error details.
   - Global `HTTPException` handlers and unhandled exception catchers (HTTP 500) preventing server crashes.
5. **Config & Environment Management (`backend/app/config.py`):**
   - Centralized `settings` object providing `DATA_DIR`, `API_V1_STR`, `CORS_ORIGINS`, and logging format.

---

## 5. Reusable Frontend Components

The React/Vite frontend includes rich, styled, and tested components that can be reused for the Post-Harvest module:

1. **`AppLayout.tsx` (`src/layouts/AppLayout.tsx`):**
   - Responsive shell containing `DesktopSidebar`, `MobileDrawer`, `TopHeader`, and mobile bottom navigation.
   - Already has `'post-harvest'` navigation wired in `DesktopSidebar.tsx`, `MobileDrawer.tsx`, and `MobileBottomNav.tsx` with the `Warehouse` icon!
2. **`Badge.tsx` (`src/components/common/Badge.tsx`):**
   - Configured to display `REAL_DATA`, `SIMULATED_DATA`, `AI_PREDICTION`, `USER_ENTERED_DATA`, and `UNAVAILABLE_DATA` with distinct color badges and tooltips.
3. **`DisclaimerBanner.tsx` (`src/components/common/DisclaimerBanner.tsx`):**
   - Standardized banner for scientific limitations, statutory citations, and non-certification warnings.
4. **`CircularFreshnessScore.tsx` (`src/components/charts/CircularFreshnessScore.tsx`):**
   - SVG visual score gauge reusable for shelf-life retention indices and freshness ratings.
5. **`Modal.tsx` (`src/components/common/Modal.tsx`):**
   - Accessible modal dialog for detailed processing recipes, equipment checklists, and farmer action plans.
6. **Active Lot Context (`App.tsx` state `currentLot`):**
   - Pre-populated lot context (`Lot #402`, 1,250 kg, 94.2% freshness, Grade A) allows seamless one-click loading into the Farmer Action Plan generator.

---

## 6. Proposed Database Changes (If Necessary)

### Evaluation:
- **Requirement:** Existing SQLite database schema must **not** be disrupted, broken, or rewritten.
- **Option 1 (JSON Service Pattern - RECOMMENDED):** Follow the identical approach of `CropsService` and `GradingService`. Read and validate the existing JSON reference files (`tomato_handling_and_storage.json`, `tomato_puree.json`, `tomato_paste.json`, etc.) directly through Python Pydantic models. This avoids modifying the SQLite schema entirely, prevents migration friction, and keeps reference data directly version-controlled in Git.
- **Option 2 (New Dedicated SQLite Tables):** Add two new tables in `backend/app/database/models.py`:
  - `PostHarvestProtocolModel`: `protocol_id` (PK), `crop_id`, `protocol_json`, `source_name`, `provenance_type`.
  - `ValueAdditionPathwayModel`: `pathway_id` (PK), `crop_id`, `target_product`, `pathway_json`, `source_name`, `provenance_type`.

### Audit Recommendation:
Implement **Option 1 first (JSON File Service)** as the primary backend data engine. This guarantees **zero database schema changes** while providing 100% type safety and performance. If the user later requests database persistence, Option 2 can be enabled non-destructively in `init_db.py`.

---

## 7. Proposed API Endpoints

The following REST endpoints are proposed under the `/api/v1` namespace:

### 7.1 Post-Harvest Storage & Handling Endpoints
1. `GET /api/v1/post-harvest/{crop_id}`
   - **Description:** Returns scientific storage parameters, optimal temperature ranges by maturity stage, relative humidity requirements, handling precautions, and chilling injury warnings.
   - **Response Model:** `PostHarvestProtocolResponse`
   - **Provenance:** `REAL_DATA` (for `crop_tomato`); `UNAVAILABLE_DATA` (for non-codified crops).
   - **Disclaimers:** Includes explicit notice that static temperature rules cannot guarantee exact shelf-life days without continuous empirical telemetry.

2. `GET /api/v1/post-harvest/{crop_id}/chilling-injury`
   - **Description:** Returns detailed chilling injury symptoms, critical threshold temperatures, physiological degradation mechanisms, and irreversibility warnings.
   - **Response Model:** `ChillingInjuryDetailResponse`

### 7.2 Value-Addition Endpoints
3. `GET /api/v1/value-addition/{crop_id}`
   - **Description:** Returns all supported value-addition pathways for the crop, governing regulatory frameworks (FSSAI), and statutory minimum TSS °Brix requirements.
   - **Response Model:** `ValueAdditionIndexResponse`

4. `GET /api/v1/value-addition/{crop_id}/{pathway_id}`
   - **Description:** Returns complete technical processing parameters, break methods, thermal treatments, concentration technology, raw material suitability, and prohibited defect criteria for a specific pathway.
   - **Response Model:** `ValueAdditionPathwayDetailResponse`

### 7.3 Farmer Action Plan Generator
5. `POST /api/v1/post-harvest/action-plan`
   - **Description:** Generates an actionable, personalized post-harvest decision plan based on farmer lot inputs.
   - **Request Body:**
     ```json
     {
       "crop_id": "crop_tomato",
       "lot_id": "LOT-402",
       "quantity_kg": 1250.0,
       "freshness_score": 94.2,
       "quality_grade": "A",
       "storage_type": "ambient",
       "days_to_market": 2
     }
     ```
   - **Response Body:**
     - Channel allocation percentages (Fresh Mandi Sale vs Cold Storage Buffering vs Value Addition vs Composting).
     - Storage condition directives (target temp, humidity, crate limits).
     - Eligible value-addition opportunities based on grade (e.g. Grade C -> Puree/Paste; Reject -> Composting only).
     - Loss-reduction checklist tailored to harvest scale and transport distance.
     - Provenance tag: `AI_PREDICTION` / `USER_ENTERED_DATA`.

---

## 8. Proposed UI Integration Approach

### 8.1 Page Component Architecture
Replace the temporary placeholder in `src/App.tsx` (`case 'post-harvest':`) with a dedicated component:  
`src/pages/PostHarvestManagementPage.tsx`

### 8.2 Six Interactive Modules (Tabs)
The page will feature a tabbed interface corresponding to the required modules:

```
[ POST-HARVEST & VALUE ADDITION HUB ]
+---------------------------------------------------------------------------------------------------+
|  [Tab 1: Storage]  [Tab 2: Shelf-Life]  [Tab 3: Handling]  [Tab 4: Value Add]  [Tab 5: Loss Red.]  [Tab 6: Action Plan]  |
+---------------------------------------------------------------------------------------------------+
```

1. **Tab 1: Storage Management:**
   - Visual temperature dial / range slider showing safe zones (12°C–15°C) and chilling injury danger zone (<10°C).
   - Maturity stage table (Breaker, Turning, Ripe, Ripening Room) with specific temperature targets.
   - Relative humidity target card (85%–90%) with hydration warning indicators.
   - Packaging recommendations (CFB/HDPE crates vs gunny sacks).

2. **Tab 2: Shelf-Life Guidance:**
   - Crop-specific storage duration tables under Ambient vs Zero-Energy Cool Chamber (ZECC) vs Commercial Cold Storage.
   - Interactive chilling injury inspection card with photo symptom checklist.
   - Clear distinction badge: `VERIFIED_RESEARCH` for static guidelines vs `AI_PREDICTION` for dynamic firmness curves.

3. **Tab 3: Post-Harvest Handling:**
   - 5-step best practice sequence:
     1. Field heat removal (harvest <10 AM, shade cooling).
     2. Crate stacking rules (max 2–3 layers, 20 kg crates).
     3. Washing & sanitation (hypochlorite dosing 100–150 ppm, water 2°C warmer than pulp).
     4. Ethylene segregation (keep away from bananas/apples).
     5. Loading & transit shock mitigation.

4. **Tab 4: Value Addition & Processing:**
   - 4 FSSAI processing pathway cards (Puree, Paste, Ketchup, Sun-Dried).
   - Minimum TSS °Brix requirements and statutory standard citations.
   - Raw material suitability matrix (which grade qualifies for which product).
   - Prominent Food Safety Alert: Rotten produce prohibited from human food processing.
   - Theoretical mass balance calculator (Fresh weight × Raw Brix = Product weight × Target Brix) with explicit disclaimer that profits depend on boiler/plant efficiency.

5. **Tab 5: Loss Reduction & Spoilage Prevention:**
   - Post-harvest loss breakdown by stage: Field handling (5–8%), Transit (8–12%), Storage (10–15%).
   - Actionable loss-prevention interventions with expected waste reduction percentages.
   - Low-cost Zero Energy Cool Chamber (ZECC) construction schematic for smallholders.

6. **Tab 6: Farmer Action Plan Generator:**
   - Quick-load button for "Active Lot #402" or custom manual entry inputs.
   - Visual channel distribution bar:
     - *Fresh Market Allocation (%):* Immediate dispatch for Grade A/B.
     - *Value Addition Allocation (%):* Processing into puree for Grade C.
     - *Cold Storage Buffering (%):* Controlled holding for market timing.
     - *Cull / Composting (%):* Safe disposal of rotten fruit.
   - One-click PDF/Print export for farmer field use.

---

## 9. Testing Strategy

### 9.1 Backend Unit & Integration Tests (`backend/tests/test_post_harvest.py`)
- Test retrieval of tomato post-harvest protocol via `GET /api/v1/post-harvest/crop_tomato`.
- Test handling of unknown crops returning 404 or structured `UNAVAILABLE_DATA` response.
- Test retrieval of value-addition index via `GET /api/v1/value-addition/crop_tomato` verifying all 4 pathways.
- Test individual pathway retrieval (e.g. `va_tomato_puree_01`) checking FSSAI TSS standards.
- Test Farmer Action Plan generation endpoint (`POST /api/v1/post-harvest/action-plan`) with:
  - High-grade fresh lot (Grade A, 95% freshness) -> Allocates primarily to fresh market.
  - Lower-grade sound lot (Grade C, 70% freshness) -> Allocates to value addition (puree/paste).
  - Rotten/reject lot (Grade Reject, 20% freshness) -> Allocates to composting; asserts human processing is NEVER recommended.
- Test JSON schema validation ensuring all data reference files strictly validate against `post_harvest.schema.json` and `value_addition.schema.json`.

### 9.2 Frontend TypeScript & Integration Tests
- Run `npx tsc --noEmit` to verify 100% type safety across new page components and API interfaces.
- Verify active navigation from sidebar, mobile drawer, and dashboard cards to the new page.
- Test interactive tab switching and form submission in the browser.

---

## 10. Missing Agricultural Information

The following gaps in scientific reference data were identified during the audit:

1. **Non-Tomato Post-Harvest Protocols:**
   - While all 9 crops have agronomic profiles in `data/reference/crops/`, only `crop_tomato` currently has an extensive, codified post-harvest handling JSON protocol (`tomato_handling_and_storage.json`).
   - For Onion, Potato, Mango, Banana, Apple, Rice, Wheat, and Maize, dedicated post-harvest temperature/RH protocols from ICAR/CFTRI have not yet been codified in `data/reference/post_harvest/`.
   - *Mitigation:* The API will return `provenance_type: "UNAVAILABLE_DATA"` with a helpful notice, and the frontend will clearly display that verified protocols for these crops are in research queue, avoiding any synthetic fabrication.

2. **Non-Tomato Value Addition Pathways:**
   - Only Tomato currently has 4 codified FSSAI value-addition pathways (`tomato_puree.json`, `tomato_paste.json`, `tomato_ketchup.json`, `tomato_dried_products.json`).
   - Other valuable pathways (e.g. Potato chips/flakes, Mango pulp/pickle, Onion dehydration) are not yet codified in the repository.
   - *Mitigation:* Focus Phase 3.4 implementation primarily on the complete, verified tomato suite while providing a clean architectural interface to add other crops as data becomes verified.

3. **Live Cold Storage Facility Availability & Tariff Rates:**
   - Commercial cold store capacity, reefer booking rates, and real-time bay availability are physical commercial telemetry and not connected to an active API.
   - *Mitigation:* Cold chain logistics cards will be explicitly tagged as `SIMULATED_DATA` or `USER_ENTERED_DATA`.

4. **Empirical Dynamic Shelf-Life Decay Curves:**
   - True day-by-day shelf-life decay depends on continuous telemetry data loggers (temperature/RH history) and initial latent microbial spore counts.
   - *Mitigation:* Display clear scientific disclaimers explaining that shelf-life duration estimates are research benchmarks, not guaranteed perishability dates.

---

## 11. Step-by-Step Implementation Plan

Once user approval is granted, implementation will proceed through the following 5 phases:

### Phase 3.4.1: Backend Data & Schemas (Pydantic Models & Schemas)
- Create `backend/app/schemas/post_harvest.py` and `backend/app/schemas/value_addition.py`.
- Define models for temperature ranges, humidity, precautions, chilling injury, FSSAI standards, and action plans.
- Validate that all existing JSON reference files parse cleanly against the Pydantic schemas.

### Phase 3.4.2: Backend Services & API Endpoints
- Implement `backend/app/services/post_harvest_service.py` and `backend/app/services/value_addition_service.py`.
- Implement `backend/app/routes/post_harvest.py` and `backend/app/routes/value_addition.py`.
- Mount routers in `backend/app/main.py` under `/api/v1`.
- Verify endpoints via Swagger UI (`http://127.0.0.1:8000/docs`).

### Phase 3.4.3: Backend Automated Test Suite
- Create `backend/tests/test_post_harvest.py` with comprehensive unit and integration tests.
- Run `pytest` to confirm 100% test passage (expanding suite from 25 to 35+ tests).

### Phase 3.4.4: Frontend API Client & TypeScript Interfaces
- Add post-harvest and value-addition TypeScript types and API helper functions to `src/services/api.ts`.
- Ensure strict provenance types and error handling.

### Phase 3.4.5: Frontend Page Implementation & UI Integration
- Build `src/pages/PostHarvestManagementPage.tsx` with all 6 interactive tabs.
- Wire the new page into `src/App.tsx` replacing the placeholder.
- Validate with `npx tsc --noEmit` and perform browser runtime verification.

---

## 12. Verification & Guardrail Compliance Checklist

| Rule / Guardrail | Audit Status | Implementation Guarantee |
|---|---|---|
| No modification of AI model weights | ✅ Compliant | No changes to `best.pt`, `tomato_quality_model.pth`, or `tomato_grading_model.pth`. |
| No redesign of existing UI pages | ✅ Compliant | Dashboard, Analyzer, Mandi, and Procurement pages remain untouched. |
| No breaking changes to existing DB tables | ✅ Compliant | Uses non-invasive JSON reference service; existing SQLite tables preserved. |
| Strict Truth-in-Agriculture Provenance | ✅ Compliant | All storage rules tagged `REAL_DATA` / `VERIFIED_RESEARCH`; mock values tagged `SIMULATED_DATA`. |
| Zero synthetic market price fabrication | ✅ Compliant | No prices invented; relies on verified reference data. |
| Food safety rule: Reject fruit prohibited | ✅ Compliant | Rotten produce is explicitly barred from value-addition recommendations. |
| No visual RGB internal safety claim | ✅ Compliant | Clear disclaimers that vision models inspect external surfaces only. |

---

**End of Audit Report.**  
*Awaiting user review and authorization before proceeding to Phase 3.4.1 implementation.*
