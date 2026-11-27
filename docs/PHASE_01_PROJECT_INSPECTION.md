# ANVAYA NOVA — Phase 1: Project Inspection Report

**Date:** 15 November 2026
**Inspector role:** Senior Full-Stack Developer / AI-ML Engineer / DB Architect / QA
**Project root selected:** `C:\Users\Dell\New project folder` (existing ANVAYA NOVA codebase)
**Status:** ✅ Inspection complete — no files were modified, deleted or moved during inspection.

---

## 1. Where the project actually lives

The host machine contains several unrelated agricultural/experimental folders. Only one contains an
ANVAYA NOVA implementation:

| Path | Verdict |
|---|---|
| `C:\Users\Dell\New project folder` | **ACTIVE ANVAYA NOVA PROJECT** — React+TS frontend, FastAPI backend, SQLite DB, trained model weights, tests, Stitch reference images |
| `C:\Users\Dell\Agriculture AI` | Earlier standalone tomato Streamlit experiment (YOLO + EfficientNet weights, notebooks, `runs/`). **Source of the trained weights.** Read-only reuse only. |
| `C:\Users\Dell\krushiAI`, `new krushi`, `Hackathon`, `haksprint` | Unrelated prior projects (voice assistant, KrushiSalahkar, HireFlow, donor-matching). Not part of ANVAYA NOVA. |
| `C:\Users\Dell\anvaya-nova\docs\stitch\source-zips` | **Created by me in this session** — a read-only forensic copy of the three supplied ZIPs. The originals in `Downloads` were not touched. |

### 1.1 Supplied ZIP files (Stitch exports)

| ZIP | Contents | Interpretation |
|---|---|---|
| `Untitled.zip` | `Main.png`, `Aside.png`, `Nav.png` (+ `-1`, `-2`, `-3` variants) | **Mobile component slices** — content column, drawer menu, bottom nav |
| `Untitled (1).zip` | `Main*.png`, `Aside*.png`, `Nav*.png`, `Header*.png` | Second mobile slice set (post-harvest, industry connect, reports screens) |
| `Untitled (2).zip` | 6 full desktop page renders | **Primary desktop design reference** |

The same images already exist inside the project at `ui_reference/desktop/` and `ui_reference/mobile/`.
They were **not** modified, moved or deleted. A byte-identical forensic copy was extracted to
`docs/stitch/source-zips/` so the review trail survives even if `ui_reference/` is ever reorganised.

---

## 2. Visual inspection of every Stitch screenshot

All 6 desktop renders and all mobile slices were opened and inspected visually.

### 2.1 Desktop renders (`ui_reference/desktop/`)

1. **Farmer Dashboard (Desktop).png**
   - Shell: 264 px light-mint sidebar (`#EAF2ED`), forest-green pill for the active item, brand mark
     `ANVAYA NOVA / BIO-QUALITY AI CORE`, icon+label rows with count badges ("AI Live", "24 Mandis",
     "3 Lots", "12 Matches"), bottom user card (`Dr. K. Rathore — Chief Agronomist & QA`).
   - Top bar: global search with placeholder *"Search lot IDs, mandi prices, defe…"*, **Active Lot**
     selector (`Lot #402 · Kolar Hybrid Tomato`), green "Agmarknet Live Connected" pill, bell with
     red dot, settings gear, avatar.
   - Hero: `Namaste, Ramesh Kumar`, "AI Verified & Calibrated · Synced 4m ago", lot meta
     (`2,500 kg harvested today`, `Srinivaspur Block, Farm Unit #3`), `Switch Lot` (ghost) and
     `Analyze Tomato Quality` (solid) buttons.
   - KPI row: Freshness Index 90.1 % with circular gauge `A+`; Lot Quality Breakdown stacked bar
     (G:A 1,200 / G:B 800 / G:C 350 / Culls 150 kg); Kolar APMC Benchmark ₹2,450/Qtl with 7-day MA
     and arrival volume; dark-green Gross Arbitrage Yield hero card ₹66,450 (`Optimized` chip,
     baseline struck-through ₹52,500).
   - "Vision AI Telemetry — Lot #402" card: sampled image with bounding boxes ("Blossom End Rot
     2.1 %", "A-Grade Firm 97.4 %"), Skin Firmness 4.2 kg/cm², Colour Uniformity 94.6 %,
     Est. Shelf Life 7.5 Days, Commercial Yield Allocation progress bar, zero-residue line.
   - "APMC Price Trends & Dynamic Arbitrage Engine": multi-line area chart (Kolar APMC, Bangalore
     Yeshwanthpur, State Average) + mandi comparison table (Modal Price, Net Spread, Freight & Tolls,
     Net Realization, Optimal Route chip `Best Arbitrage`).
   - "AI Decision Support — 3 High-Impact Actions": numbered action cards with `+₹7,200 Net`,
     `₹19,200 Locked`, `+45 % Margin` chips and CTA buttons.
   - Right rail: Institutional Buyers list (Kissan Agro / TastyBite / Deccan Pure) with
     `Lock Offer` + `Connect`; Storage & Cold Chain monitor (12–15 °C, 85–90 % RH, critical chilling
     warning, Kolar Reefer Hub); Live Activity Log timeline.
   - Footer: demo-data disclaimer + "Agmarknet API v2.4 Connected · ISO 22005 QA Standard".

2. **Tomato Quality Analyzer (Desktop).png**
   - "Optical Batch Diagnostic" header with lot chip, `Active Optical Sync`, `Engine: YOLOv8-X +
     EfficientNet-B4`, `Inference: 412 ms`, `Avg Confidence: 96.4 %`; buttons `Live Stream`,
     `Upload Batch`, solid `Analyze Harvest Basket`, download icon.
   - Viewer toolbar: `Boxes` (active) / `% Labels` / `Heatmap` / `★ Defect Mask`, `RGB 4K · 60 FPS`,
     zoom / pan / fullscreen.
   - Viewer: tomato basket with colour-coded boxes (`#05 Fresh Grade B 91 %`, `#12 Fresh Grade A 96 %`,
     `#03 Rotten Defect 94 %`, `#19 Fresh Grade C 88 %`), status strip
     (`Resolution 3840×2160 · Target Size 48–72 mm · NMI ☑ Expand Optical View`).
   - Legend chips: Grade A (Premium) 12 / Grade B (Retail) 6 / Grade C (Processing) 3 /
     Reject · Blossom Rot 3; "Total Yield Viability: 87.5 %".
   - "Bio-Calibration Threshold" card (Bangalore Red / Kolar Hybrid, moisture index 88 %, `Calibrate
     Sensors`).
   - Right column: Batch Quality Index 24 scanned / 87.5 % Viable / 3 rejects, commercial tier
     distribution bar (50 % A · 25 % B · 12.5 % C · 12.5 % Rej), 4 metric tiles (Avg Firmness 4.8,
     Est. Brix 5.2°, Pericarp Wall 6.4 mm, Colour Uniformity 94.2 %), "Individual Specimen
     Signatures" list with prices, "Commercial Clearance Actions" (FSSAI/ICAR certificate PDF,
     Route to Buyer Matching, Segregate into Bins).
   - Footer: **statutory technical disclaimer** (image-based CV cannot determine internal quality,
     pesticide residue, microbial safety; adhere to FSSAI/ICAR lab protocols).

3. **Mandi Market Analysis (Desktop).png**
   - Filter bar: Commodity `Tomato (Hybrid)`, State `Karnataka`, District `Kolar / Bir Bur`,
     Base APMC `Kolar APMC Market`; segmented `Last 7 Days / 30 Days / Season YTD`; `⇄ Compare Mandis`,
     `⟳ Refresh Data`; provenance strip "Reported APMC market price observations from Agmarknet…"
     with `Synced: 18 mins ago (11:42 IST)`.
   - KPI cards: Kolar APMC Primary Desk ₹2,450/Qtl (+₹180 / 4.2 % vs yesterday, volume 1,420 Qtl);
     Day Trading Band ₹1,900–₹2,800 with min/modal/max slider; Daily Arrival Inflow 1,420 Qtl
     (−18 %, "Bullish"); Top Arbitrage Node Bangalore ₹2,600 with +₹7,200 net realization.
   - "Price Trajectory & Volatility Spread" combo chart with 7-D Moving Avg and shaded spread band,
     legend on the right.
   - "Daily Arrival Pressure" hourly bar chart with weekly vs today's overlay.
   - "Inter-Mandi Arbitrage Matrix" table: Mandi destination, distance, modal/qtl, spread, arrival,
     `Best Node` chip on the winner row.
   - "Dynamic Freight & Net Arbitrage Calculator": lot size, fuel & toll, unloading inputs, then
     gross price premium → transit overhead → `NET ARBITRAGE ADVANTAGE +₹6,300 Realized`.
   - Right rail: "Yard Cam 03: Gate Influx" field-observation card; "Surge & Drop Price Alerts"
     toggle switches; "Crop Price Seasonality" 5-yr modal benchmark month strip; "Export & Operational
     Triggers" (Download CSV (Agmarknet), Book Reefer Truck).

4. **Farmer Decision Support (Desktop).png**
   - Chips row: `Decision Engine v2.4 Active`, `AI Calibrated & Verified`, `Real-Time Synthesis`.
   - Title `Lot #402 — Kolar Hybrid Tomato / 2,500 kg Confirmed Net`; buttons `Recalibrate Bids`,
     `Export Action Dossier`.
   - Comparison hero: pale "Default Baseline Scenario / Distress Bulk Sale ₹52,500" vs dark-green
     "AI Recommended Multi-Channel Split ₹66,450 Net Realized" with Grade A/B/C channel breakdown
     (₹31,200 / ₹19,200 / ₹11,200).
   - "Recommended Next Steps" numbered roadmap (1 Mandi arbitrage routing, 2 Off-take contract,
     3 Value-addition cluster, 4 Preservation protocol) — each card has metric chips and CTAs.
   - Right rail: "Simulation Sandbox (What-If Calculator)" dual sliders + simulated realization
     card + `Save Preset Strategy`; "Timing & Arrival Window" sparkline; "Farmer Consultation Desk"
     (Call KVK Agronomist / Chat with Agri-Extension Officer / Download Action Dossier PDF);
     "Decision Intelligence Advisory" caveat box.

5. **Multi-Buyer Procurement & Contract Management.png**
   - Breadcrumb `Home › Industry Connect › Procurement & Contract Desk`; title + `e-NAM Clearing
     Active` chip; sub-chips `NABARD Escrow 100 % Ring-Fenced`, `Kolar Spot Base ₹22.50/kg`,
     `Trade Ledger`; solid `Draft Smart Contract`.
   - KPI row: Active Contracts 6, Escrow Reserve Locked ₹14.85 L, Dispatched & Settled ₹9.42 L,
     Grade Pipeline Reserved 45.2 MT (A/B/C split), Pending Inward QA 3 Trucks.
   - Filter tabs `All Contracts (6) / Escrow Funded (4) / Pending Dispatch (2) / Settled (14)`,
     search input, active filter chips, contract table (buyer + contract code + assigned lot, target
     grade spec, volume committed with mini progress, locked spread, rate).
   - "Instant Smart Contract Fulfillment Protocol" 5-step stepper.
   - Right rail: "Escrow Liquidity Vault" (total locked, per-buyer rows, download clearing statement);
     "Supply vs Demand Ratio" bars; "Grade A Premium Open RFQ"; "APMC & e-NAM Compliance" panel.

6. **Institutional Buyer Settlement Slip — Kissan Agro Foods.png**
   - Full-page commercial invoice: bank-grade escrow header, `Print / Save PDF`, `Download Signed CSV`,
     `Share via WhatsApp/Email`.
   - Meta grid: buyer block, registered-farmer block, commodity & variety, inbound weighbridge
     (gross/tare/net), bio-quality CV inspection log with thumbnail, itemised grade table, statutory
     charges, dark-green `TOTAL NET PAYOUT` panel, tripartite sign-off, statutory declaration.

### 2.2 Mobile slices (`ui_reference/mobile/`)

- `Nav*.png` → bottom tab bar with 4 items: **Dashboard, Quality AI, Market, Decisions**.
- `Aside*.png` → slide-over drawer: brand + close (✕), farmer identity card
  (`Ramesh Gowda · Mandya Hub · ID #8291`), 11 nav rows
  (Farmer Dashboard, Tomato Quality Analyzer, Mandi Market Analysis, Grade-wise Price Analysis,
  **Value Addition Workspace**, Post-Harvest Management, Industry Connect & Match,
  Farmer Decision Support, Reports & Downloads, Admin Panel, **Settings & Language**), and a footer
  row `Lang: EN · HI · KN · TE` / `v2.4 Pro`.
- `Header*.png` → mobile top bar: hamburger, bell with badge `3`, avatar.
- `Main.png` (set 1) → mobile dashboard variant with circular freshness donut (128 / 14),
  A/B/C tier rows with % bars, mandi price card with min/max slider, verified buyer rows with
  `Connect` buttons, 2-up tiles (Value Addition / Storage & Transit), Recent Activity feed.
- `Main-1.png` (set 2) → mobile **Industry Connect** screen: tabbed `Farmer Buyer Match` /
  `Industry Registration`, verified-lot summary, matched industry cards with eligibility chips,
  quoted offer, `View Specs` / `Accept & Lock`, and a `Not Eligible` card with FPO pooling CTA.
- `Main-2.png` → mobile **Post-Harvest Care & Buffer Engine**: ICAR & NHB protocols, target zone
  chips, AI grading & condition triage (Grade A/B/C/Cull cards with buffer windows), chilling-injury
  critical alert, active spoilage- arrest protocols (1. ethylene gas flushing, 2. field-crate
  sanitisation, 3. condensation arrest), "Cut culled produce incompatible" 85 % reject banner,
  facility buffer finder, ZECC card, divert-to-pulp CTA, `Download Handling SOP Sheet (PDF)`,
  ICAR/NHB advisory disclaimer.
- `Main-3.png` → mobile **Reports & Downloads**: master dossier bundle, filter tabs
  (All / AI Quality / Mandi Market), report cards with type chips (PDF / CSV / XLSX + ZIP), and
  APMC & Ministry regulatory compliance footer.
- `Aside-3.png` / `Header-1.png` → drawer + header variants for those screens.

**Design tokens extracted from the screenshots**

| Token | Value observed |
|---|---|
| Canvas | `#F3F8F4` mint |
| Sidebar | `#EAF2ED` with `#D7E5DC` border |
| Primary forest | `#0D472B`, hover `#07331E`, deep hero `#0A3D24` |
| Card surface | `#FFFFFF`, border `#DFEBE3`, radius 16–20 px, soft shadow |
| Grade A | text `#107A44`, bg `#DCFCE7` |
| Grade B | text `#B45309`, bg `#FEF3C7` |
| Grade C | text `#A16207`, bg `#FEF9C3` |
| Reject | text `#DC2626`, bg `#FEE2E2` |
| Accent mint | `#86EFAC`, `#CFF4DD`, `#A7F3D0` |
| Type | Inter / Plus Jakarta Sans; KPI numerals 28–44 px extrabold; labels 10–12 px, wide tracking |

---

## 3. Screenshot → application page mapping

| # | Stitch asset | Application route | Current status |
|---|---|---|---|
| 1 | Farmer Dashboard (Desktop) + `Main.png`/`Nav`/`Aside`/`Header` | `/dashboard` | Rendered, demo data, not DB-backed |
| 2 | Tomato Quality Analyzer (Desktop) | `/quality-analyzer` | Rendered, demo data; real AI endpoint exists but page does not persist |
| 3 | Mandi Market Analysis (Desktop) | `/mandi-analysis` | Rendered, all values hardcoded |
| 4 | Farmer Decision Support (Desktop) | `/decision-support` **and** `/grade-wise` | Rendered, hardcoded; two sidebar items share one page |
| 5 | Multi-Buyer Procurement & Contract Management | `/procurement` | Rendered, hardcoded |
| 6 | Institutional Buyer Settlement Slip | `/settlement-slip` | Rendered, hardcoded, no PDF generation |
| 7 | `Main-2.png` (mobile Post-Harvest Care & Buffer Engine) | `/post-harvest` | Implemented as full responsive page + working backend |
| 8 | `Main-1.png` (mobile Industry Connect) | `/industry-connect` | **Missing** as its own route (folded into procurement) |
| 9 | `Main-3.png` (mobile Reports & Downloads) | `/reports` | **Placeholder page only** |
| 10 | `Aside.png` nav → "Value Addition Workspace" | `/value-addition` | **Missing route** (only a tab inside post-harvest) |
| 11 | `Aside.png` nav → "Settings & Language" | `/settings` | **Missing** |
| 12 | `Aside.png` nav → "Admin Panel" | `/admin` | **Placeholder page only** |
| 13 | `Header.png` bell with badge `3` | notifications drawer | **Missing** |
| 14 | `Header.png` global search | command palette / search | **Missing** |
| 15 | (not in Stitch — consistent extension) | `/login`, `/register`, `/buyer/*` dashboards | **Missing** |

---

## 4. Existing codebase audit

### 4.1 Backend — `backend/`

| Asset | Finding |
|---|---|
| Framework | FastAPI 0.163, Pydantic v2, SQLAlchemy 2.1, SQLite via `sqlite:///backend/anvaya_nova.db` |
| Entrypoint | `backend/app/main.py` — CORS, JSON error handlers, 7 routers under `/api/v1` |
| Routers | `health`, `crops`, `grading`, `market`, `vision`, `post_harvest`, `value_addition` |
| Services | `crops_service`, `grading_service`, `market_service`, `vision_service` (16 KB), `post_harvest_service` (15 KB), `value_addition_service` |
| Schema files | `data/schemas/*.schema.json` (7 JSON-Schema draft-2020-12) + `scripts/validate_schemas.py` (25 files, 0 errors) |
| Vision pipeline | YOLO11n single-class tomato detector → per-item crop → EfficientNet-B0 binary freshness → EfficientNet-B0 AGMARK grader, CPU, SHA-256 model provenance in every response |
| Tests | 39 pytest tests (API 12, post-harvest 14, vision 13) — **verified green on 15 Nov 2026 (22.93 s)** |
| DB state | `backend/anvaya_nova.db` (52 KB): `crops` 9 rows, `grading_standards` 3, `data_source_metadata` 1, `market_records` 0 |
| Migrations | **None** — `init_db.py` uses `create_all()` |

### 4.2 Frontend — `src/`

| Asset | Finding |
|---|---|
| Stack | React 18.3, TS 5.7, Vite 6, Tailwind 3.4, `lucide-react`, `clsx`, `tailwind-merge` |
| Routing | **No router.** `App.tsx` holds `currentPage` in `useState` and `switch`es |
| Pages | 7 page files, 30–90 KB each — high visual fidelity, **hardcoded** content |
| Charts | Hand-rolled SVG components (`APMCPriceTrajectoryChart`, `DailyArrivalPressureChart`, `CircularFreshnessScore`) — **Recharts is not installed** (required by spec) |
| API layer | `src/services/api.ts` (21 KB) — typed client for crops/grading/market/vision/post-harvest/value-addition; **no auth header, no error normaliser, no retry** |
| Design system | Colours/radii/shadows replicated inline; `src/styles/index.css` only 468 B — no token layer |
| State | No server-state cache, no global auth store, no notification system |

### 4.3 Reference data — `data/`

- **9 crops** codified (`apple, banana, maize, mango, onion, potato, rice, tomato, wheat`).
  **Missing: Ragi (finger millet) and Ginger** → 11 required.
- Post-harvest protocol: **tomato only** (`tomato_handling_and_storage.json`, 13.4 KB, 5 traceable
  citations with `verification_status`).
- Value addition: **tomato only** (puree, paste, ketchup, dried products + index).
- Grading: 3 standards (official AGMARK tomato, research reference, project experimental thresholds).
- Market: metadata + CSV header template + data dictionary. **Zero price rows, no ingestion job.**

### 4.4 Trained model weights (must be preserved — SHA-256 baseline)

| File | SHA-256 | Size |
|---|---|---|
| `backend/app/models/weights/best.pt` (and `tomato_detector/weights/best.pt`) | `5e759aba7d14e08878a337e42107b098b82a52e5b1a191d8c9626ff0fc92c58e` | 5,495,258 B |
| `backend/app/models/weights/tomato_grading_model.pth` | `5cf536878f7e215b601039431609bc24b04acfd6f56c26fb61c0136f89d7b1f4` | 16,343,685 B |
| `backend/app/models/weights/tomato_quality_model.pth` | `b2a933c06a664eeaee8404c1e58d191f5f7b3206866b6f6b98298905f25211a7` | 16,338,565 B |

No other crop has a trained model anywhere on this machine (checked `Agriculture AI/models`,
`models_backup`, `runs`, `configs` → tomato detector only).

---

## 5. Gap analysis against the full requirement set

| Module | Required | Exists | Gap |
|---|---|---|---|
| 1 Farmer Dashboard | DB-backed KPIs, charts, notifications | Visual shell | Everything server-side |
| 2 Quality Analyser | Upload + camera + validate + persist + report | Real AI inference (tomato), upload UI | Persistence, camera capture, PDF report, manual fallback for 10 crops, analysis history |
| 3 Market Intelligence | Live/Agmarknet ingestion, trends, comparisons | Read-only service over an empty table | Ingestion, provenance labelling, charts bound to DB, comparisons, best-market logic |
| 4 Decision Support | 6 strategies, costs, assumptions | Static narrative page | Whole calculation engine + persistence |
| 5 Buyer/Industry Connect | Registration, approval, matching | Static cards | Users, buyers, industries, requirements, matching, enquiries |
| 6 Procurement & Contracts | Listings → offers → contracts → deliveries | Static table | Every table and workflow |
| 7 Post-harvest | 11 crops, cited parameters | Tomato only, working | 10 crops of sourced reference data |
| 8 Value addition | 11 crops, products, FSSAI, equipment | Tomato only | 10 crops, product catalogue, costing sheet |
| 9 Settlement | Compute + PDF slip + history | Static mock invoice | Engine, PDF renderer, history |
| 10 Farmer profile & auth | Register/login, RBAC, history | **None** | Complete auth + RBAC + profile + history |
| 11 Admin | Users, approvals, crops, markets, audit, health | Placeholder page | Whole admin module |
| DB | 20+ relational tables, FKs, constraints, migrations | 4 tables, `create_all()` | Full schema + Alembic |
| Testing | Unit/API/DB/AI/frontend/integration/security | 39 backend tests | Frontend tests, integration tests, new-module tests, security checks |
| Docs | Architecture, API, testing report, deployment | Milestone notes | Consolidated delivery documentation |

---

## 6. Risks and constraints identified

1. **Agmarknet / OGD India needs a free API key.** No key exists in the repo or environment.
   Live ingestion cannot be demonstrated without it → must be implemented with a hard "not
   configured" state, not fake numbers.
2. **Only tomato has trained weights.** 10 of 11 crops must show an explicit
   `MODEL_UNAVAILABLE` state plus a non-AI, clearly-labelled farmland assessment workflow.
3. **`backend/anvaya_nova.db` already holds data.** It must be backed up before Alembic is
   introduced, and never dropped.
4. **Python 3.13 + no GPU.** Inference is CPU-only (~0.4 s/image); keep the existing lazy singleton
   loader and never re-train or overwrite checkpoints.
5. **The existing pages are large single files (30–90 KB).** Refactoring them into components is
   desirable but must be incremental to avoid regressing the pixel fidelity already achieved.
6. **Windows dev environment** — Postgres is not installed; SQLite remains the dev database with a
   Postgres-compatible schema (no SQLite-only types, no raw SQL strings).
