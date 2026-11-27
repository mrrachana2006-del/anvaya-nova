# ANVAYA NOVA — Development Progress Log

> Append-only log. Newest entry at the bottom. Every entry records what changed, what was tested,
> and what remains.

---

## Entry 0 — Session baseline

**Date:** 15 November 2026
**Actor:** Senior Full-Stack / AI-ML / DB / QA

### Verified baseline state (before any changes)

| Check | Command | Result |
|---|---|---|
| Backend tests | `.venv\Scripts\python.exe -m pytest backend/tests -q` | **39 passed in 22.93 s** |
| Backend stack | venv introspection | Python 3.13.14, torch 2.15.0+cpu, fastapi 0.163.0, SQLAlchemy 2.1.8 |
| Frontend stack | `package.json` | React 18.3.1, Vite 6, Tailwind 3.4.17, TypeScript 5.7.3, lucide-react 0.475 |
| Node / npm | `node --version`, `npm --version` | v24.15.0 / 11.12.1 |
| Git | `git status` in project root | **not a git repository** |
| Database | `backend/anvaya_nova.db` | 52,328 B — crops 9, grading_standards 3, data_source_metadata 1, market_records 0 |
| Model weights | SHA-256 (recorded in Phase 1 report) | 3 files, unchanged |

### Work done in this entry

1. Extracted the three supplied Stitch ZIPs into `docs/stitch/source-zips/` (read-only forensic copy;
   originals in `Downloads` and `ui_reference/` untouched).
2. Visually inspected all 6 desktop renders and all 10 mobile slices.
3. Audited `backend/`, `src/`, `data/` and the model-weight registry.
4. Wrote `docs/PHASE_01_PROJECT_INSPECTION.md`.
5. Wrote `docs/PHASE_02_ARCHITECTURE_AND_PLAN.md`.

### Files created

- `docs/PHASE_01_PROJECT_INSPECTION.md`
- `docs/PHASE_02_ARCHITECTURE_AND_PLAN.md`
- `docs/DEVELOPMENT_PROGRESS.md` (this file)
- `docs/stitch/source-zips/**` (extracted reference copies)

### Files modified / deleted

None.

### Awaiting

User approval of the Phase 2 plan and answers to the three decisions in §10 of that document.

---

## Entry 1 — Phase 0 & Phase 1 foundation (backend + frontend shell)

**Date:** 15 November 2026
**Scope:** Groundwork, database schema, authentication/RBAC, router, design system, auth screens.

### Backend

- **Database backup before migration:** `backend/backups/anvaya_nova_pre_alembic_20261115_180918.db`.
- **Domain models (19 new tables)** in `backend/app/database/domain/`:
  `identity.py` (users, refresh_tokens, farmer_profiles, farmer_crops, buyer_profiles, industries,
  industry_requirements), `agriculture.py` (crop_varieties, produce_listings, quality_analyses,
  ai_predictions), `market.py` (market_sources, market_prices, market_ingestion_runs, market_alerts),
  `commerce.py` (decision_scenarios, procurement_requests, buyer_offers, contracts, deliveries,
  transactions, settlements), `platform.py` (notifications, audit_logs, system_settings) plus
  `storage_recommendations`, `post_harvest_protocols`, `value_added_products`.
- **`crops` extended additively** with `category`, `ai_supported`, `is_active`,
  `default_grading_standard_id`, `image_url`, `description`. Existing 9 rows preserved; registry now
  seeds **11 crops** (added ragi, ginger) with `data/reference/crops/crop_ragi.json` and
  `crop_ginger.json`.
- **Alembic baseline** (`backend/alembic/versions/0001_baseline.py`): non-destructive
  `Base.metadata.create_all` + guarded `op.add_column`; downgrade is a no-op. Applied to the dev DB —
  31 tables, crops = 11, grading_standards = 3, market_records = 0 (still zero: no fabricated prices).
- **Security:** stdlib `scrypt` password hashing, PyJWT access/refresh tokens with server-side
  refresh registry (`core/security.py`), role dependency helpers (`core/deps.py`), uniform error
  envelope (`core/errors.py`), append-only audit helper (`core/audit.py`).
- **Auth API:** `POST /api/v1/auth/register/farmer`, `register/buyer`, `login`, `refresh`, `logout`,
  `GET /auth/me`, `PATCH /auth/me/password`. Role permissions: farmer 7, buyer 7, admin 7.
- **Validation hardening:** `RequestValidationError` handler now stringifies `ctx` values so a
  `ValueError` raised inside a validator cannot crash the response encoder.
- **CORS fix:** `PATCH` was missing from `allow_methods`, which made the browser preflight for
  `PATCH /auth/me/password` return 400. Added; a regression test now asserts the preflight allows
  PATCH from the Vite origin.
- **Tests:** `backend/tests/conftest.py` (isolated temp DB + account factories) and
  `backend/tests/test_auth.py` (17 tests, including the CORS preflight). Suite result:
  **56 passed**. `pytest.ini` now sets `testpaths = backend/tests` so the live-server script in
  `scripts/` is not collected by accident.
- **Demo accounts:** `backend/scripts/seed_demo.py` (idempotent). Created:
  `admin@anvaya.local`, `farmer@anvaya.local`, `buyer@anvaya.local` — password `AnvayaDemo#2026`.
  Accounts are seeded as **not email-verified** (no verification flow exists yet). The buyer
  organization is prefixed `[DEMO]` and stamped `DEMONSTRATION`; no real company invented.

### Frontend foundation

- **API client** `src/lib/apiClient.ts`: bearer auth, single-flight refresh, `ApiError` with field
  errors, download helper.
- **Auth context** `src/lib/auth.tsx`: `/auth/me` bootstrap, login/register/logout, permissions.
- **Toasts** `src/lib/toast.tsx`: bounded queue, aria-live, auto-dismiss, reduced-motion-safe.
- **Formatters** `src/lib/format.ts`: `en-IN` currency/weight/percent/date/relative-time helpers;
  missing values render as an em dash, never zero.
- **UI kit** `src/components/ui/`: Button, Card/SectionCard, Field/Input/Textarea/Select/Checkbox,
  LoadingState/ErrorState/EmptyState/Notice, PageHeader/StatCard, DataTable (sortable, accessible),
  ProvenanceBadge + SourceLine, Tabs.
- **Router** `src/app/`: `paths.ts` (single route table), `AppRouter.tsx`, `AppShell.tsx`,
  `guards.tsx` (RequireAuth, HomeRedirect, RedirectIfAuthenticated, AccessDenied), `LotContext.tsx`,
  `navigation.ts` (role-aware nav + mobile tabs).
- **Auth screens:** `LoginPage`, `RegisterFarmerPage`, `RegisterBuyerPage` with client validation
  mirroring the Pydantic rules, field-level server errors and honest offline messaging.
- **Real settings:** `SettingsPage` changes the password through `PATCH /auth/me/password`, stores
  language/notification preferences per browser, and signs out.
- **Profile:** `ProfilePage` renders the live `/auth/me` record (farmer/buyer/admin) and states
  clearly that profile *editing* endpoints arrive in Phase 3.
- **Planned-module pages:** value addition, industry connect, contracts, reports, buyer workspace,
  admin sub-pages. They intentionally contain **no sample records**, list what is already live, and
  link to working modules.
- **Navigation:** sidebar, mobile drawer and bottom bar are role-aware and read the signed-in
  user's real name/role; sign-out works. The top bar's search now navigates between modules.
  Removed fabricated sidebar counters ("24 Mandis", "12 Matches", "3 Lots") and the fake activity
  feed; notifications show an honest empty state.
- **Design continuity:** all existing Stitch-derived pages remain unchanged and are now routed:
  `/dashboard`, `/quality`, `/market`, `/grade-wise`, `/decision-support`, `/post-harvest`,
  `/procurement`, `/settlements`.

### Verification

| Check | Command | Result |
|---|---|---|
| Backend tests | `.venv\Scripts\python.exe -m pytest -q` | **56 passed** in 19.38 s |
| TypeScript | `npx tsc --noEmit` | **clean** |
| Production build | `npm run build` | **built in 9.92 s**, 606 kB JS / 165 kB gzip |
| Alembic | `alembic upgrade head` | applied, 31 tables |
| Demo seed | `python -m backend.scripts.seed_demo` | 3 accounts created |
| Browser smoke | admin / farmer / buyer sign-in, role nav, route guards, password-change error path | **passed, no console errors** |

### Files created (frontend)

`src/lib/{format.ts,toast.tsx}`, `src/components/ui/{Button,Card,Field,States,PageHeader,Table,Tabs,ProvenanceBadge,index}.ts`,
`src/app/{paths,navigation,guards,AppShell,AppRouter,LotContext}.tsx` (`.ts` where appropriate),
`src/layouts/AuthLayout.tsx`, `src/pages/auth/{LoginPage,RegisterFarmerPage,RegisterBuyerPage}.tsx`,
`src/pages/{SettingsPage,ProfilePage,PlannedModulePage}.tsx`, `src/pages/planned/index.tsx`.

### Files modified (frontend)

`src/App.tsx` (now router root), `src/components/navigation/{DesktopSidebar,TopHeader,MobileDrawer,MobileBottomNav}.tsx`,
`src/data/types.ts` (extended `PageId`), `src/styles/index.css` (toast/drawer animations).

### Remaining / next

1. Phase 2 farmer modules: dashboard from DB, persisted quality analyses + PDF, market ingestion CLI
   (needs `OGD_API_KEY`), decision-support evaluation API.
2. Phase 3 buyer ecosystem and settlements; profile editing endpoints.
3. Phase 5 admin write actions and audit viewer.
4. `scripts/test_frontend_backend_integration.py` remains a manual live-server check; run it with the
   backend already listening on port 8000.

---

## Entry 2 — Quality session persistence, real user name, simpler farmer UX

**Date:** 15 November 2026
**Actor:** Senior Full-Stack / AI-ML / DB / QA

### Problem reported
1. Uploaded image disappears when leaving the quality analyzer and coming back.
2. Registered user's name does not show on the dashboard.
3. App too complex / hard for farmers to understand.

### Changes
- Created `src/app/QualitySessionContext.tsx`: app-level session store for uploaded photos, preview, active file, vision result, timings, error, selected specimen. Resets on sign-out/unmount; does not persist across full reload.
- Mounted `QualitySessionProvider` around `<Outlet/>` in `src/app/AppShell.tsx`.
- Refactored `TomatoQualityAnalyzerPage.tsx` to read/write uploads and inference from `useQualitySession()`; removed local duplicate state.
- `FarmerDashboardPage.tsx`: greeting now uses `useAuth().user.full_name` and farm location from `farmerProfile`; removed fabricated "AI Verified & Calibrated" / "Synced 4m ago" claims; card titles relabelled in plain language; sample-data honesty retained.
- `navigation.ts`: farmer nav grouped into 4 plain-language sections (Start here / Sell my produce / Store & add value / Account) with simpler labels; removed "AI" badge.
- Rendered section headers in `DesktopSidebar.tsx` and `MobileDrawer.tsx`.
- `TopHeader.tsx`: design-viewport switcher shown only to admins; search placeholder made farmer-friendly.
- Analyzer UI: plain-language headings/buttons/tabs; sample-data notice added; fabricated default timings (412ms/96.4%) replaced with "—".
- `DisclaimerBanner.tsx`: removed fabricated "Agmarknet API v2.4 Connected" / "ISO 22005 Ready" / "ICAR-Agmark Compliant" claims.

### Tests
- `npx tsc --noEmit` clean.
- `npm run build` succeeds (607.68 kB JS / 165.21 kB gzip).
- `.venv\Scripts\python.exe -m pytest backend/tests -q` → 56 passed.
- Browser smoke: login as `farmer@anvaya.local` shows "Namaste, Demo Farmer" + "Kestur, Mandya"; uploading a photo, navigating to Mandi prices and back keeps "Your photos (1)".

### Remaining
- Backend Phase 2/3 modules and DB-backed data still pending.
- Live Agmarknet ingestion blocked on missing OGD_API_KEY.
