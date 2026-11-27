# ANVAYA NOVA — Bio-Quality AI Core
## Phase 2: Agricultural Intelligence Integration — Project Audit Report

**Date of Audit:** November 12, 2026  
**Auditor:** Agentic AI Engineering Assistant  
**Status:** Audit Completed • Pending Approval for Implementation  
**Workspace:** `C:\Users\Dell\New project folder`  
**Current Phase:** Phase 2 Planning & Architectural Discovery  

---

## Executive Summary

A comprehensive read-only audit of the **ANVAYA NOVA — Bio-Quality AI Core** project was conducted prior to implementing Phase 2 (Agricultural Intelligence Integration). 

The Phase 1 recreation of the Stitch AI UI designs is **100% complete, visually verified, and structurally stable**. All six core pages, responsive viewport variations (desktop, tablet, mobile), navigational drawers, modals, SVG charting primitives, and custom styling are functioning cleanly with zero build errors and zero runtime exceptions.

However, from an **agricultural intelligence and backend perspective**, the platform is currently operating as a **pure frontend client**:
- All computer vision predictions, defect masks, and optical telemetry are hardcoded from static cropped screenshots.
- All mandi price feeds and benchmark spreads are statically populated from mock TypeScript structures.
- Market trends, historical price bands, and arrival volume gauges are rendered from static SVG coordinates.
- Decision support and arbitrage optimizations are calculated using local, simplified client-side formulas rather than mathematical programming or predictive AI models.
- Procurement contracts, escrow vaults, and settlement invoices are simulated with mock state and alert dialogs.
- **Zero datasets, zero database files, zero machine learning models, and zero backend service files currently exist in the repository.**

This report establishes the baseline architecture, details existing versus simulated capabilities, catalogs the required agricultural datasets, and proposes a production-grade FastAPI + ML backend integration strategy.

---

## 1. Existing Project Structure & Architecture

### 1.1 Technical Stack & Dependencies
- **Core Framework:** React 18.3.1 with TypeScript 5.7.3
- **Bundler & Build Tool:** Vite 6.1.0
- **CSS & Design System:** Tailwind CSS 3.4.17, PostCSS 8.5.2, Autoprefixer 10.4.20
- **Iconography:** Lucide React 0.475.0
- **Utility Libraries:** `clsx` (2.1.1), `tailwind-merge` (3.0.1)
- **Node Environment:** Node.js v24.15.0 / npm 11.12.1

### 1.2 Directory Topology
```
C:\Users\Dell\New project folder\
├── index.html                           # Single page application entrypoint
├── package.json                         # Dependencies and build scripts
├── tsconfig.json                        # Main TypeScript configuration
├── tsconfig.node.json                   # Vite node configuration
├── vite.config.ts                       # Vite bundler configuration (port 3000, alias @/*)
├── tailwind.config.js                   # Custom agricultural palette and shadow definitions
├── postcss.config.js                    # PostCSS Tailwind/Autoprefixer pipeline
├── README.md                            # Phase 1 project overview and execution instructions
├── ui_reference/                        # Original source design archives (preserved)
│   ├── desktop/                         # 6 desktop reference screenshots
│   ├── mobile/                          # 13 mobile reference screenshots
│   └── source_zips/                     # 3 original ZIP archives
└── src/
    ├── main.tsx                         # React root mount
    ├── App.tsx                          # Top-level page router and state container
    ├── vite-env.d.ts                    # Asset type declarations (.png, .jpg, .svg)
    ├── assets/
    │   └── images/                      # Cropped visual assets from reference designs
    │       ├── basket_scan.png          # YOLO-annotated tomato basket scan
    │       ├── telemetry_box.png        # Vision AI sample box with defect bounding boxes
    │       ├── yard_intake.png          # Kolar APMC South Yard Intake camera photo
    │       ├── agristack_qr.png         # AgriStack Verified QR badge
    │       ├── slip_inspection.png      # Settlement slip optical inspection thumbnail
    │       ├── farmer_avatar.png        # Farmer user profile picture
    │       ├── specimen_01.png          # Specimen #01 thumbnail (Grade A)
    │       ├── specimen_08.png          # Specimen #08 thumbnail (Grade B)
    │       └── specimen_14.png          # Specimen #14 thumbnail (Blossom End Rot reject)
    ├── components/
    │   ├── common/
    │   │   ├── Badge.tsx                # Contextual status badges
    │   │   ├── DisclaimerBanner.tsx     # Demonstration data disclaimer banners
    │   │   └── Modal.tsx                # Accessible backdrop dialog system
    │   ├── navigation/
    │   │   ├── DesktopSidebar.tsx       # 250px sticky sidebar with badge counters
    │   │   ├── TopHeader.tsx            # Desktop header with lot switcher and viewport toggle
    │   │   ├── MobileHeader.tsx         # Mobile header matching Header.png
    │   │   ├── MobileBottomNav.tsx      # Mobile bottom navbar matching Nav.png
    │   │   └── MobileDrawer.tsx         # Slide-over aside navigation matching Aside.png
    │   └── charts/
    │       ├── APMCPriceTrajectoryChart.tsx  # Interactive SVG trajectory chart
    │       ├── DailyArrivalPressureChart.tsx # Hourly arrival volume dual-bar chart
    │       └── CircularFreshnessScore.tsx    # SVG circular freshness progress ring
    ├── layouts/
    │   └── AppLayout.tsx                # Responsive layout container with device framing
    ├── pages/
    │   ├── FarmerDashboardPage.tsx      # Page 1: Farmer Dashboard
    │   ├── TomatoQualityAnalyzerPage.tsx# Page 2: Tomato Quality Analyzer
    │   ├── MandiMarketAnalysisPage.tsx  # Page 3: Mandi Market Analysis
    │   ├── FarmerDecisionSupportPage.tsx# Page 4: Farmer Decision Support
    │   ├── MultiBuyerProcurementPage.tsx# Page 5: Multi-Buyer Procurement Desk
    │   └── SettlementSlipPage.tsx       # Page 6: Institutional Settlement Slip
    ├── data/
    │   ├── types.ts                     # TypeScript data interfaces
    │   └── mockData.ts                  # Hardcoded demonstration datasets
    └── styles/
        └── index.css                    # Tailwind directives and custom scrollbar styling
```

---

## 2. Existing Frontend Functionality

### 2.1 Navigation & Shell Architecture
- **Desktop Navigation:** Persistent left sidebar with active state highlighting across all primary pages, navigation counter badges (`AI Live`, `24 Mandis`, `3 Lots`, `12 Matches`), and bottom user profile card (Dr. K. Rathore).
- **Header Controls:** Search bar, Active Lot dropdown switcher (`Lot #402`, `Lot #398`, `Lot #405`), Agmarknet live pulsing connection dot, interactive Notification drawer with live activity polling items, settings dialog trigger, and farmer avatar.
- **Device Viewport Toggle:** Built-in viewport mode switcher in `TopHeader.tsx` allowing developers and auditors to preview the app in `Desktop` (fluid), `Tablet` (max 820px), or `Mobile` (max 420px mobile frame) matching mobile screenshots.
- **Mobile Navigation:** Top mobile header (`MobileHeader.tsx`), bottom navigation bar (`MobileBottomNav.tsx`) with 4 primary destinations, and full slide-over drawer (`MobileDrawer.tsx`) with language selector and version pill.

### 2.2 Reusable Components
1. **`Badge.tsx`:** Standardized badges with 7 variants (`green`, `amber`, `red`, `dark`, `neutral`, `blue`, `outline`) and 3 size scales.
2. **`DisclaimerBanner.tsx`:** Demonstration data disclaimers available in full banner, compact card, and statutory technical disclaimer modes.
3. **`Modal.tsx`:** Accessible modal window with backdrop click-to-dismiss, `Escape` key capture, and background scroll locking.
4. **`CircularFreshnessScore.tsx`:** SVG circular ring parameterized by score (0–100) and defect length calculation.
5. **`APMCPriceTrajectoryChart.tsx`:** SVG line and area chart featuring multi-series rendering (Kolar modal, Bangalore modal, spread band), coordinate scaling, and hover state tooltips.
6. **`DailyArrivalPressureChart.tsx`:** Dual-bar hourly arrival visualizer with baseline vs today comparison.

### 2.3 Client-Side State & Dynamic Calculations
While backend-disconnected, several pages feature genuine client-side state and mathematical models:
- **`MandiMarketAnalysisPage.tsx` — Dynamic Freight & Net Arbitrage Calculator:**
  - Dynamic state: `lotSizeQtl` (default 60), `fuelToll` (default ₹1,800), `cessPerQtl` (default ₹15).
  - Live calculations:
    $$\text{Gross Premium} = \text{lotSizeQtl} \times 150$$
    $$\text{Transit Overhead} = \text{fuelToll} + (\text{lotSizeQtl} \times \text{cessPerQtl})$$
    $$\text{Net Arbitrage} = \text{Gross Premium} - \text{Transit Overhead}$$
  - Live UI update of Gross Price Premium, Transit Overhead, and Net Arbitrage Advantage upon changing inputs.
- **`FarmerDecisionSupportPage.tsx` — Simulation Sandbox (What-If Calculator):**
  - Dynamic state: `splitRatio` (0–100% Grade A Bangalore vs Kolar) and `divertRatio` (0–100% Grade C Puree).
  - Live calculations:
    $$\text{Simulated Grade A} = (1200 \times \frac{r_A}{100} \times 26) + (1200 \times \frac{100 - r_A}{100} \times 24.5)$$
    $$\text{Simulated Grade B} = 800 \times 24$$
    $$\text{Simulated Grade C} = (350 \times \frac{r_C}{100} \times 32) + (350 \times \frac{100 - r_C}{100} \times 14.5)$$
    $$\text{Net Realization} = \text{Round}(\text{SimA} + \text{SimB} + \text{SimC} - 1800)$$
    $$\text{Net Uplift} = \text{Net Realization} - 52,500$$
  - Real-time updates of farmer realization, uplift counter, and proportional color bar.
- **`TomatoQualityAnalyzerPage.tsx` — Viewport & Inspection State:**
  - Tab state (`boxes`, `labels`, `heatmap`, `mask`) with CSS blend-mode filters.
  - Interactive zoom scaler (`scale(zoomLevel)` from 0.9x to 1.5x).
  - Timed asynchronous scan simulator (`isScanning` spinner for 1.2s).
  - Modals for 24-unit specimen audit and FSSAI certificate preview.
- **`SettlementSlipPage.tsx` — Document Layout & Print Action:**
  - Real browser printing via `window.print()`.
  - Itemized mathematical verification:
    $$800\text{ kg} \times ₹24.00 = ₹19,200.00$$
    $$350\text{ kg} \times ₹18.50 = ₹6,475.00$$
    $$\text{Subtotal} = ₹25,675.00$$
    $$\text{Mandi Cess (0.6\%)} = ₹154.05$$
    $$\text{Buyer Obligation} = ₹25,829.05$$
    $$\text{Farmer Net DBT Payout} = ₹25,675.00$$

---

## 3. Simulated versus Implemented Functionality Matrix

| Page / Capability | Feature Component | Current Implementation Status | Gap / Simulation Description |
|---|---|---|---|
| **1. Farmer Dashboard** | Freshness Index (90.1%) | ✅ UI Implemented (SVG Ring) | ⚠️ **Simulated**: Hardcoded constant in `mockData.ts`; not derived from image analysis. |
| | Lot Quality Breakdown (48/32/14/6%) | ✅ UI Implemented (Stacked Bar) | ⚠️ **Simulated**: Static lot proportions; not connected to batch weighing or sorting. |
| | Kolar APMC Benchmark (₹2,450) | ✅ UI Implemented (Card) | ⚠️ **Simulated**: Hardcoded mock data; not fetched from Agmarknet API. |
| | Gross Arbitrage Yield (₹66,450) | ✅ UI Implemented (Hero Card) | ⚠️ **Simulated**: Fixed calculation based on mock price spreads. |
| | Vision AI Sample Box | ✅ UI Implemented (Cropped Asset) | ⚠️ **Simulated**: Static image `telemetry_box.png`; no live inference or camera stream. |
| | APMC Price Trends Chart | ✅ UI Implemented (Interactive SVG) | ⚠️ **Simulated**: Static 7-day data array in component. |
| | Decision Support Action Cards | ✅ UI Implemented (Navigates to pages) | ⚠️ **Simulated**: Pre-scripted recommendations; no optimization engine. |
| | Cold Chain Sensor #7 | ✅ UI Implemented (Card & Alert) | ⚠️ **Simulated**: Static 12°–15°C reading; no IoT/sensor webhook. |
| | Live Activity Log | ✅ UI Implemented (Feed List) | ⚠️ **Simulated**: Static array `RECENT_ACTIVITIES`; no WebSocket/polling. |
| **2. Tomato Quality Analyzer** | Optical Harvest Basket View | ✅ UI Implemented (Interactive Pan/Zoom) | ⚠️ **Simulated**: Static raster `basket_scan.png` with annotations baked into graphic. |
| | YOLOv8-X Inference Specs | ✅ UI Implemented (Header Badge) | ⚠️ **Simulated**: Text claim ("412ms", "96.4%"); no actual model execution. |
| | Annotation Filter Modes | ✅ UI Implemented (Tabs & CSS overlays) | ⚠️ **Simulated**: CSS blend modes simulate heatmaps/masks; no segmentation tensors. |
| | Batch Quality Index (24 Units) | ✅ UI Implemented (Metrics & Grid) | ⚠️ **Simulated**: Hardcoded metrics (Firmness 4.8, Brix 5.2°, Pericarp 6.4mm). |
| | Specimen Signatures (#01, #08, #14) | ✅ UI Implemented (List & 24-unit modal) | ⚠️ **Simulated**: Fixed specimens with cropped raster thumbnails. |
| | Analyze Harvest Basket Action | ✅ UI Implemented (1.2s loading state) | ⚠️ **Simulated**: Timer triggers browser alert; no image upload or tensor processing. |
| | FSSAI Certificate Generation | ✅ UI Implemented (Modal Preview) | ⚠️ **Simulated**: HTML modal; no cryptographic PDF signing backend. |
| **3. Mandi Market Analysis** | Agmarknet Filters (Commodity/APMC) | ✅ UI Implemented (Dropdown Cards) | ⚠️ **Simulated**: Dropdown UI triggers no backend query. |
| | Trajectory & Volatility Chart | ✅ UI Implemented (SVG Chart) | ⚠️ **Simulated**: Fixed trajectory coordinates; no time-series database. |
| | Inter-Mandi Arbitrage Matrix | ✅ UI Implemented (Table) | ⚠️ **Simulated**: Static prices for 4 mandis. |
| | Freight & Arbitrage Calculator | ✅ **Implemented** (Dynamic JS Math) | ⚠️ **Simulated**: Uses user slider inputs, but base spread (+₹150) is hardcoded. |
| | Hourly Arrival Pressure Chart | ✅ UI Implemented (Bar Chart) | ⚠️ **Simulated**: Hardcoded hourly array (04:00 to 16:00). |
| | Yard Cam 03: Gate Influx | ✅ UI Implemented (Photo Card) | ⚠️ **Simulated**: Static photo `yard_intake.png`; no RTSP/HLS stream. |
| | Price Surge/Drop Alert Rules | ✅ UI Implemented (Toggles & Modal) | ⚠️ **Simulated**: State toggles; no SMS/WhatsApp Twilio or Gupshup integration. |
| | Reefer Truck Dispatch | ✅ UI Implemented (Modal) | ⚠️ **Simulated**: Modal confirmation triggers browser alert; no TMS integration. |
| **4. Farmer Decision Support** | Baseline vs Multi-Channel Hero | ✅ UI Implemented (Hero Component) | ⚠️ **Simulated**: Fixed static baseline (₹52,500) and recommendation (₹66,450). |
| | 4-Step Action Roadmap | ✅ UI Implemented (Interactive Cards) | ⚠️ **Simulated**: Hardcoded steps linking to other UI screens. |
| | Simulation Sandbox | ✅ **Implemented** (Dynamic Sliders & Math) | ⚠️ **Simulated**: Math runs in browser; underlying grade prices are hardcoded. |
| | Timing & Arrival Window | ✅ UI Implemented (Card & Mini Curve) | ⚠️ **Simulated**: Static recommendation (04:30–07:00 AM) and peak price. |
| | Farmer Consultation Desk | ✅ UI Implemented (Hotline Modals) | ⚠️ **Simulated**: Modal triggers browser alert; no WebRTC/telephony integration. |
| **5. Procurement & Contracts** | Active Contracts Overview | ✅ UI Implemented (5 KPI Cards) | ⚠️ **Simulated**: Fixed stats (₹18.40L volume, ₹14.85L escrow, 45.2 MT). |
| | Contracts Table (5 Off-Takers) | ✅ UI Implemented (Filterable Cards) | ⚠️ **Simulated**: Static buyer records in `mockData.ts`. |
| | 5-Step Fulfillment Sequence | ✅ UI Implemented (Stage Tracker) | ⚠️ **Simulated**: Stage 3 (KA-07-EA-4120 weighbridge) is statically set to active. |
| | Escrow Liquidity Vault | ✅ UI Implemented (Account List) | ⚠️ **Simulated**: Mock bank accounts and balances; no core banking API. |
| | Supply vs Demand Gauges | ✅ UI Implemented (Ratio Indicators) | ⚠️ **Simulated**: Static deficits/surpluses. |
| | Spot Tender Matching | ✅ UI Implemented (RFQ Card & Action) | ⚠️ **Simulated**: Static tender #RFQ-5512; action triggers browser alert. |
| | Compliance Checklist | ✅ UI Implemented (3 Verification Cards) | ⚠️ **Simulated**: Actions trigger mock confirmation alerts. |
| **6. Settlement Slip** | Commercial Tax Invoice Document | ✅ UI Implemented (Full Receipt) | ⚠️ **Simulated**: Fixed data for KAF invoice `INV-KAF-2024-0892`. |
| | Computer Vision Inspection Log | ✅ UI Implemented (Thumb & 6 Metrics) | ⚠️ **Simulated**: Static cropped image and hardcoded metrics. |
| | Weighbridge Custody Transfer Log | ✅ UI Implemented (Gross/Tare/Net) | ⚠️ **Simulated**: Fixed weights (Gross 5,420 kg, Tare 4,270 kg, Net 1,150 kg). |
| | Line Item Billing Table | ✅ UI Implemented (Math Verified) | ⚠️ **Simulated**: Static quantities and prices. |
| | Buyer Charges vs Farmer Payout | ✅ UI Implemented (Reconciliation) | ⚠️ **Simulated**: Fixed DBT UTR `AXIS24108849201`. |
| | Tripartite Signatures | ✅ UI Implemented (3 Sealed Badges) | ⚠️ **Simulated**: Static names and mock OTP tokens. |
| | QR Code Verification | ✅ UI Implemented (Cropped PNG) | ⚠️ **Simulated**: Raster image from design; not a scannable dynamic QR. |
| | Print / Export Action | ✅ **Implemented** (`window.print()`) | Operates natively in browser. |

---

## 4. Agricultural Data Requirements

To transform ANVAYA NOVA from a demonstration interface into an intelligent agricultural system, ten distinct datasets and data pipelines must be integrated. 

### 4.1 Dataset Catalog & Specification

#### Dataset 1: Tomato Optical Detection & Defect Localization
- **Purpose:** Power the Computer Vision inference in the *Tomato Quality Analyzer* and *Vision AI Telemetry*. Detect individual tomato specimens in harvest crates/baskets and localize surface defects.
- **Required Fields / Annotations:**
  - `image_id`: Unique image filename / URI.
  - `bbox`: `[x_min, y_min, width, height]` (normalized 0.0–1.0).
  - `class_id`: Classification category:
    - `0`: Fresh Grade A (blemish-free, firm)
    - `1`: Fresh Grade B (minor cosmetic marks, market-viable)
    - `2`: Fresh Grade C (processing/sauce grade, softening)
    - `3`: Blossom End Rot (necrotic black spot)
    - `4`: Sunscald / Yellow Shoulder
    - `5`: Radial / Concentric Cracking
    - `6`: Pest Borehole / Larvae Puncture
  - `confidence`: Confidence threshold (0.00–1.00).
- **Expected Format:** YOLO annotation format (`.txt` per image) or COCO JSON format (`annotations.json`), paired with high-resolution RGB images (`.jpg`, `.png`).
- **Exists in Project?** ❌ **No**. Only single cropped screenshot `basket_scan.png` exists.
- **External Source Required?** ✅ **Yes**. Open datasets (e.g., Laboro Tomato Dataset, Roboflow Tomato Quality & Defect Detection, Kaggle Fresh & Rotten Fruits) supplemented by local field images from Kolar.

#### Dataset 2: Tomato Freshness & Ripeness Classification
- **Purpose:** Compute the Freshness Index (0–100%) and determine maturity stages for shelf-life estimation.
- **Required Fields:**
  - `sample_id`: Specimen identifier.
  - `ripeness_stage`: `Green` | `Breaker` | `Turning` | `Pink` | `Light Red` | `Red` | `Overripe / Decayed`.
  - `color_score_hunter_lab`: `L`, `a`, `b` values (especially $a/b$ ratio).
  - `usda_lycopene_class`: Class 1 to Class 6.
  - `days_from_harvest`: Integer days elapsed.
  - `ambient_temperature_c`: Storage temperature during measurement.
  - `freshness_decay_pct`: Calculated freshness percentage (0.0–100.0%).
- **Expected Format:** Tabular CSV / Parquet paired with labeled cropped tomato specimen images.
- **Exists in Project?** ❌ **No**.
- **External Source Required?** ✅ **Yes**. Academic post-harvest physiology datasets (e.g., USDA Agricultural Research Service standards, ICAR-IIHR Bengaluru post-harvest tomato maturity scales).

#### Dataset 3: Commercial Agricultural Grading Standards (AGMARK & ICAR)
- **Purpose:** Map optical sensor readings to official Indian and international commercial trade grades (Grade A Premium, Grade B Retail, Grade C Processing, Culls).
- **Required Fields:**
  - `grade_code`: `Grade_A_Export`, `Grade_B_Table`, `Grade_C_Processing`, `Cull_Compost`.
  - `min_diameter_mm`, `max_diameter_mm`: Sizing boundaries (e.g., 48–72mm).
  - `min_firmness_kg_cm2`: Minimum flesh firmness (e.g., $\ge 4.2\text{ kg/cm}^2$).
  - `min_brix_degrees`: Minimum soluble solids (e.g., $\ge 4.8^\circ\text{Bx}$).
  - `max_surface_defect_pct`: Maximum tolerable defect area (e.g., $<3.0\%$).
  - `pericarp_wall_thickness_mm`: Wall thickness threshold (e.g., $\ge 6.0\text{ mm}$ for long transit).
  - `tolerance_decay_pct`: Rejection limit (e.g., $<5.0\%$).
- **Expected Format:** Configuration JSON or relational database reference table (`grades_standard.json`).
- **Exists in Project?** ❌ **No** (embedded as text in UI only).
- **External Source Required?** ✅ **Yes**. Official AGMARK (Agricultural Produce Grading and Marking Act) standards for tomatoes & ICAR-Agmark specification guidelines.

#### Dataset 4: Daily Mandi Arrivals & Price Observations (Agmarknet)
- **Purpose:** Power the *Mandi Market Analysis* top cards, arrival inflow metrics, trading bands, and inter-mandi spreads.
- **Required Fields:**
  - `state_name`: e.g., "Karnataka".
  - `district_name`: e.g., "Kolar", "Bangalore Rural", "Chikkaballapura".
  - `market_name`: e.g., "Kolar APMC", "Bangalore (Yeshwanthpur)", "Chintamani", "Madanapalle".
  - `commodity_name`: "Tomato".
  - `variety`: "Hybrid", "Local", "Shivam", "US-440".
  - `arrival_date`: Date (`YYYY-MM-DD`).
  - `arrival_quantity_qtl`: Volume arrived in Quintals.
  - `min_price_rs_qtl`: Lowest trade price recorded.
  - `max_price_rs_qtl`: Highest trade price recorded.
  - `modal_price_rs_qtl`: Most frequent transaction price recorded.
- **Expected Format:** Relational SQL tables or periodic JSON/CSV pull.
- **Exists in Project?** ❌ **No** (hardcoded in `src/data/mockData.ts`).
- **External Source Required?** ✅ **Yes**. Government of India Open Government Data (OGD) Platform / Agmarknet API (`data.gov.in` Mandi Wholesale Price API).

#### Dataset 5: Historical Mandi Price Time-Series
- **Purpose:** Render the 7-day, 30-day, and seasonal trajectory curves in `APMCPriceTrajectoryChart.tsx`, computing 7-day moving averages and trading bands.
- **Required Fields:**
  - `market_id`: Mandi identifier.
  - `date`: Daily timestamp.
  - `modal_price`: Modal price per quintal.
  - `moving_avg_7d`: Computed rolling 7-day mean.
  - `spread_band_lower`: Lower percentile boundary (e.g., 10th percentile).
  - `spread_band_upper`: Upper percentile boundary (e.g., 90th percentile).
  - `daily_inflow_qtl`: Total quintals transacted.
- **Expected Format:** Time-series Parquet or PostgreSQL TimescaleDB hypertable.
- **Exists in Project?** ❌ **No**.
- **External Source Required?** ✅ **Yes**. Aggregated historical Agmarknet database (2022–2026 historical records).

#### Dataset 6: Logistics, Tolls, and Inter-Mandi Freight Routes
- **Purpose:** Compute net realization and transport overhead in the *Dynamic Freight & Net Arbitrage Calculator* and *Farmer Decision Support*.
- **Required Fields:**
  - `origin_node`: e.g., "Kolar APMC Hub" / "Srinivaspur Block".
  - `destination_mandi`: e.g., "Bangalore Yeshwanthpur", "Madanapalle APMC".
  - `distance_km`: One-way driving distance (e.g., 68 km).
  - `route_highway`: e.g., "NH75".
  - `transit_time_minutes`: Estimated travel duration.
  - `toll_charges_inr`: Total toll barrier charges.
  - `base_diesel_rate_km`: Transport hauling rate per km for standard commercial vehicles (e.g., Tata 407 / Ashok Leyland).
  - `unloading_cess_per_qtl`: Mandi labor and gate unloading levy (₹/Qtl).
- **Expected Format:** GeoJSON or relational distance-cost lookup table.
- **Exists in Project?** ❌ **No** (fixed figures hardcoded in component).
- **External Source Required?** ✅ **Yes**. OpenRouteService / OSRM distance matrix and Karnataka State Transport levy schedule.

#### Dataset 7: Post-Harvest Shelf Life & Cold Storage Respiration Curves
- **Purpose:** Power the *Storage & Cold Chain* warning and *Preservation Protocol* recommendations in Decision Support.
- **Required Fields:**
  - `crop_stage`: e.g., "Firm-Ripe Red".
  - `storage_temp_c`: Storage ambient temperature.
  - `relative_humidity_pct`: Relative humidity range.
  - `respiration_rate_mg_co2_kg_h`: Respiration intensity.
  - `ethylene_production_rate`: Ethylene synthesis rate.
  - `est_shelf_life_days`: Remaining marketable days.
  - `chilling_injury_risk`: Boolean flag for temperatures $<10^\circ\text{C}$.
  - `holding_cost_per_crate_day`: Subsidized cold store rate (e.g., ₹1.20/crate/day).
- **Expected Format:** CSV / JSON post-harvest lookup model.
- **Exists in Project?** ❌ **No**.
- **External Source Required?** ✅ **Yes**. Indian Council of Agricultural Research (ICAR) post-harvest engineering guidelines.

#### Dataset 8: Value-Addition Processing Conversions & Formulations
- **Purpose:** Power the *Value-Addition Cluster* (Mulbagal Mahila SHG Solar Puree) costing sheet and recipe calculations.
- **Required Fields:**
  - `recipe_id`: e.g., `SHG-09`.
  - `input_raw_produce_kg`: Raw tomato input required (e.g., 350 kg Grade C).
  - `min_input_brix`: Minimum sugar content required (e.g., 4.5°).
  - `output_paste_kg`: Concentrated product output (e.g., 70 kg at 28–30% Brix).
  - `conversion_ratio`: Input to output factor (e.g., 5:1).
  - `processing_cost_per_kg`: Labor, solar dehydration, and consumable expense (₹/kg).
  - `packaging_cost_unit`: Cost of 1 kg aseptic pouch.
  - `wholesale_puree_price_kg`: Market off-take price per kg finished paste (e.g., ₹160/kg).
  - `net_farmer_realization`: Resulting gross and net revenue.
- **Expected Format:** Tabular CSV / JSON.
- **Exists in Project?** ❌ **No** (hardcoded text in modal).
- **External Source Required?** ✅ **Yes**. CFTRI (Central Food Technological Research Institute, Mysuru) tomato processing protocols.

#### Dataset 9: Institutional Buyer Registry & Off-Take RFQ Catalog
- **Purpose:** Power *Multi-Buyer Procurement & Contract Management*, buyer matching, and spot RFQ tender allocations.
- **Required Fields:**
  - `buyer_id`, `buyer_name`: Corporate entity name (e.g., Kissan Agro Foods Ltd, TastyBite Foods Ltd).
  - `plant_location`: Physical hub and distance from Kolar.
  - `gstin`: Valid 15-character GSTIN.
  - `procurement_officer`: Lead contact name.
  - `demanded_grade`: Required quality specification.
  - `contract_code`: Agreement reference.
  - `total_committed_mt`: Quota commitment (MT).
  - `current_supplied_mt`: Fulfilled tonnage.
  - `contract_rate_per_kg`: Pre-agreed procurement price.
  - `escrow_account_id`: Tripartite escrow identifier with NABARD.
  - `escrow_balance_inr`: Pre-funded liquid escrow balance.
  - `escrow_status`: `RingFenced` | `Disbursing` | `Replenishing`.
- **Expected Format:** Relational SQL tables (`buyers`, `contracts`, `escrow_vault`).
- **Exists in Project?** ❌ **No** (array in `mockData.ts`).
- **External Source Required?** ✅ **Yes**. FPO buyer registry and mock corporate off-taker schema.

#### Dataset 10: Electronic Commercial Settlement & Regulatory Ledger
- **Purpose:** Back the *Institutional Buyer Settlement Slip* with verifiable weighbridge tickets, tax mandates, and payment UTRs.
- **Required Fields:**
  - `invoice_ref`: e.g., `INV-KAF-2024-0892`.
  - `farmer_id`, `farmer_name`: AgriStack farmer identifier and name.
  - `bank_account_dbt`: Masked account number and IFSC.
  - `lot_id`: Linked harvest lot.
  - `vehicle_number`: Truck registration (e.g., `KA-07-EA-4120`).
  - `tare_weight_kg`, `gross_weight_kg`, `net_weight_kg`: Scale weights.
  - `grade_breakdown_json`: Weight and rate per grade.
  - `gross_subtotal_inr`: Produce valuation.
  - `mandi_cess_inr`: Market committee cess (0.6%).
  - `buyer_cess_exemption_code`: APMC Form-M reference.
  - `net_farmer_payout_inr`: Final disbursement amount.
  - `dbt_utr`: Banking UTR string.
  - `settlement_timestamp`: ISO 8601 execution time.
  - `digital_signatures_json`: Cryptographic stamps for QA, Gatekeeper, and Farmer OTP.
- **Expected Format:** Relational SQL database schema + generated verifiable PDF storage.
- **Exists in Project?** ❌ **No**.
- **External Source Required?** ✅ **Yes**. e-NAM clearing gateway and internal ledger database.

---

## 5. Proposed Backend Architecture

To integrate agricultural intelligence while maintaining the existing React frontend, a **Python FastAPI** backend microservice architecture is recommended.

```
+---------------------------------------------------------------------------------------+
|                                    REACT FRONTEND                                     |
|                       (React 18 + TypeScript + Vite + Tailwind)                       |
|                                                                                       |
|   Farmer Dashboard       Tomato Analyzer       Mandi Analysis     Decision Support   |
|   Multi-Buyer Desk       Settlement Slip       App Layout         Modal / Drawers    |
+------------------------------------------+--------------------------------------------+
                                           | HTTP / REST & WebSockets
                                           v
+---------------------------------------------------------------------------------------+
|                                 PYTHON FASTAPI BACKEND                                |
|                                                                                       |
|   /api/v1/lots            /api/v1/vision/infer          /api/v1/mandi/prices          |
|   /api/v1/arbitrage/solve /api/v1/buyers/contracts      /api/v1/settlement/generate   |
+--------------------+---------------------+--------------------+-----------------------+
                     |                     |                    |
        +------------v-----------+  +------v-------+  +---------v----------+
        |   AI / ML SERVICES     |  | DATA ACCESS  |  | EXTERNAL SYNC WORK |
        |                        |  |              |  |                    |
        | - YOLOv8 Inference     |  | - PostgreSQL |  | - Agmarknet Daily  |
        |   (Ultralytics/ONNX)   |  |   (SQLAlchemy|  |   Price Crawler    |
        | - EfficientNet Grader  |  |    + Alembic)|  | - OSRM Distance    |
        | - PuLP / SciPy Linear  |  | - MinIO / S3 |  |   Route Matrix     |
        |   Programming Solver   |  |   (Images &  |  | - Mock e-NAM /     |
        |   (Arbitrage Engine)   |  |    PDF Slips)|  |   NABARD Webhooks  |
        +------------------------+  +--------------+  +--------------------+
```

### 5.1 Backend Component Breakdown

1. **API Gateway & Routing (`main.py` + FastAPI Routers):**
   - High-performance asynchronous endpoints utilizing Pydantic v2 schemas for request/response serialization.
   - Built-in OpenAPI documentation (`/docs`) for rapid testing.
   - CORS middleware enabled for frontend development (`localhost:3000`).

2. **Computer Vision Inference Service (`services/vision_service.py`):**
   - **Model 1: Ultralytics YOLOv8 (ONNX Runtime):** Accepts harvest image uploads (`multipart/form-data`), runs object detection and defect localization, returns bounding boxes, defect labels, and class counts.
   - **Model 2: EfficientNet-B4 Ripeness Classifier:** Computes spectral color uniformity ($a/b$ Hunter ratio) and outputs maturity classification (Green to Red Class 6).
   - Generates annotated response images and JSON bounding box telemetry matching the `TomatoQualityAnalyzerPage` schema.

3. **Arbitrage Optimization Engine (`services/arbitrage_service.py`):**
   - Implements a linear programming (LP) solver using `PuLP` or `SciPy.optimize`:
     $$\max \sum_{i \in \text{Lots}} \sum_{j \in \text{Channels}} \left( P_{ij} \times W_{ij} - C_{j}(W_{ij}) \right)$$
     subject to:
     $$\sum_{j} W_{ij} = \text{TotalWeight}_i \quad \text{and} \quad W_{ij} \le \text{DemandCap}_j$$
   - Replaces the hardcoded Decision Support numbers with algorithmically optimal channel splits.

4. **Mandi Data Aggregator & Cache (`services/mandi_service.py`):**
   - Periodically queries and caches daily Agmarknet feeds for Karnataka tomato mandis.
   - Computes rolling 7-day moving averages, historical seasonal percentiles, and inter-mandi price spreads.

5. **Contracts & Settlement Engine (`services/settlement_service.py`):**
   - Manages buyer escrow balances, contract execution status, and truck weighbridge queue state.
   - Generates cryptographically verifiable PDF settlement slips with dynamic QR codes and legal declarations.

6. **Database Layer:**
   - **PostgreSQL** with SQLAlchemy ORM and Alembic migrations.
   - Tables: `lots`, `farmers`, `specimen_detections`, `mandi_prices`, `buyers`, `contracts`, `escrow_ledgers`, `settlement_invoices`.

---

## 6. Integration Roadmap (Phase 2 to Phase 4)

```
[Phase 2: Data & Backend Setup]
       │
       ├── Milestone 2.1: Dataset curation (Tomato YOLO defects + Agmarknet historicals)
       ├── Milestone 2.2: Python FastAPI project scaffolding & Pydantic data schemas
       └── Milestone 2.3: PostgreSQL database models & SQLite/Postgres seed scripts
       │
[Phase 3: AI Inference & Engine Implementation]
       │
       ├── Milestone 3.1: Train/Export YOLOv8 & EfficientNet ONNX models
       ├── Milestone 3.2: Implement Computer Vision inference endpoint
       ├── Milestone 3.3: Implement Arbitrage Linear Programming Solver endpoint
       └── Milestone 3.4: Implement Settlement PDF & QR generation service
       │
[Phase 4: Frontend API Wire-Up]
       │
       ├── Milestone 4.1: Create API client service in frontend (`src/services/api.ts`)
       ├── Milestone 4.2: Connect Tomato Analyzer to live upload & vision API
       ├── Milestone 4.3: Connect Mandi Analysis to live Agmarknet database
       ├── Milestone 4.4: Connect Decision Support to LP optimization solver
       └── Milestone 4.5: Connect Procurement and Settlement Slip to backend ledger
```

---

## 7. Risks & Recommendations

### 7.1 Technical & Data Risks
1. **Agmarknet API Rate Limits & Availability:**
   - *Risk:* Public APIs on `data.gov.in` can experience latency or intermittent schema changes.
   - *Mitigation:* Implement an automated daily ingestion cron job with local database caching. The frontend should read from the local database cache rather than querying Agmarknet synchronously.
2. **Computer Vision Inference Latency:**
   - *Risk:* Heavy deep learning models running on CPU-only machines may take several seconds, breaking the UI's stated "412ms" expectation.
   - *Mitigation:* Quantize models to ONNX Runtime (FP16 or INT8) or utilize lightweight YOLOv8n / YOLOv8s backbones optimized for edge CPU inference.
3. **Preserving Existing UI Design Fidelity:**
   - *Risk:* Connecting live APIs might introduce variable-length strings or edge-case numbers that distort the pixel-perfect layout recreated in Phase 1.
   - *Mitigation:* Use strict Pydantic schemas that match existing TypeScript interfaces (`types.ts`) and validate fallback values for all data fields.

### 7.2 Strict Operational Recommendations
- **Do not modify existing UI components:** All API integrations should be performed through dedicated API client hooks and state containers, preserving existing UI component props and layout structures.
- **Maintain demonstration fallback mode:** Provide an environment toggle (`VITE_USE_MOCK_DATA=true`) so the frontend can seamlessly run offline for demonstrations or in full live-backend mode.
- **Wait for explicit approval:** Do not install backend dependencies or generate backend repository files until the user reviews and signs off on this audit report.

---
*Report successfully compiled into `PHASE_2_PROJECT_AUDIT.md`. Awaiting user review and authorization.*

