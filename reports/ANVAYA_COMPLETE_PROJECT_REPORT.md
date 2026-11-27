# ANVAYA NOVA — Complete Project Report

**Project:** ANVAYA NOVA — Bio-Quality AI Platform
**Report date:** 2026-11-27
**Scope:** Beginning of the build through Phase 4 (current state)
**Status:** Phases 1–4 implemented and tested; Phase 4 awaiting user acceptance; Phase 5 not started.

---

## 1. Executive summary

ANVAYA NOVA is an agricultural post-harvest intelligence platform built around a React/TypeScript
front end and a FastAPI/SQLite back end. It combines:

- tomato image-based quality grading (experimental AI pilot),
- real AGMARKNET market-price ingestion and analytics,
- crop knowledge for 11 crops with explicit provenance,
- post-harvest storage and value-addition guidance,
- B2B industry discovery and matching,
- farmer-to-buyer procurement, contracts, deliveries and settlements,
- B2C direct-selling planning,
- and, in Phase 4, a six-module Decision Advisor.

The defining engineering rule across the project is **data honesty**. Every number is either:

| Label | Meaning |
| --- | --- |
| `VERIFIED_OFFICIAL` | Taken from an official source and stored with provenance |
| `VERIFIED_RESEARCH` | Taken from a cited research/institutional source |
| `LATEST_AVAILABLE` | The most recent historical observation available (not real-time) |
| `USER_ENTERED` | Supplied by the signed-in farmer |
| `ESTIMATE` | Computed from stated inputs and a transparent formula |
| `DEMONSTRATION` | Demo/seed content, never presented as verified |
| `PENDING_VERIFICATION` | No verified source exists in the repository; shown honestly as pending |
| `STALE` | Older than the freshness window |

Where verified data does not exist, the system returns a pending or insufficient-data state rather
than inventing a value. This is why several Phase 4 modules intentionally show empty or pending
results: the repository has no verified source for those fields.

**Current verified state:** 367 backend tests pass, 49 frontend tests pass, TypeScript reports
0 errors, the production build succeeds, and the Phase 4 Decision Advisor was exercised in a real
browser session. The live database contains 4,344 AGMARKNET market records, 11 crops, 2 produce
listings, 1 farmer storage record and 1 demonstration industry (0 verified industries).

---

## 2. How to read this report

- **Verified** means the value comes from a cited source stored in the repository or database.
- **Estimated** means the value is arithmetic over user-entered or observed inputs, using a stated
  formula. It is not a guarantee.
- **Demonstration** means sample/seed data used to exercise the UI. It is labelled and must not be
  treated as a real business record.
- **Pending** means no verified source exists. The UI/API says so explicitly.
- Gross revenue, expenses and net return are always reported separately. Net is not called "profit"
  unless all relevant costs are known.

---

## 3. Architecture

```
┌─────────────────────────────────────────────────────────────┐
│ React 18 + TypeScript + Vite 6 + Tailwind CSS 3             │
│ 21 pages, shared layout, role-aware navigation              │
└──────────────────────────┬──────────────────────────────────┘
                           │ HTTPS/JSON, Bearer JWT
┌──────────────────────────▼──────────────────────────────────┐
│ FastAPI application (`/api/v1`)                             │
│ 24 route modules · 160 endpoints · 25 services · 22 schemas │
├─────────────────────────────────────────────────────────────┤
│ Auth/RBAC │ Provenance │ Market │ Crop Knowledge │ Quality  │
│ Post-Harvest │ Value Addition │ Industry │ Procurement      │
│ Contracts │ Deliveries │ Settlements │ B2C │ Decision       │
│ Decision Support (Phase 4)                                  │
├─────────────────────────────────────────────────────────────┤
│ SQLAlchemy 2 ORM · Alembic migrations (head 0018)           │
│ SQLite `backend/anvaya_nova.db` (Postgres-ready URL)        │
├─────────────────────────────────────────────────────────────┤
│ JSON crop-knowledge files (11 crops)                        │
│ External: AGMARKNET / OGD India (backend-only API key)      │
│ Local AI: YOLO11n + EfficientNet tomato pilot               │
└─────────────────────────────────────────────────────────────┘
```

Key architectural decisions:

1. **One backend, one API prefix.** All application routes live under `/api/v1`.
2. **Additive migrations only.** 18 Alembic revisions, no destructive reset.
3. **Provenance is first-class.** Phase 1 added provenance metadata and enforced labelling.
4. **Services compose, they do not duplicate.** Phase 4's `DecisionSupportService` reuses the
   market, crop-knowledge, post-harvest, value-addition, quality and industry services.
5. **Front end preserves the Stitch UI.** New capability is added as tabs/sections, not redesigns.

---

## 4. Technology stack

### Backend

| Layer | Technology |
| --- | --- |
| Framework | FastAPI >= 0.110 |
| Server | Uvicorn |
| Validation | Pydantic v2 |
| ORM | SQLAlchemy 2.0 |
| Migrations | Alembic (18 revisions) |
| Auth | JWT (PyJWT), access + refresh tokens, role-based access |
| Database | SQLite (development); PostgreSQL-compatible URL |
| AI | PyTorch, torchvision, Ultralytics YOLO11n, scikit-learn, OpenCV, Pillow |
| Data | pandas, NumPy, openpyxl |
| Documents | ReportLab |
| Tests | pytest, httpx, FastAPI TestClient |

### Frontend

| Layer | Technology |
| --- | --- |
| Framework | React 18 + TypeScript 5.7 |
| Build/dev | Vite 6 |
| Styling | Tailwind CSS 3 |
| Routing | React Router 6 |
| Icons | Lucide React |
| Charts | Recharts + custom SVG |
| Tests | Vitest, Testing Library, jsdom |

### Runtime configuration

- `backend/app/config.py` reads all secrets from environment variables or a root `.env`.
- `OGD_API_KEY` is backend-only and never enters the frontend bundle.
- CORS uses an explicit allow-list; wildcard origins are not used.
- If `SECRET_KEY` is absent in development, a local `.dev_secret` is generated. Production must set
  `SECRET_KEY` explicitly.

---

## 5. Repository layout

```
New project folder/
├─ backend/
│  ├─ app/
│  │  ├─ main.py                 # FastAPI app + 24 router registrations
│  │  ├─ config.py               # env-driven settings
│  │  ├─ core/                   # deps, security, audit, errors
│  │  ├─ database/
│  │  │  ├─ domain/              # SQLAlchemy models
│  │  │  └─ seed/                # reference seeding
│  │  ├─ routes/                 # 24 route modules, 160 endpoints
│  │  ├─ services/               # 25 business-logic services
│  │  ├─ schemas/                # 22 Pydantic schema modules
│  │  └─ data/crop_knowledge/    # 11 crop JSON knowledge files
│  ├─ alembic/versions/          # 18 migrations, head 0018
│  ├─ tests/                     # 22 test modules, 345 test functions
│  ├─ anvaya_nova.db             # live development database
│  └─ requirements.txt
├─ src/
│  ├─ app/paths.ts               # canonical route table
│  ├─ pages/                     # 21 pages
│  ├─ components/                # 21 components
│  ├─ services/api.ts            # typed API client
│  ├─ layouts/                   # app shell
│  ├─ data/                      # frontend types/static data
│  └─ test/                      # 8 test files, 49 tests
├─ reports/                      # phase reports (this report lives here)
├─ docs/                         # supporting documentation
├─ scripts/                      # ingestion/verification scripts
├─ data/                         # source datasets
└─ README.md
```

---

## 6. Data provenance and honesty rules

These rules are enforced across the platform:

1. **No invented prices, costs, yields, conversion ratios, industries, contacts or storage values.**
2. **AGMARKNET observations are historical.** They are labelled `LATEST_AVAILABLE`, never
   `REAL_TIME`.
3. **AI grades are experimental.** A/B/C/reject outputs are not AGMARK certification and do not
   certify food safety, Brix, firmness, residues or internal quality.
4. **Gross revenue is separate from net.** Every comparison reports gross, expenses and net
   independently.
5. **Demonstration data is labelled.** The single demo industry is prefixed `[DEMO]` and is never
   counted as verified.
6. **Pending is a valid answer.** Missing verified data produces `PENDING_VERIFICATION` or
   `INSUFFICIENT_DATA`, plus a `missing_information` list.
7. **Provenance survives aggregation.** Market rows retain `source_name`, `source_url`,
   `provenance_type`, `verification_status`, `retrieved_at` and quality flags.

---

## 7. Feature inventory by phase

### 7.1 Foundation and UI shell

- Stitch-derived desktop and mobile layouts, forest-green design system, responsive navigation.
- Authentication with farmer / buyer / admin roles and JWT access + refresh tokens.
- Role-aware routing and guarded pages.
- Reference registries: crops, grading standards, market sources, system settings.
- Demo accounts for local acceptance testing.

### 7.2 Tomato quality analyzer (AI pilot)

- Image upload and YOLO11n/EfficientNet inference for tomato batches.
- Grade counts A/B/C/reject, confidence and specimen-level detail.
- Explicit "experimental AI, not AGMARK certification" labelling.
- Quality analyses persisted per farmer and available to later modules.
- **Constraint honoured:** model weights and inference were never modified or retrained in later
  phases.

### 7.3 Market intelligence (Phase 2)

- AGMARKNET/OGD India ingestion with backend-only API key.
- Historical price observations stored with source provenance.
- KPI summary: modal/min/max price, observation date, market context.
- Price trends, inter-mandi comparison and arbitrage views.
- Arrivals field is unavailable in the chosen OGD resource; stored as `0.0` with an
  `arrivals_unavailable` quality flag and never presented as real arrivals.
- `CROP_COMMODITY_MAP` in `market_ingestion_service.py` is the single crop-to-commodity mapping.

### 7.4 Crop knowledge (Phase 3)

- 11 crop knowledge files: wheat, rice, maize, ragi, tomato, potato, onion, ginger, mango, banana,
  apple.
- Sections: crop information, harvesting, quality assessment, sorting/grading, post-harvest
  handling, storage, common problems, value addition, sources.
- Per-section verification status plus an overall status.
- Tomato is the only crop with verified storage research and official value-addition products.
  The other 10 crops are `PENDING_VERIFICATION` overall.
- Harvesting is `PENDING_VERIFICATION` for **all 11 crops** because no verified source exists in
  the repository.

### 7.5 Supply-chain modules (Phase 3.2.2.x)

- Produce listings with quantity/quality metadata.
- Multi-buyer procurement requests.
- Buyer offers and counter-offer workflow.
- Contracts with terms and escrow references.
- Delivery scheduling and acknowledgement.
- Settlement calculation and printable settlement slip.
- Buyer approval and admin oversight.

### 7.6 Phase A–F capability set

| Phase | Capability | Status |
| --- | --- | --- |
| A | Platform foundation, auth, core UI | Implemented |
| B | B2B industry discovery and matching | Implemented; no verified industries yet |
| C | B2C direct selling | Implemented |
| D | Value addition and processing intelligence | Implemented; ratios/costs unavailable |
| E | Crop-specific post-harvest management | Implemented; non-tomato storage pending |
| F | Integrated farmer decision support | Implemented |

### 7.7 Phase 1 — provenance hardening

- Added provenance metadata table and response labelling.
- Enforced source/verification fields on market data.
- Established the rule that historical observations are `LATEST_AVAILABLE`.
- Phase 1 code paths were not modified by later phases.

### 7.8 Phase 2 — market ingestion and analytics

- OGD ingestion pipeline, pagination, normalisation and deduplication.
- Ingestion run records and quality flags.
- KPI/trend/arbitrage services used by the market page and by Phase 4 profit comparison.
- Phase 2 ingestion and analysis were not modified by Phase 4.

### 7.9 Phase 3 — crop knowledge coverage

- 11 crop JSON files, verification statuses, source register and coverage report.
- Crop-knowledge API used by post-harvest and Phase 4 advisors.

### 7.10 Phase 4 — Decision Advisor

One additive `DecisionSupportService`, exposed at `/api/v1/decision-support/*`, composed from
existing services. The Post-Harvest page gained an additive **Decision Advisor** tab; existing tabs
and layout were left untouched. **No migration was required.**

---

## 8. Phase 4 deep dive

### Module A — Storage Advisor

**Endpoint:** `GET /api/v1/decision-support/storage/{crop_id}`

- Reads the crop-knowledge storage section and the farmer's own storage records.
- Returns verified numeric parameters (for tomato: temperature and relative humidity from research),
  handling precautions, risks, sources and pending fields.
- Only fields with verified data are presented as numeric. `storage_duration_days` remains null for
  tomato because no verified duration exists.
- Fixed during acceptance: verified temperature/humidity are no longer falsely listed as pending.

**Current result:** tomato shows verified research storage; the other 10 crops show pending storage
guidance.

### Module B — Harvesting Advisor

**Endpoint:** `GET /api/v1/decision-support/harvesting/{crop_id}`

- Reads the crop-knowledge harvesting section.
- Returns maturity indicators, methods, precautions and initial handling **only if verified**.
- **Current result:** all 11 crops return `PENDING_VERIFICATION` with an explicit message that no
  verified harvesting indicators are available. No harvest date or maturity threshold is invented.

### Module C — Quality Decision Support

**Endpoint:** `GET /api/v1/decision-support/quality/{crop_id}?analysis_id=...`

- Scoped to the authenticated farmer; another farmer's analysis is rejected with 404.
- If `analysis_id` is omitted, the latest owned analysis for the crop is auto-linked.
- Returns A/B/C/reject counts, analysis code, source label and advice.
- Clearly states that AI grading is an experimental tomato pilot and that RGB imagery cannot reveal
  internal quality, Brix, firmness, residues or microbial contamination.
- **Current result:** the live database has 0 quality analyses, so the honest empty state is shown
  until a farmer runs an analysis.

### Module D — Value Addition

**Endpoint:** `GET /api/v1/decision-support/value-addition/{crop_id}`

- Returns crop-specific products from verified knowledge.
- Tomato products are `VERIFIED_OFFICIAL`; other crops are pending.
- Conversion ratios, processing costs and yields are reported as unavailable by design.
- Points the farmer to the existing Value Addition calculator tab rather than duplicating it.

### Module E — Industry Matching

**Endpoint:** `GET /api/v1/decision-support/industries/{crop_id}`

- Reuses the existing industry matching service.
- Reports verified vs demonstration industry counts and active requirement counts.
- Filters to active requirements and crop relevance.
- **Current result:** 0 verified industries, 1 demonstration industry, 0 requirements. The response
  says so explicitly instead of fabricating matches.

### Module F — Profit Comparison

**Endpoint:** `POST /api/v1/decision-support/profit-comparison/{crop_id}`

Compares three options for a farmer-entered quantity:

1. **Raw sale now** — observed AGMARKNET modal price.
2. **Store and sell later** — farmer-entered expected future price plus storage/handling/transport
   costs.
3. **Value addition** — farmer-entered conversion ratio and selling price plus processing costs.

Each option reports:

- `gross_revenue`
- `expenses`
- `estimated_net`
- `status` (`ESTIMATED` or `INSUFFICIENT_DATA`)
- assumptions and missing inputs

**Unit handling:** AGMARKNET prices are observed in **INR per quintal**. The service converts them
to **INR per kilogram** (`1 quintal = 100 kg`) before any comparison. The response declares
`unit: "INR"`, a `price_basis` explanation, and `market_context` (market, district, state, source).

**Expenses:** storage, handling, packaging, processing and optional transport totals are summed per
option. Transport is included in every scenario when supplied.

**No invention:** if a required input is missing, that option becomes `INSUFFICIENT_DATA` and the
field is listed in `missing_information`.

#### Verified live example (2026-11-27)

Request: 100 kg tomato, Karnataka, storage cost 300, transport 200, expected future price 40/kg.

Observed market: Ramanagara APMC, Bengaluru South, Karnataka, source "Agmarknet (OGD India)",
observation date 2026-11-18, modal price 3,500 INR/quintal.

| Option | Gross | Expenses | Estimated net |
| --- | --- | --- | --- |
| Raw sale | 3,500 | 200 (transport) | 3,300 |
| Store and sell | 4,000 | 500 (storage 300 + transport 200) | 3,500 |
| Value addition | — | — | `INSUFFICIENT_DATA` (ratio and selling price missing) |

This is the correct per-kg math: 3,500 INR/quintal ÷ 100 = 35 INR/kg × 100 kg = 3,500 INR.

### Phase 4 defects found and fixed

| Defect | Impact | Fix |
| --- | --- | --- |
| Duplicate `evaluate_scenarios` definition | Later definition shadowed the first | Consolidated to one definition; regression test added |
| INR/quintal vs INR/kg mismatch | Gross/net figures were 100× too large | Convert quintal to kg before comparison; declare unit/basis |
| `MarketKpiSummary` accessed as a dict | Live 500 error | Access Pydantic attributes (`kpi.primary.modal_price`) |
| Verified temperature/humidity listed as pending | Misleading pending flags | Pending logic now excludes verified fields |
| Quality analysis not auto-linked | Module C showed empty despite an owned analysis | Backend now auto-links the latest owned analysis for the crop; frontend helper retained |
| Transport cost omitted | Understated expenses | Added optional `transport_cost_total` to request and all scenarios |
| Module E imported non-existent `IndustriesService` | Verified matching could never return results | Use `MatchingService`; exclude demo/`not_matched`; crop-specific requirement counts |
| Explicit quality analysis not crop-scoped | One crop's analysis could appear under another | Filter explicit id by `crop_id` |
| Omitted storage/processing cost treated as zero | Overstated net returns | Omitted cost → `INSUFFICIENT_DATA` + `missing_information`; explicit `0` remains valid |
| Unknown crop accepted by profit comparison | HTTP 200 with empty data | Validate crop knowledge and return 404 |

Defects 7–10 were found during the final acceptance audit on 2026-11-27 and fixed with regression
coverage. See `reports/ANVAYA_PHASE4_FINAL_ACCEPTANCE_AUDIT.md`.

---

## 9. API catalogue

All application endpoints are under `/api/v1`. The table below groups the route modules; Phase 4
endpoints are listed explicitly.

| Group | Base path | Purpose |
| --- | --- | --- |
| Health | `/health` | Service/database health |
| Auth | `/auth` | Login, refresh, current user |
| Crops | `/crops` | Crop catalogue and details |
| Grading | `/grading` | Grading standards |
| Market | `/market` | Prices, KPIs, trends, arbitrage |
| Vision | `/vision` | Tomato image inference |
| Quality | `/quality` | Persisted quality analyses |
| Post-harvest | `/post-harvest` | Storage guidance, action plans, records |
| Value addition | `/value-addition` | Products, calculator |
| Farmer | `/farmers` | Farmer profile/dashboard |
| Decision | `/decision` | Integrated 5-option decision engine |
| Admin | `/admin` | Users, buyers, crops, market, audit |
| Listings | `/listings` | Produce listings |
| Procurement | `/procurement` | Buyer requests |
| Offers | `/offers` | Offer workflow |
| Contracts | `/contracts` | Contract lifecycle |
| Deliveries | `/deliveries` | Delivery and acknowledgement |
| Settlements | `/settlements` | Settlement calculation/slip |
| Industries | `/industries` | Industry discovery/matching |
| B2C | `/b2c` | Direct-selling plans |
| Provenance | `/provenance` | Provenance metadata |
| Crop knowledge | `/crops/knowledge` | 11-crop knowledge |
| Decision support | `/decision-support` | Phase 4 advisors |

### Phase 4 endpoints

| Method | Endpoint | Auth | Purpose |
| --- | --- | --- | --- |
| GET | `/decision-support/storage/{crop_id}` | Farmer | Storage conditions + own records + pending fields |
| GET | `/decision-support/harvesting/{crop_id}` | Farmer | Harvesting guidance or honest pending state |
| GET | `/decision-support/quality/{crop_id}?analysis_id=` | Farmer | Own grade counts + AI limits |
| GET | `/decision-support/value-addition/{crop_id}` | Farmer | Products + verification + unavailable ratios |
| GET | `/decision-support/industries/{crop_id}` | Farmer | Verified/demo counts + matches or empty state |
| POST | `/decision-support/profit-comparison/{crop_id}` | Farmer | Raw vs storage vs value addition |

### Profit comparison request

```json
{
  "quantity_kg": 100,
  "state": "Karnataka",
  "storage_cost_total": 300,
  "handling_cost_total": 0,
  "packaging_cost_total": 0,
  "processing_cost_total": 0,
  "transport_cost_total": 200,
  "expected_future_price_per_kg": 40,
  "conversion_ratio": null,
  "value_addition_selling_price_per_kg": null
}
```

### Error semantics

- `401/403` — unauthenticated or non-farmer.
- `404` — unknown crop, or quality analysis not owned by the caller.
- `422` — invalid quantity, cost, percentage or conversion ratio.

---

## 10. Database and migrations

- **Engine:** SQLite for development, SQLAlchemy URL is PostgreSQL-ready.
- **Domain tables:** 36 (plus `alembic_version`, 37 total).
- **Alembic revisions:** 18, head `0018_market_ingestion_enhancements`.
- **Phase 4 migrations:** none — Phase 4 reads existing tables/services/JSON.
- **Test isolation:** each test run uses a temporary SQLite database; the development database is
  never mutated by tests.

### Current live data snapshot

| Entity | Count | Note |
| --- | --- | --- |
| Crops | 11 | Reference catalogue |
| Market records | 4,344 | All `REAL_DATA` / `VERIFIED_OFFICIAL` provenance |
| Distinct commodities | 22 | From AGMARKNET |
| States / districts / markets | 28 / 438 / 1,345 | Derived from market records |
| Latest observation | 2026-11-18 | Historical, not real-time |
| Produce listings | 2 | Farmer-owned |
| Procurement requests | 4 | |
| Buyer offers | 3 | |
| Industries | 1 | `[DEMO]`, verification `pending` |
| Industry requirements | 0 | |
| Verified industries | 0 | Honest empty state |
| Quality analyses | 0 | Module C shows empty state |
| Farmer storage records | 1 | |
| Users | 5 | Demo accounts |
| Audit logs | 97 | |

**Data-quality caveat:** `arrival_date` values are stored inconsistently (`17/11/2026` vs
`2026-11-18`). The latest valid observation is 2026-11-18. This is a known normalisation gap and is
reported rather than hidden.

---

## 11. Frontend routes and UI

Canonical routes are defined in `src/app/paths.ts`; components never hard-code route strings.

| Route | Page |
| --- | --- |
| `/login`, `/register`, `/register/buyer` | Auth |
| `/dashboard` | Farmer dashboard |
| `/quality`, `/quality/history` | Tomato analyzer, history |
| `/market` | Mandi market analysis |
| `/grade-wise` | Grade-wise decision view |
| `/decision-support` | Farmer decision support |
| `/post-harvest` | Post-harvest + **Decision Advisor** tab |
| `/value-addition` | Value-addition calculator |
| `/industry-connect`, `/industry-connect/:id` | Industry discovery/profile |
| `/b2c-selling` | B2C direct selling |
| `/procurement`, `/contracts`, `/deliveries`, `/settlements` | Supply chain |
| `/settlements/:code` | Settlement slip |
| `/farmer/listings`, `/buyer/listings` | Listings |
| `/buyer/dashboard`, `/buyer/requirements`, `/buyer/offers`, `/buyer/contracts`, `/buyer/deliveries`, `/buyer/profile` | Buyer workspace |
| `/admin`, `/admin/users`, `/admin/buyers`, `/admin/crops`, `/admin/market`, `/admin/audit` | Admin |
| `/reports`, `/profile`, `/settings` | Utility |

**Phase 4 UI:** the existing Post-Harvest page gained a single additive **Decision Advisor** tab with
six sections: Storage, Harvesting, Quality, Value Addition, Industry, Profit Comparison. The Stitch
layout, navigation and existing tabs were preserved.

---

## 12. Security and configuration

- JWT access and refresh tokens; password hashing; role checks on every protected route.
- Farmer-only Phase 4 endpoints reject buyer/admin roles with 403.
- Cross-farmer quality-analysis access is rejected with 404.
- CORS uses an explicit allow-list; no wildcard origins.
- `OGD_API_KEY` is read server-side only and never exposed to the frontend.
- Uploads are size-limited (`MAX_UPLOAD_BYTES`, default 8 MB).
- Audit logging records significant actions.
- Secrets are environment-driven; production must set `SECRET_KEY`.

---

## 13. Testing and verification

### Backend

| Run | Result |
| --- | --- |
| Group 1 (API/auth/B2C/buyer/comparison/contracts/crop knowledge) | 146 passed |
| Group 2 (decision/decision support/deliveries/industries/listings/market ingestion/offers/final acceptance audit) | 154 passed |
| Group 3 (post-harvest/procurement/provenance/quality persistence/settlements/value addition/vision) | 67 passed |
| **Total** | **367 passed** |

The full suite was also attempted as a single run; it exceeded the tool's 900-second limit, so the
three-group run above is the authoritative current result. The suite contains 345 test functions;
parametrisation accounts for the higher executed count. The final acceptance suite
(`backend/tests/test_phase4_acceptance_audit.py`) contributes 22 of these tests.

### Phase 4 test coverage (`backend/tests/test_decision_support.py`, 13 tests)

- Storage advisor across all 11 crops.
- Verified temperature/humidity not falsely flagged pending.
- Harvesting pending for all crops.
- Unknown crop returns 404.
- Quality decision without an analysis.
- Cross-farmer analysis rejection.
- Value-addition advisor verification.
- Industry advisor honest empty state.
- Profit comparison using real market data + missing flags.
- Quintal-to-kg conversion regression.
- Storage/value-addition arithmetic regression.
- Request validation.
- Unauthenticated access rejection.

Plus `test_evaluate_scenarios_single_definition` in `backend/tests/test_decision.py`.

### Phase 4 final acceptance coverage (`backend/tests/test_phase4_acceptance_audit.py`, 22 tests)

- Storage: tomato verified temperatures (13.0/12.5/11.0/21.0 °C) and 90% humidity; duration and
  ventilation pending; all 10 other crops pending with no numeric parameters.
- Harvesting: all 11 crops pending with no invented dates, thresholds, methods or sources.
- Quality: no analysis, one analysis, multiple analyses (latest wins), own latest auto-link,
  cross-farmer 404, cross-crop 404, buyer/admin 403, anonymous 401/403.
- Value addition: tomato 5 official products with null ratio/cost; 10 other crops pending.
- Industry matching: verified/active/non-demo only; demo, pending, inactive and expired excluded;
  crop-specific requirement counts; explicit empty-state messages.
- Profit comparison: documented 100 kg example exact; missing future price, missing storage cost,
  missing processing cost; zero/negative quantity; negative and out-of-range inputs; unknown crop
  404; missing market observation; role guards.

### Frontend

| Check | Result |
| --- | --- |
| Vitest (8 files) | 49 passed |
| TypeScript (`tsc`) | 0 errors |
| Production build (`vite build`) | Success |

### Live API verification (2026-11-27)

- `GET /api/v1/health` → healthy, database connected.
- `POST /api/v1/auth/login` as farmer → 200.
- `POST /api/v1/decision-support/profit-comparison/crop_tomato` → 200 with correct per-kg math
  (verified example in §8, Module F).
- All six advisor GET endpoints returned 200 in the browser session.

### Browser verification (performed)

- Logged in as farmer, opened `/post-harvest`, clicked the new **Decision Advisor** tab.
- Storage, Harvesting, Quality, Value Addition and Industry sections loaded.
- Profit comparison produced raw 3,500 / 200 / 3,300 and storage 4,000 / 500 / 3,500 for the
  documented 100 kg example (modal 3,500 INR/quintal, storage 300, transport 200, future 40/kg).
- Harvesting showed `PENDING_VERIFICATION`; industry showed the honest empty message.
- Buyer role received 403 on farmer-only advisory APIs.

---

## 14. Limitations and pending items (honest register)

### Data availability

1. **Harvesting guidance is pending for all 11 crops.** No verified source exists in the repository.
2. **Only tomato has verified storage research.** The other 10 crops show pending storage guidance.
3. **Only tomato has official value-addition products.** Other crops are pending.
4. **Value-addition conversion ratios, yields and processing costs are unavailable by design.**
5. **No verified industries or requirements exist.** Only one `[DEMO]` industry with 0 requirements.
6. **No quality analyses exist in the live database**, so Module C shows its empty state until a
   farmer runs an analysis.
7. **AGMARKNET arrivals are unavailable** in the chosen OGD resource; stored as 0.0 with a quality
   flag and never presented as real.
8. **Market observations are historical**, latest 2026-11-18, never real-time.
9. **Date formats are inconsistent** in stored market rows (`17/11/2026` vs `2026-11-18`).

### Product/UX

10. **`FarmerDecisionSupportPage` ships prefilled numeric defaults** (e.g. 28, 50, 100, 5). They are
    editable and labelled user-entered, but a casual viewer could mistake them for verified values.
    This remains a residual risk.
11. **No verified tomato storage duration** is available (`storage_duration_days` null).

### Scope discipline

12. AI weights and inference were not retrained or modified.
13. Phase 1 provenance and Phase 2 ingestion/analysis were not modified by Phase 4.
14. No duplicate modules or APIs were introduced; Phase 4 composes existing services.

---

## 15. Remaining tasks and Phase 5 gate

Before Phase 5:

1. Obtain user acceptance of Phase 4.
2. Optionally add verified harvesting sources for one or more crops to unlock Module B.
3. Optionally add verified industry/requirement records to make Module E meaningful.
4. Optionally source verified value-addition ratios/costs to unlock Module D economics.
5. Consider normalising market date formats and adding an arrivals source.
6. Consider replacing prefilled decision-support defaults with empty inputs or explicit
   "example" labelling.

**Phase 5 has not been started.** No work beyond Phase 4 will begin without explicit user approval.

---

## 16. Reports index

| Report | Purpose |
| --- | --- |
| `reports/ANVAYA_COMPLETE_PROJECT_REPORT.md` | This end-to-end report |
| `reports/ANVAYA_PHASE4_AUDIT.md` | Phase 4 pre-implementation audit |
| `reports/ANVAYA_PHASE4_IMPLEMENTATION_REPORT.md` | Phase 4 build + fixes |
| `reports/ANVAYA_PHASE4_API.md` | Phase 4 API reference |
| `reports/ANVAYA_PHASE4_TEST_RESULTS.md` | Phase 4 test/verification results |
| `reports/ANVAYA_PHASE_1_IMPLEMENTATION_REPORT.md` | Provenance hardening |
| `reports/ANVAYA_PHASE_2_*.md` | Ingestion, data quality, implementation |
| `reports/ANVAYA_PHASE_3_*.md` | Crop coverage, sources, verification |
| `PHASE_B_*.md` … `PHASE_F_*.md` (root) | Phase A–F capability reports |
| `PHASE_3_2_2_3_*` … `PHASE_3_2_2_5_*` (root) | Contracts, deliveries, settlements |

---

## 17. Run instructions

### Backend

```powershell
cd "C:\Users\Dell\New project folder\backend"
& "..\.venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

- Health: `http://127.0.0.1:8000/api/v1/health`
- API docs: `http://127.0.0.1:8000/docs`
- Note: bare `/health` returns 404 by design; use `/api/v1/health`.

### Frontend

```powershell
cd "C:\Users\Dell\New project folder"
npm run dev
```

- App: `http://localhost:3000`

### Demo accounts

| Role | Email | Password |
| --- | --- | --- |
| Admin | `admin@anvaya.local` | `AnvayaDemo#2026` |
| Farmer | `farmer@anvaya.local` | `AnvayaDemo#2026` |
| Buyer | `buyer@anvaya.local` | `AnvayaDemo#2026` |

### Tests

```powershell
# Backend (prefer grouped runs if the full run stalls)
& ".\.venv\Scripts\python.exe" -m pytest backend/tests -q

# Frontend
npm test

# Type check + build
npm run build
```

### Migrations

```powershell
cd backend
& "..\.venv\Scripts\python.exe" -m alembic current
```

The Alembic CLI may exit with code 1 on Windows even on success; verify with `alembic current`.

---

## 18. Bottom-line status

| Area | Status |
| --- | --- |
| Foundation, auth, roles | Complete |
| Tomato AI quality pilot | Complete, experimental label enforced |
| Phase 1 provenance | Complete |
| Phase 2 market ingestion/analytics | Complete, historical data only |
| Phase 3 crop knowledge (11 crops) | Complete; only tomato has verified storage/value addition |
| Phase B industry matching | Complete; no verified industries yet |
| Phase C B2C | Complete |
| Phase D value addition | Complete; economics unavailable by design |
| Phase E post-harvest | Complete; non-tomato storage pending |
| Phase F integrated decision | Complete |
| Phase 4 A–F Decision Advisor | Complete; final acceptance audit PASSED 2026-11-27 |
| Backend tests | 367 passed |
| Frontend tests | 49 passed |
| TypeScript / build | 0 errors / success |
| Phase 5 | Not started; awaiting acceptance |

**Overall:** ANVAYA NOVA is a working, tested, provenance-disciplined platform through Phase 4.
Its most important limitation is not a bug: it is the absence of verified source data for several
advisory fields. The system reports that absence honestly instead of filling it with plausible
numbers.
