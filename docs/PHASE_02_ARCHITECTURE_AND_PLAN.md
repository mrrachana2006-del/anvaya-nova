# ANVAYA NOVA — Phase 2: Architecture, Schema, API and Delivery Plan

**Date:** 15 November 2026
**Scope:** Complete the platform from its current state (7 visual pages + tomato AI core) to the full
11-module, 11-crop, role-based, database-backed application.
**Nothing in this document has been implemented yet.** It is the approval artefact.

---

## 1. Guiding principles

1. **No fabricated agriculture.** Every price, yield, shelf-life, regulation number and buyer
   contact is either (a) ingested from a cited source, (b) cited to a verifiable institution, or
   (c) explicitly flagged `PENDING_VERIFICATION` / `DEMONSTRATION`.
2. **Never break what works.** Existing model weights, the 39 passing tests, the Stitch-matched
   pages and `backend/anvaya_nova.db` are preserved. Changes are additive first, refactor second.
3. **One source of truth.** Business rules live in the backend. The frontend renders and validates;
   it never invents a grade, a price or a settlement total.
4. **Postgres-ready.** UUID-safe PKs, `sa.Enum(native_enum=False)`, no SQLite-only SQL, Alembic
   migrations from day one.
5. **Honest capability boundaries.** The AI card states crop coverage; the market card states
   provenance; the decision card states assumptions and denies guaranteed profit.

---

## 2. Target architecture

```
┌──────────────────────────────────────────────────────────────────────────────┐
│  Frontend — React 18 + TypeScript + Vite + Tailwind + Recharts + Lucide       │
│                                                                              │
│  Router (react-router-dom)                                                   │
│   ├─ Public        /login  /register  /register/buyer                        │
│   ├─ Farmer        /dashboard /quality /market /grade-wise /decision         │
│   │                /post-harvest /value-addition /industry-connect           │
│   │                /procurement /contracts /settlements /reports /profile    │
│   ├─ Buyer         /buyer/dashboard /buyer/requirements /buyer/offers        │
│   │                /buyer/contracts /buyer/settlements /buyer/profile        │
│   └─ Admin         /admin/*  (users, approvals, crops, market, audit, health) │
│                                                                              │
│  api client (fetch wrapper) → JWT bearer, error normaliser, provenance tagger │
│  Server state: useApi hook (loading / empty / error / success)               │
└───────────────────────────────────┬──────────────────────────────────────────┘
                                    │ HTTPS JSON  /api/v1
┌───────────────────────────────────▼──────────────────────────────────────────┐
│  Backend — FastAPI + Pydantic v2 + SQLAlchemy 2 + Alembic                    │
│                                                                              │
│  core/      security (scrypt + JWT), deps (get_db, current_user, require_role)│
│  routes/    auth farmers buyers industries crops grading vision market        │
│             decision_support procurement contracts deliveries settlements     │
│             post_harvest value_addition notifications reports admin           │
│  services/  one module per bounded context (pure functions where possible)    │
│  ml/        detector + freshness + grader (tomato), crop capability registry  │
│  ingestion/ OGD/Agmarknet client + CSV importer + provenance stamping         │
│  database/  models/, migrations (Alembic), seed/ (idempotent)                 │
└───────────────────────────────────┬──────────────────────────────────────────┘
                                    │
        ┌───────────────────────────┴────────────────────────────┐
        ▼                           ▼                            ▼
  SQLite dev (WAL)          data/reference/*.json         model weights (frozen)
  Postgres-ready DDL        11 crops, post-harvest,        YOLO11n + 2× EffNet-B0
                            value-addition, standards
```

---

## 3. Database schema (23 tables)

Conventions: `id` = autoincrement surrogate PK; business keys are separate `UNIQUE` columns
(`*_code`, `crop_id`, `email`); every table has `created_at` / `updated_at`; `ON DELETE` behaviour
chosen explicitly; indexes on every FK + every column used in a filter; status columns are
`sa.Enum(native_enum=False)` → portable CHECK constraints in SQLite and Postgres.

### 3.1 Identity & access

| Table | Key columns | Constraints |
|---|---|---|
| `users` | `id`, `email` UQ, `phone` UQ, `password_hash`, `role` ENUM(farmer,buyer,admin), `full_name`, `is_active`, `is_verified`, `last_login_at` | email/phone unique, role indexed |
| `refresh_tokens` | `id`, `user_id` FK, `jti` UQ, `expires_at`, `revoked_at`, `user_agent`, `ip_address` | FK CASCADE |
| `farmer_profiles` | `id`, `user_id` FK UQ, `farmer_code` UQ, `state`, `district`, `taluk`, `village`, `pin_code`, `land_area_acres`, `primary_crops` (link table) | 1:1 user |
| `farmer_crops` | `id`, `farmer_id` FK, `crop_id` FK, `season` | UQ(farmer,crop,season) |
| `buyer_profiles` | `id`, `user_id` FK UQ, `organization_name`, `gstin`, `contact_person`, `is_approved`, `approved_by` FK users, `approved_at`, `rejection_reason` | approval workflow |
| `industries` | `id`, `buyer_id` FK, `industry_name`, `category` ENUM(11 categories), `address_line`, `state`, `district`, `pin_code`, `latitude`, `longitude`, `data_origin` ENUM(USER_REGISTERED, DEMONSTRATION), `verification_status` | demo rows forced `DEMONSTRATION` |
| `industry_requirements` | `id`, `industry_id` FK, `crop_id` FK, `required_grades` (CSV of A,B,C), `min_freshness_pct`, `min_qty_kg`, `max_qty_kg`, `offered_price_per_kg`, `frequency`, `valid_from`, `valid_to`, `status` | qty min ≤ max, price > 0 |

### 3.2 Crops, produce, AI

| Table | Key columns | Constraints |
|---|---|---|
| `crops` | `id`, `crop_id` UQ, `common_name`, `category` ENUM(Cereals,Fruits,Vegetables), `scientific_name`, `agronomic_group`, `default_grading_standard_id`, `ai_supported` BOOL, `is_active` | 11 rows seeded (adds ragi, ginger) |
| `crop_varieties` | `id`, `crop_id` FK, `variety_name`, `region`, `source_ref` | |
| `produce_listings` | `id`, `listing_code` UQ, `farmer_id` FK, `crop_id` FK, `variety`, `quantity_kg`, `grade`, `freshness_score`, `quality_analysis_id` FK, `harvest_date`, `state`, `district`, `asking_price_per_kg`, `status` ENUM(DRAFT,ACTIVE,MATCHED,SOLD,WITHDRAWN) | qty > 0 |
| `quality_analyses` | `id`, `analysis_code` UQ, `farmer_id` FK, `listing_id` FK, `crop_id` FK, `source` ENUM(AI_TOMATO, MANUAL_DECLARED), `image_path`, `image_sha256`, `model_name`, `weights_sha256`, `detection_count`, `grade_a/b/c/reject_count`, `batch_grade`, `freshness_index`, `avg_confidence`, `status` ENUM(COMPLETED, MODEL_UNAVAILABLE, INVALID_IMAGE), `report_path` | |
| `ai_predictions` | `id`, `analysis_id` FK CASCADE, `item_index`, `bbox_x1..y2`, `detector_confidence`, `freshness_label`, `freshness_confidence`, `grade`, `grade_confidence`, `visible_defects` (JSON), `recommendation` | one row per detected specimen |

### 3.3 Market intelligence

| Table | Key columns | Constraints |
|---|---|---|
| `market_sources` | `id`, `source_code` UQ, `name`, `agency`, `api_endpoint`, `license`, `update_frequency`, `verification_status` | |
| `market_prices` | `id`, `crop_id` FK, `state`, `district`, `market`, `variety`, `arrival_date`, `min_price`, `max_price`, `modal_price`, `arrivals_qtl`, `source_id` FK, `provenance` ENUM(LIVE,DELAYED,HISTORICAL,CACHED,DEMONSTRATION), `collected_at`, `published_at` | UQ(crop,state,district,market,variety,arrival_date,source); `min ≤ modal ≤ max` check |
| `market_ingestion_runs` | `id`, `source_id` FK, `started_at`, `finished_at`, `records_fetched`, `records_inserted`, `records_skipped`, `status` ENUM(RUNNING,SUCCESS,FAILED,NO_CREDENTIALS), `error_message` | audit of every pull |
| `market_alerts` | `id`, `user_id` FK, `crop_id` FK, `market`, `rule_type` ENUM(SURGE,DROP), `threshold`, `is_active` | |

### 3.4 Decision support

| Table | Key columns |
|---|---|
| `decision_scenarios` | `id`, `scenario_code` UQ, `farmer_id` FK, `listing_id` FK, `crop_id` FK, `quantity_kg`, `grade`, `inputs` (JSON: transport rate, storage days, processing cost…), `results` (JSON: six strategies with gross/costs/net), `recommended_strategy`, `is_estimate` BOOL, `created_at` |

### 3.5 Buyer ecosystem & commerce

| Table | Key columns | Constraints |
|---|---|---|
| `procurement_requests` | `id`, `request_code` UQ, `farmer_id` FK, `listing_id` FK, `crop_id` FK, `quantity_kg`, `required_grade`, `target_price_per_kg`, `status` ENUM(OPEN,OFFERS_RECEIVED,ACCEPTED,CANCELLED,EXPIRED), `expires_at` | |
| `buyer_offers` | `id`, `offer_code` UQ, `request_id` FK, `industry_id` FK, `buyer_id` FK, `offered_price_per_kg`, `quantity_kg`, `delivery_terms`, `valid_until`, `status` ENUM(SUBMITTED,SHORTLISTED,ACCEPTED,REJECTED,WITHDRAWN) | only one ACCEPTED per request (service-enforced + partial unique index) |
| `contracts` | `id`, `contract_code` UQ, `request_id` FK, `offer_id` FK UQ, `farmer_id` FK, `buyer_id` FK, `industry_id` FK, `crop_id` FK, `quantity_kg`, `grade`, `agreed_price_per_kg`, `gross_amount`, `terms`, `status` ENUM(DRAFT,ACTIVE,IN_TRANSIT,DELIVERED,SETTLED,CANCELLED) | |
| `deliveries` | `id`, `contract_id` FK, `scheduled_date`, `dispatched_at`, `received_at`, `vehicle_number`, `driver_name`, `weighbridge_gross_kg`, `weighbridge_tare_kg`, `net_received_kg`, `verified_grade`, `status` ENUM(SCHEDULED,IN_TRANSIT,RECEIVED,REJECTED) | net = gross − tare (service + check) |
| `transactions` | `id`, `transaction_code` UQ, `contract_id` FK, `delivery_id` FK, `gross_amount`, `transport_charge`, `processing_charge`, `other_deductions`, `net_payable`, `status` ENUM(PENDING,PAID) | |
| `settlements` | `id`, `settlement_code` UQ, `transaction_id` FK UQ, `quantity_received_kg`, `grade_breakdown` (JSON), `net_payable`, `payment_status` ENUM(PENDING,PROCESSING,PAID,FAILED), `payment_reference`, `settlement_date`, `pdf_path` | |

### 3.6 Agricultural intelligence libraries

| Table | Key columns |
|---|---|
| `storage_recommendations` | `id`, `crop_id` FK, `storage_type` ENUM(AMBIENT,COLD,CA,ZECC), `temp_min_c`, `temp_max_c`, `rh_min_pct`, `rh_max_pct`, `ventilation`, `shelf_life_min_days`, `shelf_life_max_days`, `packaging`, `citations` (JSON), `verification_status` |
| `post_harvest_protocols` | `id`, `crop_id` FK UQ, `harvest_maturity`, `sorting_grading`, `cleaning_handling`, `packaging`, `transport`, `precautions` (JSON), `common_losses` (JSON), `loss_prevention` (JSON), `citations` (JSON), `verification_status` |
| `value_added_products` | `id`, `product_code` UQ, `crop_id` FK, `product_name`, `raw_material`, `processing_method`, `equipment` (JSON), `steps` (JSON), `yield_note`, `packaging`, `storage`, `fssai_reference`, `fssai_verification_status`, `potential_buyers` (JSON), `market_opportunity`, `provenance_tier`, `source_url` |

### 3.7 Platform

| Table | Key columns |
|---|---|
| `notifications` | `id`, `user_id` FK, `type`, `severity` ENUM(INFO,SUCCESS,WARNING,CRITICAL), `title`, `message`, `link`, `is_read`, `created_at` |
| `audit_logs` | `id`, `user_id` FK nullable, `action`, `entity_type`, `entity_id`, `ip_address`, `user_agent`, `metadata` (JSON), `created_at` — append-only |
| `system_settings` | `id`, `key` UQ, `value`, `description`, `updated_by` FK |

**Migration strategy (non-destructive):**
1. Copy `backend/anvaya_nova.db` → `backend/backups/anvaya_nova_pre_alembic_<ts>.db`.
2. Add Alembic; create revision `0001_baseline` that *reflects* the 4 existing tables (no DDL run).
3. Revision `0002_full_platform` creates the 19 new tables and adds nullable/FK-safe columns only.
4. Seeders are idempotent (`SELECT` by business key → insert only if missing) and never update or
   delete existing rows.

---

## 4. API design (`/api/v1`)

| Prefix | Endpoints |
|---|---|
| `/auth` | `POST /register/farmer`, `POST /register/buyer`, `POST /login`, `POST /refresh`, `POST /logout`, `GET /me`, `PATCH /me/password` |
| `/farmers` | `GET /me/profile`, `PUT /me/profile`, `GET /me/crops`, `POST /me/crops`, `GET /me/history/{quality\|market\|procurement\|settlements}`, `GET /me/summary` |
| `/buyers` | `GET /me/profile`, `PUT /me/profile`, `GET /me/industries`, `POST /me/industries`, `GET /me/dashboard`, `GET /me/requirements` |
| `/industries` | `GET /` (filter: crop, state, district, grade, qty, category), `GET /{id}`, `GET /{id}/requirements`, `POST /{id}/enquiries`, `GET /match` (farmer listing → ranked matches) |
| `/crops` | `GET /`, `GET /{crop_id}`, `GET /{crop_id}/varieties`, `GET /{crop_id}/capabilities` (AI availability per crop), `POST /` (admin), `PATCH /{crop_id}` (admin) |
| `/grading` | `GET /standards`, `GET /standards/{id}`, `POST /assess` (rule-based experimental grade from measured/declared attributes) |
| `/vision` | `POST /inference` (existing), `POST /analyses` (persist), `GET /analyses`, `GET /analyses/{code}`, `GET /analyses/{code}/report.pdf`, `GET /capabilities` |
| `/market` | `GET /status`, `GET /filters` (states/districts/markets for a crop), `GET /prices`, `GET /prices/latest`, `GET /trend`, `GET /compare`, `POST /ingest` (admin, OGD key), `POST /import-csv` (admin), `GET /export.csv` |
| `/decision-support` | `POST /evaluate` (six strategies + assumptions), `POST /scenarios` (save), `GET /scenarios`, `GET /scenarios/{code}`, `GET /scenarios/{code}/dossier.pdf` |
| `/procurement` | `GET /requests`, `POST /requests`, `PATCH /requests/{id}`, `GET /requests/{id}/offers`, `POST /requests/{id}/offers`, `POST /offers/{id}/accept`, `POST /offers/{id}/reject` |
| `/contracts` | `GET /`, `GET /{code}`, `POST /` (from accepted offer), `PATCH /{code}/status`, `POST /{code}/deliveries`, `GET /{code}/deliveries` |
| `/settlements` | `GET /`, `POST /` (from delivery), `GET /{code}`, `GET /{code}/slip.pdf`, `PATCH /{code}/payment` |
| `/post-harvest` | `GET /crops`, `GET /crops/{crop_id}`, `GET /crops/{crop_id}/storage`, `POST /action-plan`, `GET /crops/{crop_id}/sop.pdf` |
| `/value-addition` | `GET /crops`, `GET /crops/{crop_id}`, `GET /products/{code}`, `POST /costing-sheet` |
| `/notifications` | `GET /`, `PATCH /{id}/read`, `POST /read-all`, `GET /unread-count` |
| `/reports` | `GET /catalogue`, `GET /quality/{code}.pdf`, `GET /settlement/{code}.pdf`, `GET /dossier/{listing_code}.zip` |
| `/admin` | `GET /health`, `GET /stats`, `GET /users`, `PATCH /users/{id}` (activate/role), `GET /buyers/pending`, `POST /buyers/{id}/approve`, `POST /buyers/{id}/reject`, `GET/POST/PATCH /crops`, `GET /market/sources`, `GET /audit-logs`, `GET /ingestion-runs` |

Every endpoint: Pydantic request/response models, explicit status codes, `HTTPException` with
machine-readable `code` field, role guard, and an `audit_logs` write for state-changing calls.
Pagination contract: `?page=1&page_size=20` → `{items, total, page, page_size, pages}`.

---

## 5. Frontend page map

| Route | Role | Source design | New backend |
|---|---|---|---|
| `/login`, `/register`, `/register/buyer` | public | consistent extension | `/auth` |
| `/dashboard` | farmer | Stitch 1 | `/farmers/me/summary`, `/market/prices/latest`, `/notifications` |
| `/quality` | farmer | Stitch 2 | `/vision/*` (persisted) + manual fallback |
| `/market` | farmer | Stitch 3 | `/market/*` |
| `/grade-wise` | farmer | Stitch 3/4 hybrid | `/grading/standards`, `/market/compare` |
| `/decision-support` | farmer | Stitch 4 | `/decision-support/evaluate` |
| `/post-harvest` | farmer | mobile `Main-2` | `/post-harvest/*` |
| `/value-addition` | farmer | drawer item + Stitch 4 card 3 | `/value-addition/*` |
| `/industry-connect` | farmer | mobile `Main-1` | `/industries/match` |
| `/procurement` | farmer | Stitch 5 | `/procurement/*` |
| `/contracts` | farmer/buyer | Stitch 5 | `/contracts/*` |
| `/settlements` + `/settlements/:code` | farmer/buyer | Stitch 6 | `/settlements/*` + PDF |
| `/reports` | farmer | mobile `Main-3` | `/reports/*` |
| `/profile` | farmer | drawer user card | `/farmers/me/*` |
| `/buyer/dashboard`, `/buyer/requirements`, `/buyer/offers`, `/buyer/contracts`, `/buyer/profile` | buyer | consistent extension | `/buyers/*` |
| `/admin/*` | admin | drawer item | `/admin/*` |
| `/settings` | all | drawer item | `/auth/me`, `/notifications` |

Shared shell changes: real router, auth context, role-aware sidebar, notification drawer wired to
`/notifications`, global search over lots/crops/markets, toast system, `EmptyState` /
`LoadingSkeleton` / `ErrorState` components, and a `ProvenanceBadge` component
(`LIVE`/`DELAYED`/`HISTORICAL`/`DEMONSTRATION`) used wherever data provenance matters.

Recharts replaces the hand-rolled SVG charts **only where it does not degrade the Stitch look**;
the bespoke circular gauge and the shaded-band trajectory chart are kept because they are part of
the design language.

---

## 6. Business logic to be implemented (not just displayed)

1. **Quality → grade aggregation.** Per-specimen grades → batch composition → batch grade and
   *experimental* quality index, with explicit formula and a "not AGMARK certification" notice.
2. **Market analytics.** Latest quote selection, min/modal/max band, day-over-day delta, moving
   average, volatility (stdev/mean), spread vs distance, best-market ranking by net realisation
   after user-supplied freight.
3. **Decision engine.** Six strategies, each with an explicit cost model and formula string:
   - `immediate_mandi = qty × modal_price − transport − market_cess`
   - `short_storage = qty × expected_price(± user % assumption) − transport − storage(days × rate) − shrinkage(loss %)`
   - `wholesaler / retailer = qty × channel_price − transport − channel_fee`
   - `processor = qty × processor_price − transport − grading_cost`
   - `value_addition = (qty × yield%) × product_price − processing_cost − packaging − transport`
   Every output carries `assumptions[]`, `is_estimate: true`, and a disclaimer; no future price is
   ever presented as a prediction — only as a user-editable scenario.
4. **Matching.** Score = weighted (crop match 40 %, grade match 25 %, quantity band 20 %,
   distance 15 %) with an explicit `match_reasons[]`; ineligible matches are returned with a reason
   rather than hidden.
5. **Commerce state machine.** `OPEN → OFFERS_RECEIVED → ACCEPTED → CONTRACT(ACTIVE) →
   DELIVERY(RECEIVED) → TRANSACTION → SETTLEMENT(PAID)`, rejecting illegal transitions with 409.
6. **Settlement arithmetic.** grade lines → gross → deductions (transport, processing, other) →
   net payable; identical recomputation server-side before PDF generation.
7. **Post-harvest action plan.** Rule engine over grade + freshness + crop → storage zone,
   buffer window, segregation advice, loss-prevention steps, citations; refuses to advise human-food
   processing for reject/rotten produce (existing guardrail retained and generalised to 11 crops).

---

## 7. Data sourcing policy for the 11-crop libraries

| Content | Handling |
|---|---|
| Market prices | **Only** from OGD/Agmarknet ingestion (API key) or an admin CSV import of the same public dataset. `DEMONSTRATION` rows are a separate, watermarked dataset that is never mixed into real analytics. |
| Post-harvest parameters | Codified per crop with a citation object `{organisation, document, section, url, verification_status}`. Where I cannot name the exact document/number, `verification_status = PENDING_VERIFICATION` and the UI shows an amber badge. |
| Value-addition products | Product, process, equipment and steps are codified; **yields/prices only where a cited source exists**. FSSAI clause numbers confirmed against the FSSAI compendium during Phase 6; unconfirmed ones get `fssai_verification_status = PENDING_VERIFICATION`. |
| Buyers / industries | No real company, address, phone or price is invented. Demo industries are seeded with `data_origin = DEMONSTRATION`, an unmistakable `[DEMO]` name prefix and a UI banner. Real records come only from buyer self-registration + admin approval. |
| AI grades | Labelled *experimental*, tomato-only, with model SHA-256 and explicit non-capability statement (no Brix/firmness/residue/microbial claims from RGB). |

All sources used will be logged in `docs/SOURCES.md` with URL + retrieval date + what claim it
supports.

---

## 8. Delivery roadmap

| Phase | Deliverables | Exit criteria |
|---|---|---|
| **0 — Groundwork** | dependency install (recharts, react-router-dom, PyJWT, alembic, reportlab, pandas, scikit-learn, openpyxl), `.env.example`, DB backup, Alembic baseline, `docs/` skeleton | `alembic upgrade head` on a copy succeeds; existing 39 tests still green |
| **1 — Foundation** | 23-table schema + 19 new models, migrations, idempotent seeders (11 crops, sources, standards, demo industries), auth (scrypt+JWT+RBAC), `core/` deps, audit middleware, frontend router + auth context + API client + design tokens + shared UI kit | register/login/refresh/me works for 3 roles; 403 enforced; new tests pass |
| **2 — Core farmer modules** | dashboard (DB-backed), quality analyser (upload + camera + persist + PDF + manual fallback), market intelligence (ingestion CLI, filters, trend, compare, best-market), decision support (6 strategies + save) | each page reads/writes real DB rows; no hardcoded arrays remain on these pages |
| **3 — Buyer ecosystem** | buyer registration/approval, industries + requirements, matching, listings, procurement requests, offers, acceptance, contracts, deliveries, transactions, settlements + PDF slip | full state machine exercised by an integration test |
| **4 — Agricultural intelligence** | 11-crop post-harvest protocols, 11-crop value-addition catalogue, storage recommendations, action-plan engine, SOP PDFs | every crop returns either cited data or an explicit `PENDING_VERIFICATION` field set |
| **5 — Admin & reports** | admin dashboard, user/approval/crop/market management, audit log viewer, system health, reports catalogue + dossier ZIP | admin-only routes verified by tests |
| **6 — Testing & delivery** | pytest (unit/API/DB/AI/integration/security), `tsc --noEmit`, `vite build`, Playwright-free browser smoke via existing puppeteer-core, `README`, `ARCHITECTURE.md`, `API.md`, `TESTING_REPORT.md`, `SOURCES.md`, `DEPLOYMENT.md`, `PROJECT_REPORT.md` | all suites green, production build passes, docs complete |

After each phase I will report: files created, files modified, functionality completed, tests run,
errors, and what remains.

---

## 9. Dependency additions (all free / open-source, no paid services)

**Backend** — `alembic`, `PyJWT`, `reportlab`, `pandas`, `scikit-learn`, `openpyxl`, `pytest-cov`.
Password hashing uses the **standard library `hashlib.scrypt`** (no extra dependency, no bcrypt
wheel friction on Windows/Python 3.13).

**Frontend** — `react-router-dom`, `recharts`. No paid APIs, no external SaaS.

**External (optional, free of cost)** — `OGD_API_KEY` from `https://api.data.gov.in` (free
registration) to enable live Agmarknet ingestion. The platform runs fully without it, showing an
explicit "not configured" state instead of invented prices.

---

## 10. Decisions I need from you

1. **Build location** — continue in `C:\Users\Dell\New project folder` (recommended: keeps weights,
   tests, DB and Stitch images in place) or create a clean copy?
2. **Market data seeding** — is it acceptable to ship an optional, clearly watermarked
   `DEMONSTRATION` price dataset so the dashboards can be demonstrated on a machine with no
   `OGD_API_KEY`, while real analytics remain strictly ingestion-only?
3. **Demo buyer records** — is it acceptable to seed the Stitch-named institutions
   (Kissan Agro Foods, TastyBite, Deccan Pure Agri-Tech, …) as `[DEMO]` records with fabricated-free
   contact fields left blank and a visible "not a verified business" banner?

Nothing will be built until you approve.
