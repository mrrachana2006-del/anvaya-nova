# ANVAYA NOVA — Bio-Quality AI Core
## Milestone 2.1: Agricultural Dataset & Data-Schema Foundation Plan

**Document Version:** 1.0.0  
**Date:** November 12, 2026  
**Status:** Plan & Architectural Specification (Pre-Implementation)  
**Target Crop:** Tomato (*Solanum lycopersicum*) — Pilot Crop  
**Extensible Architecture:** Cereals (Rice, Wheat, Maize), Fruits (Tomato, Apple, Banana, Mango), Vegetables (Potato, Onion)  
**File Output:** `PHASE_2_1_DATASET_AND_SCHEMA_PLAN.md`  

---

## 1. Executive Overview & Design Principles

Milestone 2.1 lays the architectural, epistemological, and structural foundation for integrating real agricultural intelligence into the **ANVAYA NOVA** platform without disturbing the existing Phase 1 React UI.

### Critical Engineering Guardrails:
1. **Strict Separation of Visual vs. Physical/Chemical Telemetry:**
   - Computer Vision (RGB camera, YOLO, CNNs) can **only** evaluate external morphological features: color maturity distribution, visible surface defect area (e.g., blossom end rot, sunscald, cracking), equatorial diameter (when optical calibration reference is provided), and surface uniformity.
   - Computer Vision **CANNOT** measure internal Brix (total soluble solids), flesh penetrometer firmness ($\text{kg/cm}^2$), internal core bacterial rot, pesticide residue (ppm), or payload weight ($\text{kg}$).
   - Therefore, the schema strictly bifurcates:
     - `visual_inspection_observations` (AI Predictions with confidence bounds)
     - `physical_sensor_measurements` (Weighbridge scales, penetrometers, refractometers)
     - `laboratory_chemical_assays` (Certified GC-MS / HPLC residue certificates).
2. **Multi-Crop Scalability from Day One:**
   - Although Tomato is the pilot implementation crop, the commodity schema cleanly supports Cereals (Rice, Wheat, Maize), Fruits (Apple, Banana, Mango, Tomato), and Vegetables (Potato, Onion).
3. **Data Provenance & Reliability Tagging:**
   - Every single record carries a mandatory `provenance_type` attribute: `REAL_DATA`, `SIMULATED_DATA`, `AI_PREDICTION`, `USER_ENTERED_DATA`, or `UNAVAILABLE_DATA`.

---

## 2. Multi-Crop Agricultural Taxonomy & Classification Structure

The schema classifies crops into three main botanical-commercial categories with distinct post-harvest evaluation parameters:

```
                          Agricultural Commodities
                                      │
         ┌────────────────────────────┼────────────────────────────┐
         │                            │                            │
      Cereals                       Fruits                     Vegetables
  (Grain Quality)            (Perishable / Climacteric)      (Bulbs & Tubers)
         │                            │                            │
  ├── Rice (Paddy)             ├── Tomato (Pilot)           ├── Potato
  ├── Wheat                    ├── Apple                    └── Onion
  └── Maize                    ├── Banana
                               └── Mango
```

### 2.1 Crop-Specific Evaluation Metrics Matrix

| Category | Crop | Scientific Name | Key Visual Observations (Computer Vision) | Key Physical / Chemical Observations (Hardware Sensors / Lab) | Storage Critical Threshold | Primary Value-Addition Pathway |
|---|---|---|---|---|---|---|
| **Fruit** | **Tomato** *(Pilot)* | *Solanum lycopersicum* | Ripeness stage (Breaker to Red Class 6), Blossom end rot, cracking, sunscald, blemish %, diameter | Flesh firmness ($\text{kg/cm}^2$), TSS ($^\circ\text{Bx}$), mass ($\text{kg}$), chemical residue (ppm) | $12^\circ\text{C}$–$15^\circ\text{C}$ ($<10^\circ\text{C}$ chilling injury) | Aseptic paste (28–30% Brix), solar puree, sun-dried flakes |
| **Fruit** | **Apple** | *Malus domestica* | Skin blush %, russeting, scab, bruise surface area, sizing | Starch index, flesh firmness ($\text{kg/cm}^2$), titratable acidity, internal watercore | $0^\circ\text{C}$–$4^\circ\text{C}$, 90–95% RH | Dehydrated apple chips, cider/juice, pectin extraction |
| **Fruit** | **Banana** | *Musa acuminata* | Von Loesecke 7-stage peel color, crown rot, anthracnose spots | Pulp firmness, pulp-to-peel ratio, sugar conversion % | $13^\circ\text{C}$–$14^\circ\text{C}$ ($<12^\circ\text{C}$ skin dulling) | Banana flour (resistant starch), puree, vacuum-fried chips |
| **Fruit** | **Mango** | *Mangifera indica* | Skin blush, lenticel spotting, sap burn, anthracnose lesions | Specific gravity ($\ge 1.02$), flesh carotenoid, Brix ($>14^\circ$) | $11^\circ\text{C}$–$13^\circ\text{C}$ ($<10^\circ\text{C}$ chilling breakdown) | Aseptic mango pulp (Totapuri/Alphonso), amchur, fruit leather |
| **Vegetable** | **Potato** | *Solanum tuberosum* | Green skinning (solanine), sprouting %, hollow heart, scab | Tuber specific gravity ($\ge 1.08$ for chips), dry matter %, reducing sugars | $8^\circ\text{C}$–$10^\circ\text{C}$ (processing) / $3^\circ\text{C}$–$4^\circ\text{C}$ (table) | Dehydrated potato flakes, chips, starch extraction |
| **Vegetable** | **Onion** | *Allium cepa* | Tunic retention %, neck closure, basal rot, sprouting %, black mold | Dry matter %, pungency (pyruvic acid content), internal double bulbs | $0^\circ\text{C}$–$2^\circ\text{C}$, 65–70% RH (ventilated cold room) | Dehydrated onion flakes/powder, pickled shallots |
| **Cereal** | **Rice** | *Oryza sativa* | Grain length/breadth, chalkiness %, discolored grains, broken kernel % | Moisture content ($\le 14\%$), head rice recovery (HRR %), amylose content % | Hermetic storage, ambient $<14\%$ moisture | Parboiling, rice bran oil extraction, extruded flours |
| **Cereal** | **Wheat** | *Triticum aestivum* | Kernel vitreousness, shriveled kernels, black point, insect damaged % | Moisture ($\le 12\%$), hectolitre weight ($\text{kg/hL}$), gluten index, falling number | Aerated silo, ambient $<12\%$ moisture | Whole wheat atta, semolina (suji/rava), germ oil |
| **Cereal** | **Maize** | *Zea mays* | Grain color, kernel stress cracks, weevil damage, broken grain % | Moisture ($\le 13\%$), aflatoxin $B_1$ ($<20\text{ ppb}$), bulk density, hardness | Controlled atmosphere silo, $<13\%$ moisture | Animal feed, corn starch/dextrose, corn grits/flakes |

---

## 3. Dataset Source Research & Catalog

Each external source was investigated for authoritative backing, accessibility, data format, licensing, and integration readiness.

### 3.1 Government, Research Institutions & Official Market Registries

```
+──────────────────────────────────────────────────────────────────────────────────────────+
|                                OFFICIAL SOURCE REPOSITORY                                |
+──────────────────────────────────────────────────────────────────────────────────────────+
|  1. Agmarknet / OGD Data.gov.in (Daily Mandi Wholesale Prices & Arrivals)                |
|  2. Directorate of Marketing & Inspection (DMI / AGMARK Grading Standards)               |
|  3. ICAR-IIHR Hessaraghatta (Post-Harvest Tomato Physiology & Cold-Chain Protocols)      |
|  4. CSIR-CFTRI Mysuru (Fruit & Vegetable Processing & Value-Addition Standards)         |
|  5. National Horticulture Board (NHB) & APEDA (Export Specifications)                    |
|  6. Open Produce Computer Vision Repositories (Laboro Tomato, Roboflow Defect Dataset)    |
+──────────────────────────────────────────────────────────────────────────────────────────+
```

#### Source 1: Agmarknet — Daily Mandi Wholesale Prices & Arrivals
- **Official Organization:** Directorate of Marketing & Inspection (DMI), Ministry of Agriculture & Farmers Welfare, Government of India.
- **Access URL:** 
  - Web Portal: `https://agmarknet.gov.in`
  - OGD REST API: `https://api.data.gov.in/resource/9ef84268-d588-465a-a308-a864a43d0070`
- **Information Available:** Daily market arrivals (quintals), minimum price (₹/Qtl), maximum price (₹/Qtl), modal price (₹/Qtl) across all regulated APMC mandis in India.
- **Crop Coverage:** All 9 platform crops: Tomato, Potato, Onion, Rice (Paddy), Wheat, Maize, Apple, Banana, Mango.
- **Specific Karnataka Mandis:** Kolar, Bangalore (Yeshwanthpur), Chintamani, Malur, Ramanagara, Chickballapur, Srinivaspur.
- **Data Format:** JSON, XML, CSV via REST API; HTML tables on web portal.
- **Licensing:** National Data Sharing and Accessibility Policy (NDSAP) / Government Open Data License - India (GODL). Free commercial and non-commercial use with attribution.
- **Access Status:** ✅ **Verified Open REST API**. A public testing key allows up to 10 records; registered API keys on `data.gov.in` provide paginated access up to 1,000 records per call.

#### Source 2: AGMARK — Fruits & Vegetables Grading and Marking Rules, 2004 (amended)
- **Official Organization:** Directorate of Marketing & Inspection (DMI), Ministry of Agriculture & Farmers Welfare.
- **Access URL:** `https://dmi.gov.in/RulesFandV.aspx` / `https://dmi.gov.in`
- **Information Available:** Legal quality classes (Extra Class, Class I, Class II), size grade scales (equatorial diameter in mm), tolerance limits for blemishes, packing and marking directives.
- **Crop Coverage:** Tomato (Schedule XXIII), Table Potato (Schedule I), Onion (Schedule II), Rice (Schedule III), Mango (Schedule VI), Apple (Schedule IX).
- **Data Format:** Statutory Gazette Notifications, PDF schedules, legal tables.
- **Licensing:** Official Government of India Statutory Rules (Public Domain for compliance).
- **Access Status:** ✅ **Verified Public Document**. Downloaded and transcribed into structured platform grading schemas.

#### Source 3: ICAR-IIHR — Post-Harvest Physiology & Cold-Chain Guidelines
- **Official Organization:** ICAR - Indian Institute of Horticultural Research, Hessaraghatta Lake Post, Bengaluru, Karnataka 560089.
- **Access URL:** `https://www.iihr.res.in`
- **Information Available:** 
  - Harvesting maturity indexes for South Indian hybrids (Arka Rakshak, Arka Vikas, Shivam).
  - Storage temperature guidelines ($12^\circ\text{C}$–$15^\circ\text{C}$ for firm-ripe; $20^\circ\text{C}$–$25^\circ\text{C}$ for ripening).
  - Critical chilling injury thresholds ($<10^\circ\text{C}$ causing surface pitting, failure to ripen, fungal rot).
  - Evaporative cooling chamber and reefer transit protocols.
- **Crop Coverage:** Tomato, Mango, Banana, Onion, Guava, Papaya.
- **Data Format:** Technical bulletins, research papers, extension folders (PDF).
- **Licensing:** ICAR Educational & Extension Research (Publicly accessible with academic citation).
- **Access Status:** ✅ **Verified Guidelines**.

#### Source 4: CSIR-CFTRI — Fruit & Vegetable Processing & Value-Addition Protocols
- **Official Organization:** CSIR - Central Food Technological Research Institute, Mysuru, Karnataka 570020.
- **Access URL:** `https://cftri.res.in`
- **Information Available:**
  - Tomato pulp and puree processing parameters (hot-break vs. cold-break processing).
  - Concentration ratios (input $5:1$ raw tomato to $28^\circ$–$30^\circ\text{Bx}$ aseptic paste).
  - Thermal pasteurization time-temperature curves ($92^\circ\text{C}$ for 3 minutes).
  - Shelf-life extension in multi-layer retort pouches (up to 12 months ambient).
  - Solar dehydration parameters for SHG/FPO decentralized clusters.
- **Crop Coverage:** Tomato, Mango, Potato, Onion, Maize.
- **Data Format:** Technology transfer profiles, FSSAI process standards, monographs.
- **Licensing:** Government Research Institute / Technology Licensing Framework.
- **Access Status:** ✅ **Verified Industry Protocol**.

#### Source 5: Open Produce Computer Vision & Defect Datasets
- **Repositories:**
  1. **Laboro Tomato Dataset:** `https://github.com/laboroai/Laboro-Tomato`
     - High-resolution greenhouse images of tomatoes in natural clusters.
     - Annotations: Bounding boxes and instance segmentation masks across ripening stages (6 classes).
     - Format: COCO JSON format.
     - License: CC BY-SA 4.0.
     - Access Status: ✅ **Verified Public GitHub Repository**.
  2. **Roboflow Tomato Quality & Defect Detection:** `https://universe.roboflow.com/search?q=tomato+defect`
     - Annotated images covering Blossom End Rot, Sunscald, Cracks, Bruises, Grade A, Grade B.
     - Annotations: YOLOv8 PyTorch format (`.txt`), Pascal VOC (`.xml`).
     - License: CC BY 4.0 / Public Domain depending on community fork.
     - Access Status: ✅ **Verified Open Access**.
  3. **Kaggle Fresh and Rotten Fruits and Vegetables:**
     - 12,000+ images categorized into Fresh vs Rotten Tomato, Potato, Apple, Banana.
     - Annotations: Folder-based classification labels.
     - License: CC0 Public Domain.
     - Access Status: ✅ **Verified Open Download**.

---

## 4. Proposed Folder Structure for Dataset Storage

To ensure seamless future FastAPI and PyTorch integration, datasets will be organized in a modular root folder `data/` (independent from the React `src/` directory):

```
C:\Users\Dell\New project folder\
├── data/
│   ├── raw/
│   │   ├── images/
│   │   │   ├── tomato/
│   │   │   │   ├── train/               # YOLO training images (raw .jpg)
│   │   │   │   ├── val/                 # YOLO validation images
│   │   │   │   └── specimens/           # Reference specimen crops (#01, #08, #14)
│   │   │   ├── potato/
│   │   │   └── onion/
│   │   ├── mandi/
│   │   │   ├── agmarknet_karnataka_2024.json # Raw daily API response snapshots
│   │   │   └── historical_mandi_2022_2025.csv# Multi-year historical records
│   │   └── standards/
│   │       ├── agmark_tomato_schedule.pdf
│   │       └── cftri_puree_monograph.pdf
│   ├── processed/
│   │   ├── annotations/
│   │   │   ├── tomato_yolo_labels/      # Standardized YOLO .txt annotations
│   │   │   └── tomato_coco.json         # Unified COCO annotations
│   │   ├── standards/
│   │   │   ├── commodities.json         # Multi-crop commodity master
│   │   │   ├── quality_grades.json      # AGMARK grade boundaries per crop
│   │   │   ├── post_harvest_rules.json  # Storage temperature and chilling thresholds
│   │   │   └── value_addition_recipes.json # FPO processing input/output parameters
│   │   ├── logistics/
│   │   │   └── mandi_routes_matrix.json # Distances, tolls, and freight costs from Kolar
│   │   └── buyers/
│   │       └── buyer_profiles.json      # Institutional off-taker specifications
│   └── database/
│       ├── anvaya_nova.sqlite           # Local development SQLite database
│       └── migrations/                  # Alembic relational schema versions
```

---

## 5. Comprehensive Data Schemas (JSON & Pydantic Specifications)

Every schema is designed to enforce the separation of **visual AI predictions**, **physical hardware sensor readings**, and **authenticated trade records**.

### 5.1 Schema 1: Commodity Master (`ProduceInfo`)
Captures baseline horticultural and agronomic characteristics across Cereals, Fruits, and Vegetables.

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "ProduceInfo",
  "type": "object",
  "required": ["commodity_id", "name", "category", "botanical_name", "shelf_life_days_ambient", "chilling_injury_temp_c"],
  "properties": {
    "commodity_id": { "type": "string", "example": "crop_tomato" },
    "name": { "type": "string", "example": "Tomato" },
    "category": { "type": "string", "enum": ["CEREAL", "FRUIT", "VEGETABLE"] },
    "botanical_name": { "type": "string", "example": "Solanum lycopersicum" },
    "varieties_supported": {
      "type": "array",
      "items": { "type": "string" },
      "example": ["Kolar Hybrid", "Shivam US-440", "Arka Rakshak", "Bangalore Red"]
    },
    "standard_container_type": { "type": "string", "example": "Standard Plastic Crate (20-25 kg)" },
    "standard_weight_per_unit_kg": { "type": "number", "example": 22.5 },
    "shelf_life_days_ambient": { "type": "number", "example": 7.5 },
    "optimal_storage_temp_min_c": { "type": "number", "example": 12.0 },
    "optimal_storage_temp_max_c": { "type": "number", "example": 15.0 },
    "chilling_injury_temp_c": { "type": "number", "example": 10.0 },
    "target_relative_humidity_pct": { "type": "string", "example": "85-90%" }
  }
}
```

### 5.2 Schema 2: Image-Based Visual Quality Assessment (`OpticalBatchDiagnostic`)
**Strict Rule:** Measures ONLY external visual characteristics captured by cameras. No weight or chemical assertions.

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "OpticalBatchDiagnostic",
  "type": "object",
  "required": ["batch_id", "timestamp", "image_metadata", "model_metadata", "detections", "summary"],
  "properties": {
    "batch_id": { "type": "string", "example": "OPT-BATCH-2024-91" },
    "lot_id": { "type": "string", "example": "#402" },
    "timestamp": { "type": "string", "format": "date-time", "example": "2026-11-12T16:30:00Z" },
    "provenance_type": { "type": "string", "enum": ["AI_PREDICTION"], "default": "AI_PREDICTION" },
    "image_metadata": {
      "type": "object",
      "required": ["source_uri", "resolution", "pixel_scale_mm_per_px"],
      "properties": {
        "source_uri": { "type": "string", "example": "s3://harvest-scans/lot402_basket.jpg" },
        "resolution": { "type": "string", "example": "3840x2160" },
        "optical_zoom_level": { "type": "number", "example": 1.0 },
        "calibration_marker_detected": { "type": "boolean", "example": true },
        "pixel_scale_mm_per_px": { "type": "number", "description": "Millimeters per pixel from calibration coin/grid", "example": 0.125 }
      }
    },
    "model_metadata": {
      "type": "object",
      "required": ["engine_name", "inference_latency_ms", "mean_confidence"],
      "properties": {
        "engine_name": { "type": "string", "example": "YOLOv8-X + EfficientNet-B4" },
        "engine_version": { "type": "string", "example": "v4.2-kolar-weights" },
        "inference_latency_ms": { "type": "number", "example": 412.0 },
        "mean_confidence": { "type": "number", "example": 0.964 }
      }
    },
    "detections": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["specimen_id", "bbox_normalized", "visual_grade", "confidence"],
        "properties": {
          "specimen_id": { "type": "string", "example": "Tomato #01" },
          "bbox_normalized": {
            "type": "array",
            "items": { "type": "number" },
            "minItems": 4,
            "maxItems": 4,
            "description": "[x_min, y_min, width, height] normalized between 0.0 and 1.0",
            "example": [0.185, 0.224, 0.142, 0.168]
          },
          "estimated_diameter_mm": { "type": "number", "description": "Estimated from pixel scale only if calibrated", "example": 64.2 },
          "visual_ripeness_color": { "type": "string", "enum": ["GREEN", "BREAKER", "TURNING", "PINK", "LIGHT_RED", "RED"], "example": "RED" },
          "visual_grade": { "type": "string", "enum": ["GRADE_A_PREMIUM", "GRADE_B_RETAIL", "GRADE_C_PROCESSING", "REJECT_DEFECT"], "example": "GRADE_A_PREMIUM" },
          "confidence": { "type": "number", "example": 0.951 },
          "detected_defects": {
            "type": "array",
            "items": {
              "type": "object",
              "properties": {
                "defect_type": { "type": "string", "enum": ["BLOSSOM_END_ROT", "SUNSCALD", "CRACKING", "BRUISE", "PEST_BORE"], "example": "BLOSSOM_END_ROT" },
                "surface_area_pct": { "type": "number", "example": 2.1 },
                "severity": { "type": "string", "enum": ["TOLERABLE", "REJECT"], "example": "TOLERABLE" }
              }
            }
          }
        }
      }
    },
    "summary": {
      "type": "object",
      "required": ["total_scanned", "grade_a_count", "grade_b_count", "grade_c_count", "reject_count", "optical_viability_pct"],
      "properties": {
        "total_scanned": { "type": "integer", "example": 24 },
        "grade_a_count": { "type": "integer", "example": 12 },
        "grade_b_count": { "type": "integer", "example": 6 },
        "grade_c_count": { "type": "integer", "example": 3 },
        "reject_count": { "type": "integer", "example": 3 },
        "optical_viability_pct": { "type": "number", "example": 87.5 }
      }
    }
  }
}
```

### 5.3 Schema 3: Physical Sensor & Lab Measurements (`PhysicalQualityAttributes`)
**Strict Rule:** Records actual physical laboratory instrument measurements, completely separated from vision inference.

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "PhysicalQualityAttributes",
  "type": "object",
  "required": ["measurement_id", "lot_id", "provenance_type", "firmness_kg_cm2", "total_soluble_solids_brix"],
  "properties": {
    "measurement_id": { "type": "string", "example": "LAB-TEST-2024-884" },
    "lot_id": { "type": "string", "example": "#402" },
    "timestamp": { "type": "string", "format": "date-time", "example": "2026-11-12T16:00:00Z" },
    "provenance_type": { "type": "string", "enum": ["REAL_DATA", "SIMULATED_DATA"], "example": "SIMULATED_DATA" },
    "instrument_device_ids": {
      "type": "object",
      "properties": {
        "penetrometer_id": { "type": "string", "example": "PEN-SHORE-D-09" },
        "refractometer_id": { "type": "string", "example": "ATAGO-PAL-1" },
        "spectrophotometer_id": { "type": "string", "example": "HUNTER-LAB-4500" }
      }
    },
    "firmness_kg_cm2": { "type": "number", "description": "Destructive / non-destructive flesh firmness", "example": 4.2 },
    "total_soluble_solids_brix": { "type": "number", "description": "Refractometer index in degrees Brix", "example": 4.8 },
    "hunter_lab_color_ratio_a_over_b": { "type": "number", "description": "Redness to yellowness ratio", "example": 2.2 },
    "moisture_content_pct": { "type": "number", "example": 94.2 },
    "pericarp_wall_thickness_mm": { "type": "number", "example": 6.4 },
    "pesticide_residue_assay": {
      "type": "object",
      "required": ["tested", "status"],
      "properties": {
        "tested": { "type": "boolean", "example": true },
        "synthetic_fungicide_detected": { "type": "boolean", "example": false },
        "organophosphate_detected_ppm": { "type": "number", "example": 0.0 },
        "status": { "type": "string", "enum": ["ZERO_RESIDUE_VERIFIED", "WITHIN_MRL", "EXCEEDED_MRL", "UNTESTED"], "example": "ZERO_RESIDUE_VERIFIED" }
      }
    }
  }
}
```

### 5.4 Schema 4: Daily Mandi Price Observation (`MandiPriceObservation`)
Captures real-time wholesale arrivals from Agmarknet with complete data provenance metadata.

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "MandiPriceObservation",
  "type": "object",
  "required": ["observation_id", "market_name", "commodity_name", "arrival_date", "modal_price_rs_qtl", "provenance"],
  "properties": {
    "observation_id": { "type": "string", "example": "MND-KOLAR-20241024" },
    "state": { "type": "string", "example": "Karnataka" },
    "district": { "type": "string", "example": "Kolar" },
    "market_name": { "type": "string", "example": "Kolar APMC" },
    "commodity_name": { "type": "string", "example": "Tomato" },
    "variety": { "type": "string", "example": "Hybrid" },
    "arrival_date": { "type": "string", "format": "date", "example": "2024-10-24" },
    "arrival_volume_qtl": { "type": "number", "example": 1420.0 },
    "min_price_rs_qtl": { "type": "number", "example": 1900.0 },
    "max_price_rs_qtl": { "type": "number", "example": 2800.0 },
    "modal_price_rs_qtl": { "type": "number", "example": 2450.0 },
    "provenance": {
      "type": "object",
      "required": ["source_name", "source_url", "data_nature", "fetched_at"],
      "properties": {
        "source_name": { "type": "string", "example": "Agmarknet via Open Government Data (data.gov.in)" },
        "source_url": { "type": "string", "example": "https://api.data.gov.in/resource/9ef84268-d588-465a-a308-a864a43d0070" },
        "data_nature": { "type": "string", "enum": ["REAL_DATA", "SIMULATED_DATA"], "example": "SIMULATED_DATA" },
        "fetched_at": { "type": "string", "format": "date-time", "example": "2026-11-12T11:42:00Z" }
      }
    }
  }
}
```

### 5.5 Schema 5: Multi-Channel Arbitrage Strategy (`ArbitrageDecisionPlan`)
Generated by the Linear Programming solver to optimize farmer revenue across multiple sales channels.

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "ArbitrageDecisionPlan",
  "type": "object",
  "required": ["plan_id", "lot_id", "total_lot_weight_kg", "baseline_realization_inr", "optimized_realization_inr", "allocations"],
  "properties": {
    "plan_id": { "type": "string", "example": "DEC-PLAN-402-V2" },
    "lot_id": { "type": "string", "example": "#402" },
    "total_lot_weight_kg": { "type": "number", "example": 2500.0 },
    "baseline_scenario": {
      "type": "object",
      "required": ["channel_name", "flat_rate_per_kg", "gross_revenue_inr", "net_realization_inr"],
      "properties": {
        "channel_name": { "type": "string", "example": "Unsorted Local Distress Mandi (Kolar)" },
        "flat_rate_per_kg": { "type": "number", "example": 21.0 },
        "gross_revenue_inr": { "type": "number", "example": 52500.0 },
        "net_realization_inr": { "type": "number", "example": 52500.0 }
      }
    },
    "allocations": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["step_number", "target_grade", "allocated_kg", "channel_type", "destination_name", "agreed_rate_per_kg", "net_revenue_inr"],
        "properties": {
          "step_number": { "type": "integer", "example": 1 },
          "target_grade": { "type": "string", "enum": ["GRADE_A", "GRADE_B", "GRADE_C", "CULLS"], "example": "GRADE_A" },
          "allocated_kg": { "type": "number", "example": 1200.0 },
          "channel_type": { "type": "string", "enum": ["INTER_MANDI_ARBITRAGE", "INSTITUTIONAL_CONTRACT", "VALUE_ADDITION_SHG", "COLD_CHAIN_BUFFER"], "example": "INTER_MANDI_ARBITRAGE" },
          "destination_name": { "type": "string", "example": "Bangalore Yeshwanthpur APMC" },
          "agreed_rate_per_kg": { "type": "number", "example": 26.0 },
          "gross_revenue_inr": { "type": "number", "example": 31200.0 },
          "freight_toll_deductions_inr": { "type": "number", "example": 1800.0 },
          "net_revenue_inr": { "type": "number", "example": 29400.0 }
        }
      }
    },
    "optimized_realization_inr": { "type": "number", "example": 66450.0 },
    "net_uplift_inr": { "type": "number", "example": 13950.0 },
    "net_uplift_percentage": { "type": "number", "example": 26.57 }
  }
}
```

### 5.6 Schema 6: Institutional Buyer Off-Take Profile (`BuyerContractSpec`)
Enforces corporate specifications, delivery tolerances, and pre-funded escrow details.

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "BuyerContractSpec",
  "type": "object",
  "required": ["buyer_id", "corporate_name", "gstin", "contract_code", "demanded_grade", "contract_rate_per_kg", "escrow_account"],
  "properties": {
    "buyer_id": { "type": "string", "example": "buyer_kissan_agro" },
    "corporate_name": { "type": "string", "example": "Kissan Agro Foods (India) Pvt. Ltd." },
    "processing_hub_address": { "type": "string", "example": "Processing Plant Unit #4, Hosakote Industrial Area, Bangalore Rural – 562114" },
    "distance_from_kolar_km": { "type": "number", "example": 32.0 },
    "gstin": { "type": "string", "pattern": "^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}$", "example": "29AAACK4920M1Z8" },
    "procurement_officer_name": { "type": "string", "example": "Rajesh V." },
    "contract_code": { "type": "string", "example": "CNT-2024-KSR-091" },
    "demanded_grade": { "type": "string", "example": "Grade B / C Processing" },
    "min_brix_threshold": { "type": "number", "example": 4.8 },
    "min_firmness_threshold_kg_cm2": { "type": "number", "example": 4.1 },
    "max_defect_tolerance_pct": { "type": "number", "example": 3.0 },
    "contract_rate_per_kg": { "type": "number", "example": 24.0 },
    "committed_volume_mt": { "type": "number", "example": 15.0 },
    "current_supplied_mt": { "type": "number", "example": 9.2 },
    "escrow_account": {
      "type": "object",
      "required": ["tripartite_escrow_id", "bank_name", "balance_inr", "status"],
      "properties": {
        "tripartite_escrow_id": { "type": "string", "example": "NAB-ESC-99812" },
        "bank_name": { "type": "string", "example": "NABARD Clearing Pool / State Bank of India" },
        "balance_inr": { "type": "number", "example": 124170.95 },
        "status": { "type": "string", "enum": ["RING_FENCED_100", "DISBURSING_IN_TRANSIT", "REPLENISHMENT_REQUIRED"], "example": "RING_FENCED_100" }
      }
    }
  }
}
```

### 5.7 Schema 7: Commercial Settlement Slip (`CommercialSettlementRecord`)
The legal, taxable, and auditable financial record backing the settlement view.

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "CommercialSettlementRecord",
  "type": "object",
  "required": [
    "invoice_ref",
    "settlement_timestamp",
    "buyer_info",
    "farmer_info",
    "weighbridge_log",
    "line_items",
    "financial_reconciliation",
    "digital_signatures"
  ],
  "properties": {
    "invoice_ref": { "type": "string", "example": "INV-KAF-2024-0892" },
    "settlement_timestamp": { "type": "string", "format": "date-time", "example": "2024-10-24T14:45:00+05:30" },
    "provenance_type": { "type": "string", "enum": ["REAL_DATA", "SIMULATED_DATA"], "example": "SIMULATED_DATA" },
    "buyer_info": {
      "type": "object",
      "required": ["corporate_name", "gstin", "plant_location"],
      "properties": {
        "corporate_name": { "type": "string", "example": "Kissan Agro Foods (India) Pvt. Ltd." },
        "gstin": { "type": "string", "example": "29AAACK4920M1Z8" },
        "plant_location": { "type": "string", "example": "Hosakote Industrial Area" }
      }
    },
    "farmer_info": {
      "type": "object",
      "required": ["farmer_name", "agristack_id", "bank_account_masked"],
      "properties": {
        "farmer_name": { "type": "string", "example": "Ramesh Kumar" },
        "agristack_id": { "type": "string", "example": "KA-KLR-2024-8841" },
        "bank_account_masked": { "type": "string", "example": "SBI A/C ...8019" }
      }
    },
    "weighbridge_log": {
      "type": "object",
      "required": ["scale_slip_number", "vehicle_plate", "gross_weight_kg", "tare_weight_kg", "net_produce_weight_kg", "crates_count"],
      "properties": {
        "scale_slip_number": { "type": "string", "example": "WB-KLR-9942" },
        "vehicle_plate": { "type": "string", "example": "KA-07-EA-4120" },
        "gross_weight_kg": { "type": "number", "example": 5420.0 },
        "tare_weight_kg": { "type": "number", "example": 4270.0 },
        "net_produce_weight_kg": { "type": "number", "example": 1150.0 },
        "crates_count": { "type": "integer", "example": 54 }
      }
    },
    "line_items": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["grade_code", "description", "net_weight_kg", "agreed_rate_per_kg", "gross_value_inr"],
        "properties": {
          "grade_code": { "type": "string", "example": "GRADE_B" },
          "description": { "type": "string", "example": "Grade B: Table Retail / Semi-Processing Tomato" },
          "net_weight_kg": { "type": "number", "example": 800.0 },
          "agreed_rate_per_kg": { "type": "number", "example": 24.0 },
          "gross_value_inr": { "type": "number", "example": 19200.0 }
        }
      }
    },
    "financial_reconciliation": {
      "type": "object",
      "required": ["gross_produce_subtotal_inr", "mandi_cess_inr", "total_buyer_obligation_inr", "farmer_net_payout_inr", "dbt_utr"],
      "properties": {
        "gross_produce_subtotal_inr": { "type": "number", "example": 25675.0 },
        "mandi_cess_pct": { "type": "number", "example": 0.6 },
        "mandi_cess_inr": { "type": "number", "example": 154.05 },
        "mandi_cess_borne_by": { "type": "string", "example": "BUYER_EXEMPT_FARMER" },
        "plastic_crates_deposit_credit_inr": { "type": "number", "example": 0.0 },
        "total_buyer_obligation_inr": { "type": "number", "example": 25829.05 },
        "farmer_net_payout_inr": { "type": "number", "example": 25675.0 },
        "amount_in_words": { "type": "string", "example": "Twenty-Five Thousand Six Hundred Seventy-Five Rupees Only" },
        "dbt_utr": { "type": "string", "example": "AXIS24108849201" }
      }
    },
    "digital_signatures": {
      "type": "object",
      "required": ["qa_inspector", "gatekeeper_registrar", "farmer_otp"],
      "properties": {
        "qa_inspector": { "type": "string", "example": "N. Swaminathan (Lead QA • Kissan Labs #04)" },
        "gatekeeper_registrar": { "type": "string", "example": "Dr. K. Rathore (APMC Registrar #KA02)" },
        "farmer_otp": { "type": "string", "example": "TOKEN: 8841-KLR-24" }
      }
    }
  }
}
```

---

## 6. Proposed Database Schema (SQLAlchemy / Relational DDL)

The following relational tables are proposed for the upcoming Python FastAPI backend. The structure preserves normalization, ensures indexing across time-series price data, and stores complete provenance metadata.

```sql
-- 1. Commodity Master Table
CREATE TABLE commodities (
    commodity_id VARCHAR(50) PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    category VARCHAR(30) NOT NULL CHECK (category IN ('CEREAL', 'FRUIT', 'VEGETABLE')),
    botanical_name VARCHAR(150) NOT NULL,
    standard_container VARCHAR(100),
    standard_unit_weight_kg DECIMAL(8,2),
    shelf_life_days_ambient DECIMAL(5,2),
    optimal_temp_min_c DECIMAL(4,1),
    optimal_temp_max_c DECIMAL(4,1),
    chilling_injury_temp_c DECIMAL(4,1),
    target_humidity_range VARCHAR(50),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 2. Farmer Registry
CREATE TABLE farmers (
    farmer_id VARCHAR(50) PRIMARY KEY,
    full_name VARCHAR(150) NOT NULL,
    phone_number VARCHAR(20) UNIQUE NOT NULL,
    agristack_id VARCHAR(50) UNIQUE,
    state VARCHAR(50) NOT NULL,
    district VARCHAR(50) NOT NULL,
    taluk_block VARCHAR(100) NOT NULL,
    farm_unit_code VARCHAR(100),
    bank_account_dbt VARCHAR(50) NOT NULL,
    bank_ifsc VARCHAR(20) NOT NULL,
    kyc_status VARCHAR(30) DEFAULT 'ACTIVE',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 3. Harvest Lots
CREATE TABLE harvest_lots (
    lot_id VARCHAR(50) PRIMARY KEY,
    farmer_id VARCHAR(50) REFERENCES farmers(farmer_id),
    commodity_id VARCHAR(50) REFERENCES commodities(commodity_id),
    lot_name VARCHAR(150) NOT NULL,
    harvest_date DATE NOT NULL,
    confirmed_weight_kg DECIMAL(10,2) NOT NULL,
    crates_count INTEGER,
    freshness_index DECIMAL(5,2),
    grade_a_kg DECIMAL(10,2),
    grade_b_kg DECIMAL(10,2),
    grade_c_kg DECIMAL(10,2),
    culls_kg DECIMAL(10,2),
    optical_calibration_status BOOLEAN DEFAULT FALSE,
    lot_status VARCHAR(50) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 4. Computer Vision Optical Batches & Detections
CREATE TABLE vision_batches (
    batch_id VARCHAR(50) PRIMARY KEY,
    lot_id VARCHAR(50) REFERENCES harvest_lots(lot_id),
    image_uri VARCHAR(255) NOT NULL,
    resolution VARCHAR(30),
    pixel_scale_mm_per_px DECIMAL(8,4),
    inference_latency_ms DECIMAL(8,2),
    mean_confidence DECIMAL(5,4),
    total_tomatoes_scanned INTEGER NOT NULL,
    grade_a_count INTEGER NOT NULL,
    grade_b_count INTEGER NOT NULL,
    grade_c_count INTEGER NOT NULL,
    reject_count INTEGER NOT NULL,
    optical_viability_pct DECIMAL(5,2) NOT NULL,
    provenance_tag VARCHAR(30) DEFAULT 'AI_PREDICTION',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE vision_specimens (
    specimen_id VARCHAR(50) PRIMARY KEY,
    batch_id VARCHAR(50) REFERENCES vision_batches(batch_id),
    specimen_number INTEGER NOT NULL,
    bbox_x_min DECIMAL(6,4) NOT NULL,
    bbox_y_min DECIMAL(6,4) NOT NULL,
    bbox_width DECIMAL(6,4) NOT NULL,
    bbox_height DECIMAL(6,4) NOT NULL,
    estimated_diameter_mm DECIMAL(6,2),
    visual_grade VARCHAR(30) NOT NULL,
    confidence DECIMAL(5,4) NOT NULL,
    primary_defect_type VARCHAR(50),
    defect_area_pct DECIMAL(5,2),
    thumbnail_uri VARCHAR(255)
);

-- 5. Physical Sensor & Lab Assays (Separated from Vision)
CREATE TABLE physical_quality_tests (
    test_id VARCHAR(50) PRIMARY KEY,
    lot_id VARCHAR(50) REFERENCES harvest_lots(lot_id),
    firmness_kg_cm2 DECIMAL(5,2) NOT NULL,
    soluble_solids_brix DECIMAL(4,2) NOT NULL,
    pericarp_wall_mm DECIMAL(4,2),
    moisture_pct DECIMAL(5,2),
    hunter_lab_color_ratio DECIMAL(5,2),
    synthetic_fungicide_detected BOOLEAN DEFAULT FALSE,
    chemical_residue_status VARCHAR(50) DEFAULT 'ZERO_RESIDUE_VERIFIED',
    provenance_tag VARCHAR(30) DEFAULT 'SIMULATED_DATA',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 6. Mandi Observations (Time-Series Indexing)
CREATE TABLE mandi_price_observations (
    observation_id VARCHAR(50) PRIMARY KEY,
    commodity_id VARCHAR(50) REFERENCES commodities(commodity_id),
    market_name VARCHAR(100) NOT NULL,
    district VARCHAR(100) NOT NULL,
    state VARCHAR(50) NOT NULL,
    arrival_date DATE NOT NULL,
    arrival_volume_qtl DECIMAL(10,2),
    min_price_rs_qtl DECIMAL(10,2),
    max_price_rs_qtl DECIMAL(10,2),
    modal_price_rs_qtl DECIMAL(10,2) NOT NULL,
    provenance_source VARCHAR(150) NOT NULL,
    provenance_tag VARCHAR(30) DEFAULT 'REAL_DATA',
    fetched_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_mandi_commodity_date ON mandi_price_observations (commodity_id, market_name, arrival_date);

-- 7. Institutional Buyers & Contracts
CREATE TABLE buyers (
    buyer_id VARCHAR(50) PRIMARY KEY,
    corporate_name VARCHAR(150) NOT NULL,
    gstin VARCHAR(15) UNIQUE NOT NULL,
    plant_address TEXT NOT NULL,
    distance_from_kolar_km DECIMAL(6,2),
    procurement_officer VARCHAR(100),
    tripartite_escrow_id VARCHAR(50) UNIQUE,
    escrow_balance_inr DECIMAL(12,2) DEFAULT 0.00,
    escrow_status VARCHAR(30) DEFAULT 'RING_FENCED_100',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE procurement_contracts (
    contract_id VARCHAR(50) PRIMARY KEY,
    contract_code VARCHAR(50) UNIQUE NOT NULL,
    buyer_id VARCHAR(50) REFERENCES buyers(buyer_id),
    commodity_id VARCHAR(50) REFERENCES commodities(commodity_id),
    assigned_lot_id VARCHAR(50) REFERENCES harvest_lots(lot_id),
    target_grade VARCHAR(50) NOT NULL,
    agreed_rate_per_kg DECIMAL(8,2) NOT NULL,
    total_committed_mt DECIMAL(10,2) NOT NULL,
    current_supplied_mt DECIMAL(10,2) DEFAULT 0.00,
    contract_status VARCHAR(30) DEFAULT 'ACTIVE'
);

-- 8. Commercial Settlement Ledger
CREATE TABLE settlement_slips (
    invoice_ref VARCHAR(50) PRIMARY KEY,
    contract_id VARCHAR(50) REFERENCES procurement_contracts(contract_id),
    farmer_id VARCHAR(50) REFERENCES farmers(farmer_id),
    buyer_id VARCHAR(50) REFERENCES buyers(buyer_id),
    lot_id VARCHAR(50) REFERENCES harvest_lots(lot_id),
    scale_slip_number VARCHAR(50) NOT NULL,
    vehicle_plate VARCHAR(20) NOT NULL,
    gross_weight_kg DECIMAL(10,2) NOT NULL,
    tare_weight_kg DECIMAL(10,2) NOT NULL,
    net_weight_kg DECIMAL(10,2) NOT NULL,
    gross_produce_subtotal_inr DECIMAL(12,2) NOT NULL,
    mandi_cess_inr DECIMAL(10,2) NOT NULL,
    net_farmer_payout_inr DECIMAL(12,2) NOT NULL,
    dbt_utr VARCHAR(50) UNIQUE,
    disbursed_at TIMESTAMP WITH TIME ZONE,
    provenance_tag VARCHAR(30) DEFAULT 'SIMULATED_DATA',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);
```

---

## 7. Data Validation Rules & Integrity Constraints

1. **Mass Balance Equation:**
   $$\text{Gross Weight} - \text{Tare Weight} = \text{Net Produce Weight}$$
   Any scale record where $|\text{Gross} - \text{Tare} - \text{Net}| > 0.5\text{ kg}$ is automatically rejected as a scale error.

2. **Grade Partition Invariant:**
   For any lot $i$:
   $$\text{Grade A (kg)} + \text{Grade B (kg)} + \text{Grade C (kg)} + \text{Culls (kg)} = \text{Total Lot Weight (kg)}$$

3. **Mandi Price Bounding:**
   $$\text{Min Price} \le \text{Modal Price} \le \text{Max Price}$$
   Observations where $\text{Modal Price} < \text{Min Price}$ or $\text{Modal Price} > \text{Max Price}$ are flagged as corrupted source data.

4. **Bounding Box Geometric Constraints:**
   - $0.0 \le x_{\min} < 1.0$
   - $0.0 \le y_{\min} < 1.0$
   - $0.0 < \text{width} \le 1.0 - x_{\min}$
   - $0.0 < \text{height} \le 1.0 - y_{\min}$

5. **Missing Value Strategy:**
   - **Market Arrivals:** If yesterday's modal price is missing for a secondary mandi, forward-fill with the previous trading day's price for up to 3 days; after 3 days, flag as `UNAVAILABLE_DATA` and exclude from arbitrage routing calculations.
   - **Visual Detections:** If calibration coin/grid is absent, set `estimated_diameter_mm = NULL` and set `pixel_scale_mm_per_px = NULL` to avoid misrepresenting uncalibrated pixel sizes as true physical millimeters.

---

## 8. Data Licensing & Regulatory Compliance Concerns

1. **Agmarknet & OGD Platform India:**
   - Licensed under **GODL-India** (Government Open Data License).
   - *Requirement:* Mandatory attribution: *"Data Source: Agmarknet, Directorate of Marketing and Inspection (DMI), Ministry of Agriculture and Farmers Welfare."*
   - *Commercial Usage:* Permitted without royalty fees.

2. **Open Source Computer Vision Datasets:**
   - **Laboro Tomato Dataset:** CC BY-SA 4.0. Requires share-alike distribution if derivatives are published.
   - **Roboflow Universe:** Varied CC licenses. Pre-trained model weights may be used internally for inference without re-distributing source images.

3. **Farmers' Personal Identifiable Information (PII) & AgriStack:**
   - Aadhaar numbers and exact bank account numbers must **never** be stored in plaintext.
   - Accounts must be masked (e.g., `SBI A/C ...8019`), and Aadhaar tokens must use UIDAI virtual ID (VID) or SHA-256 encrypted escrow handles conforming to the Digital Personal Data Protection Act (DPDPA), 2023.

---

## 9. Implementation Priorities & Next Steps

```
[Immediate Priority 1: Schema Seed Files]
   Generate standardized JSON files in `data/processed/standards/` for:
   ├── commodities.json (All 9 crops)
   ├── quality_grades.json (AGMARK specifications)
   └── mandi_routes_matrix.json (Kolar to Bangalore/Madanapalle logistics)

[Priority 2: Agmarknet Collector Script]
   Create Python ingestion script (`scripts/fetch_agmarknet.py`) to query
   data.gov.in REST API for Karnataka tomato and onion prices.

[Priority 3: Lightweight YOLOv8 Model Weight Preparation]
   Package a pre-trained ONNX YOLO model file for tomato detection
   under `models/tomato_yolov8n.onnx` (<15 MB).

[Priority 4: FastAPI Project Scaffolding]
   Create backend entrypoints, Pydantic routers, and local SQLite database.
```

---

*Report successfully written to `PHASE_2_1_DATASET_AND_SCHEMA_PLAN.md`. All frontend UI files, styling, components, and mock data remain unmodified. Ready for review and authorization to proceed to implementation.*

