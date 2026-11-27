# ANVAYA NOVA — Bio-Quality AI Platform

An agricultural technology platform recreating the supplied Stitch AI UI designs for both desktop and mobile viewports.

## 🌿 Overview

ANVAYA NOVA is an AI-powered post-harvest agricultural intelligence platform designed for tomato farmers, FPOs, and procurement desks in the Kolar horticultural belt. The platform combines optical batch diagnostics (YOLO11n & EfficientNet), real-time Mandi price telemetry (Agmarknet), tripartite escrow clearing (NABARD & e-NAM), and dynamic farmgate profit arbitrage.

---

## 📱 Pages Implemented

1. **Farmer Dashboard** (`/` or `dashboard`)
   - Header greeting ("Namaste, Ramesh Kumar"), active lot indicators, and quick lot switcher.
   - 4 Top KPI Cards: Freshness Index (90.1% Grade A+), Lot Quality Breakdown (2,500 kg total), Kolar APMC Benchmark (₹2,450 / Qtl modal), and Gross Arbitrage Yield (₹66,450 optimized dark green hero card).
   - Vision AI Telemetry with bounding boxes, skin firmness, color uniformity, and commercial yield allocation progress bar.
   - APMC Price Trends & Dynamic Arbitrage Engine with 7-day trajectory chart and inter-mandi comparison table.
   - 3 High-Impact Decision Support cards (Logistics booking, Kissan Agro contract lock, and FPO pulping diversion).
   - Right-side rail: Institutional Buyers (Kissan Agro, TastyBite, Deccan Pure), Storage & Cold Chain monitor, and Live Activity Log.

2. **Tomato Quality Analyzer** (`quality-analyzer`)
   - Optical Batch Diagnostic header with camera sync, YOLO11n inference metrics (412ms, 96.4% confidence), and streaming controls.
   - Interactive optical viewport with annotation filter tabs (Boxes, Labels, Heatmap, Defect Mask), zoom controls, and resolution telemetry.
   - Quality summary badges: Grade A (12), Grade B (6), Grade C (3), Reject (3) with 87.5% yield viability.
   - 4 Key Quality Parameters: Avg Firmness (4.8 kg/cm²), Est. Brix Sweetness (5.2°), Pericarp Wall (6.4mm), Color Uniformity (94.2%).
   - Individual Specimen Signatures list (Tomato #01, #08, #14) with expandable 24-unit specimen modal.
   - Commercial clearance action triggers including FSSAI/ICAR Grade Certificate modal.

3. **Mandi Market Analysis** (`mandi-analysis`)
   - Multi-parameter filter bar (Commodity, State, District, Base APMC, Time range) with Agmarknet freshness timestamp.
   - 4 KPI metric cards: Kolar APMC Primary Desk, Day Trading Band, Daily Arrival Inflow, and Top Arbitrage Node.
   - Interactive 7-Day APMC Price Trajectory Chart with interactive tooltips and spread bands.
   - Inter-Mandi Arbitrage Matrix table with freight-adjusted spreads.
   - Interactive Dynamic Freight & Net Arbitrage Calculator allowing users to adjust lot size, fuel/toll costs, and cess rates with real-time profit realization calculations.
   - Daily Arrival Pressure hourly bar chart and live South Yard Intake camera feed.
   - Surge & Drop price notification toggles, 6-month crop price seasonality table, and reefer booking triggers.

4. **Farmer Decision Support** (`decision-support` & `grade-wise`)
   - Comparison hero comparing Default Baseline Distress Sale (₹52,500) vs AI Recommended Multi-Channel Split (₹66,450, +26.5% Net Profit Uplift).
   - 4-Step Sequential Roadmap:
     1. Mandi Arbitrage Routing (Bangalore APMC High-Value Export Channel)
     2. Off-Take Contract (Direct Processor Procurement with Kissan Agro Foods)
     3. Value-Addition Cluster (Self-Help Group Solar Puree Processing)
     4. Preservation Protocol (Cold-Chain Holding Buffer)
   - Interactive Simulation Sandbox (What-If Calculator) with dual sliders for Grade A mandi split and Grade C puree diversion.
   - Recommended gate entry timing window (04:30 AM – 07:00 AM) and Farmer Consultation Desk.

5. **Multi-Buyer Procurement & Contract Management** (`procurement`)
   - Contract desk overview with e-NAM clearing status, active contract metrics, and locked escrow reserves (₹14.85 L).
   - Filterable institutional buyer contracts table (Kissan Agro, TastyBite, Deccan Pure, Falcon Export, Mulbagal SHG).
   - 5-stage Instant Smart Contract Fulfillment Protocol tracker (AI Scan → Escrow Ringfence → Truck Weighbridge → APMC Cess Waiver → Auto DBT Payout).
   - Escrow Liquidity Vault detailing tripartite bank accounts and download triggers.
   - Real-time Supply vs Demand Ratio gauges and open spot RFQ tender matching.

6. **Institutional Buyer Settlement Slip** (`settlement-slip`)
   - Cryptographically verifiable commercial tax invoice and escrow settlement slip.
   - High-fidelity print/export layout with AgriStack verified QR code.
   - Comprehensive metadata: Procuring Buyer, Registered Farmer, Inward Weighbridge scale slip, and vehicle log.
   - Computer Vision Inspection telemetry log and physical weighbridge tare/gross custody transfer logs.
   - Itemized grade valuation table (800 kg Grade B @ ₹24/kg + 350 kg Grade C @ ₹18.50/kg = ₹25,675.00).
   - Financial reconciliation detailing buyer-borne APMC cess and 100% net farmer DBT payout.
   - Tripartite digital signatures (QA Inward, AI Gatekeeper, Farmer OTP verification) and legal statutory disclaimers.

---

## 🎨 Design System & Colors

- **Primary Forest Green**: `#0D472B` / `#0A3D24`
- **Background Mint Canvas**: `#F3F8F4`
- **Surface Cards**: `#FFFFFF` with `#DFEBE3` borders and `0 2px 10px rgba(13, 71, 43, 0.04)` soft shadows
- **Accent Emerald**: `#10B981` / `#16A34A`
- **Tier Accents**:
  - Grade A / High Freshness: Emerald Green (`#107A44` / `#DCFCE7`)
  - Grade B / Trading: Amber Yellow (`#EAB308` / `#FEF3C7`)
  - Grade C / Pulping: Warm Ochre (`#B45309` / `#FEF9C3`)
  - Reject / Defects: Crimson Red (`#DC2626` / `#FEE2E2`)
- **Typography**: Inter / Plus Jakarta Sans with full Indian currency symbol (`₹`) formatting.

---

## 💻 Tech Stack

- **Framework**: React 18 with TypeScript
- **Bundler & Dev Server**: Vite 6
- **Styling**: Tailwind CSS 3
- **Icons**: Lucide React
- **Charts**: Custom responsive SVG spline charts and bar graphs

---

## 🚀 How to Run the Application

### 1. Install Dependencies
```bash
npm install
```

### 2. Start the Development Server
```bash
npm run dev
```
Open your browser at `http://localhost:3000` (or the port displayed in terminal).

### 3. Production Build & Preview
```bash
npm run build
npm run preview
```

### 📱 Responsive Device Preview
Use the device switcher located in the top navigation bar (`Desktop` | `Tablet` | `Mobile`) to test the pixel-perfect mobile view directly in your desktop browser, or resize your browser window to test native responsive behavior.

---

## Authentication & demo accounts

Every application route now requires a signed-in session.

1. Start the backend (port 8000) and the frontend (port 3000).
2. Seed the demonstration accounts once:

```powershell
.\.venv\Scripts\python.exe -m backend.scripts.seed_demo
```

3. Sign in at `http://localhost:3000/login`:

| Role | Email | Password | Notes |
|---|---|---|---|
| Admin | `admin@anvaya.local` | `AnvayaDemo#2026` | Platform overview and admin routes |
| Farmer | `farmer@anvaya.local` | `AnvayaDemo#2026` | Farmer dashboard and modules |
| Buyer | `buyer@anvaya.local` | `AnvayaDemo#2026` | Organization is `[DEMO]` / `DEMONSTRATION` |

The accounts are **not** email-verified, and the seeder is idempotent: existing accounts are never
modified. Change the passwords before entering real data.

### Data provenance rules enforced in the UI

- Market prices are never generated. Without `OGD_API_KEY` the market module reports that live
  ingestion is not configured.
- Every record surface carries a provenance label: `LIVE`, `DELAYED`, `HISTORICAL`, `CACHED`,
  `DEMONSTRATION` or `ESTIMATE`.
- AI grades are experimental, tomato-only, and kept separate from official AGMARK certification.
- Modules scheduled for later phases show what is already live instead of sample records.

