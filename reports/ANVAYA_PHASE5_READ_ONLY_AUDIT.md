# ANVAYA NOVA — Phase 5 Project-Wide Enhancement and Reliability Audit

**Audit type:** Read-only inspection and reporting. No application code, tests, UI, schemas, migrations, dependencies, model weights or Git history were changed.
**Repository state during audit:** branch `phase5-development`, HEAD `e4c602b`, working tree clean, protected tag `phase4-acceptance-checkpoint` present and untouched.
**Date of audit:** 2026-11-27.
**Evidence notation:** `[Verified]` = directly observed in source/config or reproduced by a safe command. `[Potential risk]` = code path verified, downstream impact inferred but not reproduced. `[Unverified]` = observation that needs runtime/production confirmation. No secrets, API keys, tokens or passwords are reproduced in this report.

---

## 1. Executive summary

ANVAYA NOVA is a substantial, working application: a FastAPI backend with **149 OpenAPI paths / 161 operations** across 23 feature routers, and a React 18 + TypeScript frontend with 24 page components. All safe verification checks passed: **367 backend tests**, **22 Phase 4 acceptance tests** (subset), **49 frontend tests**, **TypeScript 0 errors**, **production build succeeds**, **backend byte-compilation succeeds**, and Alembic reports a single head (`0018_market_ingestion_enhancements`).

However, the audit found a material gap between the accepted backend capability and what users can actually operate. The most important issues are:

1. Entire feature surfaces are static demonstrations: `/settlements`, `/procurement`, the market "Demo Layout", and 10 planned-module pages. Some of these emit fabricated operational confirmations (driver OTPs, e-Sign receipts, escrow statements, WhatsApp/CSV "signed" documents).
2. The settlement UI carries mutually contradictory claims — "DEMONSTRATION — no real payment occurred" alongside "ESCROW SETTLED & DISBURSED" and "Instant UPI/NEFT Escrow Release".
3. Financial bookkeeping endpoints let the farmer set payment status to `paid` and self-verify payment, and let the farmer mutate the underlying transaction's deductions/net payable.
4. The CPU-heavy vision inference endpoint is unauthenticated; the UI's "live" provenance label is hardcoded rather than derived from server provenance; market quality flags are stored but never returned to clients.
5. Deployment hygiene is incomplete: hardcoded CORS origins, a persistent development secret fallback, `/docs` and `/redoc` exposed, unpinned Python dependencies, dual schema management (Alembic plus startup `create_all`), and a 774 kB single frontend chunk.

**Total findings: 48** — Critical 0, High 10, Medium 29, Low 9. None of the findings are Phase 1–4 regressions; they are gaps or risks that remain after Phase 4 acceptance. The highest-value Phase 5 work is to connect the already-built backend to the frontend, remove/README-label misleading demonstration state, and close the financial and inference trust boundaries — without touching the protected Phase 1 provenance rules, Phase 2 ingestion/KPI logic, model weights, Stitch UI design, schemas, migrations or existing tests.

---

## 2. Current architecture overview

### Backend
- **Framework:** FastAPI `0.163.0`, Pydantic v2, SQLAlchemy 2.x ORM, Alembic 18 migrations (head `0018_market_ingestion_enhancements`).
- **Inventory:** 23 included routers + root/health routes; **149 paths / 161 operations** in `app.openapi()` (note: FastAPI 0.163 uses `_IncludedRouter`, so `app.routes` is not a usable route inventory).
- **Modules:** auth/identity, crops/grading/crop knowledge, market telemetry + OGD ingestion, vision inference, quality persistence/PDF, farmer dashboard, decision support, post-harvest, value addition, listings, procurement, offers, contracts, deliveries, settlements, industries/B2C matching, B2C direct selling, provenance, admin buyer approval.
- **Persistence:** SQLite at `backend/anvaya_nova.db`; `create_all()` at startup plus `seed_reference_data()`; Alembic used separately for versioned migrations.
- **Security primitives:** scrypt password hashing, HS256 JWT access + rotating refresh tokens (stored as hashes), role guards (`FarmerUser`, `BuyerUser`, `ApprovedBuyerUser`, `AdminUser`), audit log writes for authentication and key mutations.

### Frontend
- **Stack:** React 18, TypeScript, Vite 6, Tailwind, React Router 6, Recharts, Vitest 5 + jsdom.
- **Structure:** `src/app` (router, guards, paths, navigation, lot context), `src/pages` (24 page components incl. `planned/`), `src/components` (shared UI, navigation, procurement, charts), `src/lib` (API client, auth, provenance, formatting), `src/services` (`api.ts` plus B2C/industry API modules).
- **Routing:** `AppRouter.tsx` maps 30+ URLs; role guards wrap B2C (farmer), contracts/deliveries (farmer/admin), buyer workspace (buyer/admin), and admin pages (admin).
- **Verification:** `tsc --noEmit` clean; `vite build` succeeds with a chunk-size warning (single 773.89 kB JS chunk, gzip 203.47 kB).

### Data provenance model
Phase 1 defines 11 provenance statuses, freshness thresholds per entity family, and an admin-only metadata write API. Ingestion validates OGD records and rejects invented/missing modal prices. Strengths are documented in §10; gaps are in §4.

---

## 3. Functional completeness findings

### FC-01 — Ten planned-module pages are reachable through live navigation
- **Module:** `src/pages/planned/index.tsx`, `src/app/AppRouter.tsx:201-223`, `src/app/navigation.ts`.
- **Description:** Ten `PlannedModulePage` stubs are routed and navigable: `ReportsPage`, `BuyerDashboardPage`, `BuyerRequirementsPage`, `AdminOverviewPage`, `AdminUsersPage`, `AdminCropsPage`, `AdminMarketPage`, `AdminAuditPage`, `ValueAdditionPage` (stub, unused by router), plus `SettlementsLandingNote`. These render explanatory copy and "planned" lists, not working features.
- **Evidence:** `PlannedModulePage` used 10× in `src/pages/planned/index.tsx` (lines 19, 50, 80, 110, 135, 165, 188, 212, 244, 273); router imports 8 of them at `AppRouter.tsx:36-46` and mounts them at lines 201–223. The live `/value-addition` route uses the real `src/pages/ValueAdditionPage.tsx`, so the stub there is dead code.
- **Status:** `[Verified]`.
- **Severity:** High.
- **Impact:** Farmers, buyers and admins cannot complete reporting, buyer-dashboard/requirements, user management, audit review or admin market-source workflows from the UI even though several backend endpoints already exist.
- **Recommended action:** Prioritise wiring the pages that have backend support first (admin buyer approvals already exist; audit and ingestion histories partially exist), and hide or clearly gate the rest behind "planned" navigation.
- **Dependencies/risks:** Must not invent agricultural data; any new admin write UI needs audit entries and role checks.

### FC-02 — `/grade-wise` renders the decision-support page
- **Module:** `src/app/AppRouter.tsx:179`, `src/app/paths.ts:18`, `src/app/navigation.ts:49`.
- **Description:** Navigation item "Grade-wise rates" routes to `/grade-wise`, which mounts `DecisionRoute` (`FarmerDecisionSupportPage`). The backend grade-wise estimate endpoint is never called by the frontend.
- **Evidence:** `<Route path={ROUTES.gradeWise} element={<DecisionRoute />} />`; search of `src/` finds no `grade-wise-estimate` call.
- **Status:** `[Verified]`.
- **Severity:** Medium.
- **Impact:** A primary navigation promise is not delivered; users see a different module than the label implies.
- **Recommended action:** Build a grade-wise view on `GET /market/grade-wise-estimate`, clearly labelling the grade factors as estimates (backend already returns `verification_status: ESTIMATE`).
- **Dependencies/risks:** Do not change the existing grade-factor logic in Phase 2 market service; display-only integration is sufficient.

### FC-03 — Settlement workspace is entirely static despite a complete settlement API
- **Module:** `src/app/AppRouter.tsx:96-99,199-200`, `src/pages/SettlementSlipPage.tsx`.
- **Description:** Both `/settlements` and `/settlements/:code` render the same static, hard-coded demonstration slip. No `useEffect`, no API import, and no settlement list/detail fetch exists in the page.
- **Evidence:** `SettlementSlipPage.tsx` imports only React, icons and two images; `grep` shows no `api.`/`useEffect`; backend exposes 13 settlement operations (`/settlements`, `/mine`, `/incoming`, detail, payment, verify, PDF slips).
- **Status:** `[Verified]`.
- **Severity:** High.
- **Impact:** None of the accepted Phase 3 settlement workflows are usable from the UI; users see a document that looks financial but is a layout preview.
- **Recommended action:** Add a real settlement list/detail page bound to `/settlements/mine` and `/settlements/incoming`, with PDF download through the existing slip endpoints; keep the demo slip behind an explicit "preview" route/label.
- **Dependencies/risks:** Must preserve the Phase 3.2.2.5 record model and PDF generator; token refresh for downloads must be fixed first (INT-02).

### FC-04 — Procurement & Contract Desk is a static demonstration with fake operational confirmations
- **Module:** `src/pages/MultiBuyerProcurementPage.tsx`.
- **Description:** The page has no API imports and drives all interactions from local `useState` and `alert()`. Confirmed fabricated confirmations include Aadhaar e-Sign, weighbridge certificates, escrow clearing statements, RFQ allocation and smart-contract creation.
- **Evidence:** Lines 44–49 demonstration banner; 87, 608, 670, 691, 702, 713, 768–770 `alert()` handlers with concrete reference numbers; no `api`/`useEffect` in the file.
- **Status:** `[Verified]`.
- **Severity:** High.
- **Impact:** Users can be misled into believing legally or financially significant actions occurred. The page duplicates, rather than uses, the real procurement/offer/contract/delivery workspace.
- **Recommended action:** Replace the demo page with a router-level view composed from the existing real procurement, offers, contracts and deliveries components, or make it an explicitly labelled design preview not reachable from normal role navigation.
- **Dependencies/risks:** Reuse existing `OffersPanel`/`ContractWorkspacePage`/`DeliveryWorkspacePage`; do not invent buyer names, escrow balances or compliance references.

### FC-05 — Market page controls and actions are only partially functional
- **Module:** `src/pages/MandiMarketAnalysisPage.tsx`.
- **Description:** (a) The 30 Days / Season YTD tabs change state but data is always fetched with a 7-day window; (b) surge/drop alert toggles are local only and never call `/market/alerts`; (c) multiple buttons use `alert()` to claim logistics dispatch with driver OTP/truck number, SMS verification codes and reefer booking with driver contact; (d) the sidebar asserts "Live vehicle queuing: 34 small commercial vehicles waiting unloading" regardless of backend data.
- **Evidence:** `timeRange` state at line 131 used only for button styling (lines 330–350) while `getWindowedMarketTrend(commodity, 7)` at line 149 is fixed; `alert()` at lines 1063, 1102, 1130, 1154; hardcoded queue text at line 937; no `/market/alerts` call anywhere in `src/services/api.ts`.
- **Status:** `[Verified]`.
- **Severity:** High.
- **Impact:** Non-functional time filters and alert configuration; fabricated operational detail presented inside an otherwise "official observations" page.
- **Recommended action:** Wire time range to the existing `days` parameter, wire alerts to the existing CRUD endpoints, remove `alert()`-based operational claims, and delete or clearly label the fixed yard-queue sentence.
- **Dependencies/risks:** Market ingestion and alert endpoints are admin/user-scoped respectively; no schema changes needed.

### FC-06 — Settlement slip action buttons fabricate documents and notifications
- **Module:** `src/pages/SettlementSlipPage.tsx:70-77`.
- **Description:** "Print / Save PDF" is real (`window.print()`), but three adjacent buttons only show `alert()` messages claiming a signed commercial CSV, an encrypted WhatsApp notification to a masked phone number, and additional fabricated settlement artefacts.
- **Evidence:** `alert('Downloading signed commercial settlement CSV (Ref: INV-KAF-2024-0892)...')` at line 70; `alert('Sharing verified settlement slip via encrypted WhatsApp notification to +91 9845X XXXXX...')` at line 77.
- **Status:** `[Verified]`.
- **Severity:** High.
- **Impact:** False audit/compliance artefacts; users may rely on a document that was never produced or sent.
- **Recommended action:** Remove the fake actions; expose only the real server-generated PDF slip (`/settlements/{mine|incoming}/{code}/slip.pdf`).
- **Dependencies/risks:** Same as FC-03.

### FC-07 — Lot selectors ignore real lots loaded by `LotContext`
- **Module:** `src/components/navigation/TopHeader.tsx:15,185-200`, `src/layouts/AppLayout.tsx:8,132`, `src/app/LotContext.tsx:64-91`.
- **Description:** `LotContext` fetches `/listings/mine` and maps real listings into lots, but the top-header dropdown and the "Switch Harvest Lot" modal both iterate the static `AVAILABLE_LOTS` array from `data/mockData.ts`, whose only entry is `DEMO_LOT`.
- **Evidence:** `import { AVAILABLE_LOTS } from '../../data/mockData'` in TopHeader and AppLayout; `DEMO_AVAILABLE_LOTS` initial state and real-listing fetch in `LotContext.tsx`.
- **Status:** `[Verified]`.
- **Severity:** Medium.
- **Impact:** After creating real produce listings, users still see only "DEMONSTRATION LOT — not a real harvest" in both selectors; lot switching is effectively non-functional.
- **Recommended action:** Pass `useLot().lots` into `AppLayout`/`TopHeader` and remove the static imports from those two components.
- **Dependencies/risks:** Preserve the explicit demonstration label when no listings exist.

### FC-08 — Notification and preference surfaces are not backed by a service
- **Module:** `src/components/navigation/TopHeader.tsx:253-277`, `src/pages/SettingsPage.tsx:21,48,78,248`.
- **Description:** The header always renders "No notifications yet … once the notifications service is enabled", although `FarmerDashboardPage` successfully reads `/farmers/me/dashboard.notifications`. Settings toggles (price drops, offers, settlements, weekly digest) are written only to `localStorage` (`anvaya.preferences`); there is no backend preferences API.
- **Evidence:** Hard-coded empty state in TopHeader; `window.localStorage.getItem/setItem(PREF_KEY)` in SettingsPage; no preferences route in the 149-path inventory.
- **Status:** `[Verified]`.
- **Severity:** Medium.
- **Impact:** Alert configuration appears saved but has no delivery effect; notifications are invisible in their primary global location.
- **Recommended action:** Render dashboard notifications in the header; either add a preferences API in Phase 5 or clearly mark those toggles as local-only UI preferences.
- **Dependencies/risks:** Any new notification channel must avoid invented price/offer content and must respect provenance.

### FC-09 — In-product and README status claims are internally inconsistent
- **Module:** `src/pages/planned/index.tsx:141,194`, `backend/README.md:68`.
- **Description:** `AdminOverviewPage` says buyer approval is "scheduled for Phase 5" while `AdminBuyersPage.tsx` already calls `/admin/buyers/{id}/approve|reject` and the backend exposes those endpoints. `BuyerRequirementsPage` says procurement API is not deployed although 12 procurement/offer routes exist. `backend/README.md` still says "9 registered crops" while the registry has 11.
- **Evidence:** Cited lines plus route inventory (`/api/v1/admin/buyers`, `/api/v1/procurement/requests`, `/api/v1/crops`).
- **Status:** `[Verified]`.
- **Severity:** Low.
- **Impact:** Users and operators cannot rely on documentation to understand what is live.
- **Recommended action:** Update status copy and README as part of Phase 5 documentation work; avoid changing functional behaviour.
- **Dependencies/risks:** None.

### FC-10 — Header search is navigation-only despite content-search placeholder
- **Module:** `src/components/navigation/TopHeader.tsx:81-91,110`.
- **Description:** The input filters `navForRole()` labels and navigates to a page; it does not search quality analyses, listings, prices or buyers, though the placeholder says "Search: quality, prices, buyers…".
- **Status:** `[Verified]`.
- **Severity:** Low.
- **Impact:** Minor expectation mismatch; no data loss.
- **Recommended action:** Change the placeholder or implement real content search using existing list endpoints.
- **Dependencies/risks:** None.

---

## 4. Data accuracy and provenance findings

### DQ-01 — Market quality flags are stored but never exposed; unavailable values become 0
- **Module:** `backend/app/services/market_ingestion_service.py:123-134`, `backend/app/database/models.py:68`, `backend/app/schemas/market.py:23-37`, `backend/app/services/market_service.py:84-118`.
- **Description:** Ingestion replaces missing min price, max price and arrivals with `0.0` and records flags (`min_price_unavailable`, `max_price_unavailable`, `arrivals_unavailable`) in `market_records.quality_flags`. `MarketPriceItem` has no `quality_flags` field, so `/market/prices` returns zeros with no client-visible indication that they are placeholders.
- **Status:** `[Verified]`.
- **Severity:** Medium.
- **Impact:** Zero can be read as a genuine observed price/arrival. KPI code deliberately filters `> 0`, but the raw prices endpoint does not.
- **Recommended action:** Add `quality_flags` to the response schema and render "unavailable" instead of `0` in the UI. Do not alter ingestion validation or stored values.
- **Dependencies/risks:** Schema addition is additive; existing tests should remain compatible if the field is optional with a default.

### DQ-02 — Frontend hardcodes provenance status in market live mode
- **Module:** `src/pages/MandiMarketAnalysisPage.tsx:318-324`.
- **Description:** `ProvenanceInfo` receives `verification_status: useLiveBackendMode ? 'LATEST_AVAILABLE' : 'DEMONSTRATION'` and a fixed source name, regardless of each record's actual `verification_status`, observation age, or `STALE` classification. Backend `classify_freshness()` and `effective_status()` (`provenance_service.py:83-97,150-153`) are not called by any market service.
- **Status:** `[Verified]`.
- **Severity:** Medium.
- **Impact:** Stale or unverified observations can be displayed as "Latest available"; the Phase 1 freshness taxonomy is effectively bypassed in the primary market UI.
- **Recommended action:** Derive the badge from the server response (or call provenance metadata/freshness) and surface `STALE`/`PENDING_VERIFICATION` when applicable.
- **Dependencies/risks:** Do not modify Phase 1 provenance thresholds or Phase 2 KPI computation; this is presentation/integration only.

### DQ-03 — "API online" indicator conflates reachability with data availability
- **Module:** `src/pages/MandiMarketAnalysisPage.tsx:154-159,369-384`.
- **Description:** `setMarketApiConnected(true)` is set whenever `getMarketStatus()` resolves, even when the returned status is `STANDBY_AWAITING_INGESTION` with `total_local_records = 0`; the green pulsing dot is rendered from that boolean.
- **Status:** `[Verified]`.
- **Severity:** Medium.
- **Impact:** A healthy API with no verified prices looks like a live price feed.
- **Recommended action:** Drive the indicator from both reachability and `status`/record count; keep the existing guardrail notice.
- **Dependencies/risks:** None.

### DQ-04 — Hardcoded economic assumptions and fabricated demo values in the market page
- **Module:** `src/pages/MandiMarketAnalysisPage.tsx:126-129,185-190,505-509,649,667,910-912`.
- **Description:** Freight calculator uses an unexplained fixed "Bangalore spread = +₹150 / Qtl" plus default fuel/toll and cess values. "Demo Layout" mode shows fixed ₹1,900/₹2,450/₹2,800 KPIs, "5.4%" and "4 Mandis Synced". Demo charts (e.g. `DailyArrivalPressureChart`) are rendered in that mode.
- **Status:** `[Verified]` (the values are labelled "Demo Layout" in the UI; the economic assumption is not cited).
- **Severity:** Medium.
- **Impact:** Users may treat unstated assumptions as platform-endorsed estimates; demo figures remain visible via a one-click toggle.
- **Recommended action:** Label the spread as a user input with editable value and provenance note; consider disabling demo mode for non-admin users.
- **Dependencies/risks:** Do not change any stored market data or provenance.

### DQ-05 — Settlement slip contains contradictory payment claims
- **Module:** `src/pages/SettlementSlipPage.tsx:38-58,91-97,583`.
- **Description:** The page shows "DEMONSTRATION DATA — NOT A REAL SETTLEMENT" and "DEMONSTRATION — no real payment occurred", but the same document states "ESCROW SETTLED & DISBURSED", shows a fake transaction hash, advertises "Instant UPI/NEFT Escrow Release", and includes a statutory declaration describing an electronic tax invoice.
- **Status:** `[Verified]`.
- **Severity:** High.
- **Impact:** A document explicitly marked non-real simultaneously asserts legal/financial settlement — a high-risk trust and compliance ambiguity.
- **Recommended action:** Remove or neutralise all disbursement/tax-invoice claims in the preview; use the backend-generated PDF for any real settlement.
- **Dependencies/risks:** Do not modify the accepted PDF generator; only the static preview page needs correction.

### DQ-06 — Dashboard contains fabricated operational state
- **Module:** `src/pages/FarmerDashboardPage.tsx:81-86,892-917`.
- **Description:** "Kolar Reefer Hub — 14 km away • 48 crates open" and the "Reserve Space"/"✓ 48 Crates Held" toggle are purely local state; "Refresh Clusters" is an 800 ms spinner with no backend call; "Recent activity" is explicitly labelled "Sample". Real dashboard data is fetched separately and displayed in a distinct block.
- **Status:** `[Verified]`.
- **Severity:** Medium.
- **Impact:** Users may believe a cold-chain booking was made and that capacity numbers are real.
- **Recommended action:** Remove the fake reservation or label it as a layout preview; connect to real delivery/storage capacity only when an API exists.
- **Dependencies/risks:** None.

---

## 5. Frontend–backend integration findings

### INT-01 — Several implemented backend endpoints have no frontend caller
- **Module:** `src/services/api.ts`, `src/services/*.ts`, backend route inventory.
- **Description:** No frontend call exists for `/market/alerts` (GET/POST/DELETE), `/market/ingest`, `/market/ingestion-runs`, `/market/trend`, `/market/grade-wise-estimate`, `/settlements/*` (see FC-03), `/admin/users`-style user management (does not exist), and `/deliveries/*/acknowledgements` / `/history` detail views.
- **Evidence:** Endpoint-literal scan of all `src/**/*.ts(x)` found 91 unique literals; every literal that is present maps to a real backend path, but the listed backend paths have no counterpart.
- **Status:** `[Verified]`.
- **Severity:** Medium.
- **Impact:** Accepted backend capability is unreachable; users perform equivalent actions through static UI or not at all.
- **Recommended action:** Build thin API-client functions and wire them to the relevant pages first; avoid creating new endpoints.
- **Dependencies/risks:** Existing DTOs already cover these routes.

### INT-02 — Binary downloads bypass token refresh and timeout handling
- **Module:** `src/lib/apiClient.ts:246-265`.
- **Description:** `api.download()` issues a raw `fetch` with the current access token; unlike `request()`, it has no 401 refresh retry, no `AbortSignal`, and no timeout. A PDF requested with an expired access token fails with 401 even though a valid refresh token is stored.
- **Status:** `[Verified]`.
- **Severity:** Medium.
- **Impact:** Quality-report and settlement/contract PDF downloads fail intermittently after 120 minutes; users see a generic error with no recovery.
- **Recommended action:** Route downloads through the same refresh logic as `request()` (e.g. retry once after `refreshAccessToken()`), and accept a signal.
- **Dependencies/risks:** Preserve `Content-Disposition` filename parsing.

### INT-03 — Silent failures hide backend errors on key pages
- **Module:** `FarmerDashboardPage.tsx`, `MandiMarketAnalysisPage.tsx`, `IndustryProfilePage.tsx`, `PostHarvestManagementPage.tsx`, `TomatoQualityAnalyzerPage.tsx`.
- **Description:** 12 occurrences of `.catch(() => null)` / `.catch(() => {})` discard errors. Examples: dashboard contracts/statistics (`FarmerDashboardPage.tsx:59-73`), market status/prices/trend/KPI (`MandiMarketAnalysisPage.tsx:146-150`).
- **Status:** `[Verified]`.
- **Severity:** Medium.
- **Impact:** Users see empty or stale data with no error or retry affordance; failures are hard to diagnose.
- **Recommended action:** Normalise failures through a shared error state (`ErrorState` component already exists) while keeping the existing fallback notices for genuinely unavailable data.
- **Dependencies/risks:** None.

### INT-04 — No default request timeout or cancellation on API calls
- **Module:** `src/lib/apiClient.ts:174-214`.
- **Description:** `fetch()` is called without a default `AbortSignal`/timeout; `signal` is only used when a caller explicitly supplies it (no caller in `src/` does so).
- **Status:** `[Verified]`.
- **Severity:** Medium.
- **Impact:** A stalled backend or proxy leaves loading spinners indefinitely; no bounded failure path for slow market or vision requests.
- **Recommended action:** Add a configurable default timeout with `AbortController`, preserving caller-supplied signals.
- **Dependencies/risks:** Vision inference is CPU-heavy and may legitimately take seconds — choose a generous timeout and surface a clear message.

### INT-05 — Header notifications are disconnected from dashboard notifications
- **Module:** `src/components/navigation/TopHeader.tsx:253-277`, `src/pages/FarmerDashboardPage.tsx:223-230`.
- **Description:** The global bell always shows "No notifications yet". The dashboard successfully renders `realDashboard.notifications`, proving data is available from `/farmers/me/dashboard`.
- **Status:** `[Verified]`.
- **Severity:** Medium.
- **Impact:** In-app alerts are effectively invisible outside the dashboard; settings toggles (FC-08) appear inert.
- **Recommended action:** Fetch/reuse the same dashboard payload in the header or add a small notifications API for authenticated users.
- **Dependencies/risks:** None.

---

## 6. Security and access-control findings

No secrets, keys or password values were read into or reproduced in this report.

### SEC-01 — Vision inference endpoint is unauthenticated and CPU-expensive
- **Module:** `backend/app/routes/vision.py:15-34`, `backend/app/services/vision_service.py:40-41,69-72,409-420`.
- **Description:** `POST /api/v1/vision/inference` declares no auth dependency. It reads the entire upload into memory, then validates size (15 MB), pixel bounds (50 MP) and format. Inference runs YOLO11n + two EfficientNet-B0 models on CPU via a singleton pipeline; tests invoke the function directly and contain no auth assertion.
- **Status:** `[Verified]` (endpoint behaviour); `[Potential risk]` (resource-exhaustion impact in production).
- **Severity:** High.
- **Impact:** Anonymous callers can consume substantial CPU/memory and repeatedly trigger model inference; no rate limit, queue or request budget exists.
- **Recommended action:** Require an authenticated (at minimum farmer) role, enforce the configured `MAX_UPLOAD_BYTES` consistently, add rate limiting/queueing, and stream or spool uploads with a hard cap before model execution.
- **Dependencies/risks:** Frontend quality analyser already authenticates, so adding auth is compatible; do not retrain or replace weights.

### SEC-02 — Farmer can set payment status and self-verify a settlement, and mutate transaction money fields
- **Module:** `backend/app/routes/settlements.py:97-118`, `backend/app/services/settlements_service.py:197-257`.
- **Description:** `PATCH /settlements/mine/{code}/payment` sets `payment_status` to any of `pending|processing|paid|failed` supplied by the farmer, plus reference/date; `POST /settlements/mine/{code}/verify-payment` sets `payment_verified = True` and `verified_by_user_id = user_id` for the same farmer. Separately, `update()` lets the farmer overwrite `transport_charge`, `processing_charge`, `other_deductions` on both settlement and its `Transaction`, then recomputes `net_payable`. Backend docstring states "No money is moved; payment_status is bookkeeping only", and `test_settlements.py:166-172` explicitly encodes farmer-set `paid` as expected behaviour.
- **Status:** `[Verified]`.
- **Severity:** High.
- **Impact:** Bookkeeping can claim payment and verification without any buyer/bank evidence; a farmer can alter a buyer-agreed transaction's deductions — a financial-integrity and non-repudiation gap even if no funds move.
- **Recommended action:** Make payment status/verification buyer- or system-controlled (or require supporting reference evidence and separate roles), and freeze transaction money fields after contract confirmation. Audit every change.
- **Dependencies/risks:** Changing this alters accepted Phase 3 behaviour; tests must be updated only after explicit approval, since this audit does not modify tests.

### SEC-03 — No login rate limiting or account lockout
- **Module:** `backend/app/services/auth_service.py:259-283`, `backend/app/routes/auth.py:32-149`.
- **Description:** `authenticate()` performs a single scrypt verification per request with no attempt counter, backoff, lockout or CAPTCHA; failure responses are uniform (good) but unlimited.
- **Status:** `[Verified]` (absence of controls); `[Potential risk]` (brute-force success probability).
- **Severity:** High.
- **Impact:** Online password guessing is feasible; scrypt cost raises CPU usage per attempt.
- **Recommended action:** Add per-account and per-IP throttling with exponential backoff and audit-logged lockouts; keep uniform error messages.
- **Dependencies/risks:** Adding a dependency is out of scope for this audit; implement with existing stdlib/DB primitives if possible to preserve dependency freeze.

### SEC-04 — Refresh-token replay does not revoke the token family
- **Module:** `backend/app/services/auth_service.py:286-318`.
- **Description:** Rotation revokes only the presented refresh token (`record.revoked_at = now`). If a previously rotated token is replayed, `refresh_session()` returns 401 `refresh_mismatch`/`refresh_revoked` but does not revoke descendants issued from it.
- **Status:** `[Verified]`.
- **Severity:** Medium.
- **Impact:** A stolen older refresh token can be detected but the attacker's newer session remains valid.
- **Recommended action:** Add a family/session identifier to refresh records and revoke all tokens in the family on replay detection.
- **Dependencies/risks:** Requires a migration in Phase 5 (schemas/migrations are out of scope here); plan carefully to preserve active sessions.

### SEC-05 — Access and refresh tokens stored in `localStorage`
- **Module:** `src/lib/apiClient.ts:16-49`, `src/lib/auth.tsx:1-6`.
- **Description:** Both tokens persist in `window.localStorage`. The code comments acknowledge this design. No XSS vector was found in this audit, but any injected script could read both tokens.
- **Status:** `[Potential risk]`.
- **Severity:** Medium.
- **Impact:** Token theft via XSS or shared-browser use; logout clears them but stolen copies remain usable until expiry/revocation.
- **Recommended action:** Evaluate HttpOnly/Secure cookie refresh tokens and in-memory access tokens; at minimum add strict CSP and token-rotation on sensitive actions.
- **Dependencies/risks:** Requires coordinated frontend/backend change; refresh already rotates, which helps.

### SEC-06 — Persistent development secret fallback when `SECRET_KEY` is unset
- **Module:** `backend/app/config.py:64-69,90-105`.
- **Description:** If `SECRET_KEY` is empty, the app reads or creates `backend/.dev_secret` and uses it as the JWT signing key. There is no production-mode guard that refuses to start without an explicitly configured key.
- **Status:** `[Verified]`.
- **Severity:** High.
- **Impact:** A deployment that forgets to set `SECRET_KEY` silently signs tokens with a file on disk; if that file is copied to production, tokens can be forged. (The file is git-ignored; no value is disclosed here.)
- **Recommended action:** Fail fast when `DEBUG=false` and `SECRET_KEY` is unset; keep the dev fallback strictly behind `DEBUG=true`.
- **Dependencies/risks:** Local developers must set `DEBUG=true` or provide a key; .env.example already documents key generation.

### SEC-07 — CORS origins are hardcoded and interactive API docs are exposed
- **Module:** `backend/app/config.py:51-59`, `backend/app/main.py:58-74,63-64`.
- **Description:** `CORS_ORIGINS` is a class-level literal, not read from the environment, so the documented `.env` cannot change it. `allow_credentials=True` with `allow_headers=["*"]`, and `/docs` + `/redoc` are enabled unconditionally.
- **Status:** `[Verified]`.
- **Severity:** Medium.
- **Impact:** Production frontends on other origins break; API surface and schemas are publicly browsable, easing reconnaissance.
- **Recommended action:** Read CORS origins from an env list, restrict methods/headers, and disable docs/redoc when `DEBUG=false`.
- **Dependencies/risks:** Existing local development origins must be retained as defaults.

### SEC-08 — Audit client IP trusts unvalidated `X-Forwarded-For`
- **Module:** `backend/app/core/deps.py:126-131`.
- **Description:** `client_ip()` takes the first `X-Forwarded-For` value verbatim, with no trusted-proxy list or validation.
- **Status:** `[Verified]` (behaviour); `[Potential risk]` (spoofed audit entries).
- **Severity:** Low.
- **Impact:** Audit records can attribute actions to arbitrary IPs unless a trusted proxy overwrites the header.
- **Recommended action:** Honour the header only from known proxy addresses; validate as an IP literal.
- **Dependencies/risks:** None.

### SEC-09 — Verified industry contact details are publicly enumerable
- **Module:** `backend/app/routes/industries.py:263-269`, `backend/app/services/industries_service.py:352-366`.
- **Description:** `GET /industries/{id}/contact` has no auth dependency. The service returns full contact details when `verification == VERIFIED` and a redacted response otherwise.
- **Status:** `[Verified]` (endpoint/service behaviour); `[Potential risk]` (scraping/enumeration).
- **Severity:** Low.
- **Impact:** Verified organizations' contact details can be harvested without an account or rate limit.
- **Recommended action:** Require an authenticated buyer/farmer session and throttle contact lookups if the directory is not intended to be public.
- **Dependencies/risks:** Industry Connect page already authenticates users; change is compatible.

### SEC-10 — Provenance metadata reads are not ownership-scoped
- **Module:** `backend/app/routes/provenance.py:35-47`, `backend/app/services/provenance_service.py:109-117`.
- **Description:** Any farmer-authenticated user can read provenance metadata for arbitrary `entity_type`/`entity_id` combinations; writes are correctly admin-only.
- **Status:** `[Verified]`.
- **Severity:** Low.
- **Impact:** Metadata (including `notes`) of other entities is readable; sensitivity depends on what admins store there.
- **Recommended action:** Scope reads to entities the caller owns, or make provenance metadata explicitly public and document that `notes` must not contain sensitive data.
- **Dependencies/risks:** Frontend currently calls this endpoint from shared pages; check callers before tightening.

### SEC-11 — Quality analysis trusts client-supplied inference payload
- **Module:** `backend/app/routes/quality.py:22-33`, `backend/app/services/quality_service.py:55-109,63-80`.
- **Description:** `POST /quality/analyses` accepts a JSON `vision_result` and persists `model_name`, `model_version`/verification status, weights SHA-256, specimen counts and grades directly from that client payload. Image type is taken from client `content_type` (extension/size are checked; size limit hardcoded at 10 MB rather than the configured 8 MB).
- **Status:** `[Verified]`.
- **Severity:** Medium.
- **Impact:** A client can save arbitrary AI claims attributed to a model/weights hash without running the server pipeline, weakening the evidentiary value of stored analyses.
- **Recommended action:** Either re-run server inference and compare, or stamp server-side model metadata from `get_vision_pipeline().hashes` and mark client-supplied results with an explicit `FARMER_ENTERED`/`USER_ENTERED` provenance status.
- **Dependencies/risks:** Preserve existing stored rows and PDF output format; do not modify weights.

---

## 7. Performance and reliability findings

### PERF-01 — Leading-wildcard `ILIKE` filters defeat market indexes
- **Module:** `backend/app/services/market_service.py:75-84,123-128,153,194-196,237-239,281-283,337-347`; migrations `0018_market_ingestion_enhancements.py:54-57`.
- **Description:** B-tree indexes exist on `commodity`, `arrival_date`, `district`, `market`, but every query uses `ILIKE '%value%'`, which cannot use those indexes. Eight `.all()` calls load full result sets into Python for aggregation. `get_crop_price_summary()` additionally runs one query per mapped commodity per crop (N+1).
- **Status:** `[Verified]` (query patterns); `[Potential risk]` (impact at large data volumes).
- **Severity:** Medium.
- **Impact:** Linear scans and full-row materialisation as ingested history grows; slow market pages and KPI summaries.
- **Recommended action:** Use exact/prefix comparisons where possible, date-range filters in SQL, server-side aggregation (`group_by`) and server-side pagination for `/market/prices`.
- **Dependencies/risks:** Must preserve Phase 2 KPI semantics — validate with existing market/KPI tests.

### PERF-02 — Widespread unbounded `.all()` loading in services
- **Module:** `backend/app/services/*.py`.
- **Description:** 44 `.all()` occurrences across 15 service files, with the highest counts in `market_service.py` (8), `delivery_service.py` (5), `farmer_dashboard_service.py` (5) and `industries_service.py` (4). 57 route declarations use `Pagination`, but several list helpers are unbounded.
- **Status:** `[Verified]`.
- **Severity:** Medium.
- **Impact:** Memory growth and latency on large datasets; inconsistent pagination behaviour across endpoints.
- **Recommended action:** Audit each `.all()` for an existing `limit`, push aggregation into SQL, and apply the shared `Pagination` dependency consistently.
- **Dependencies/risks:** Existing response shapes must stay compatible with frontend clients.

### PERF-03 — Frontend ships as a single large chunk with no code splitting
- **Module:** `vite.config.ts`, `src/app/AppRouter.tsx`, build output.
- **Description:** No `React.lazy`, dynamic `import()` or `manualChunks`. `vite build` produces one 773.89 kB JS chunk and warns that chunks >500 kB need splitting; several large images are also bundled.
- **Status:** `[Verified]`.
- **Severity:** Medium.
- **Impact:** Slow initial load, especially on low-bandwidth/mobile devices important to farmer users.
- **Recommended action:** Lazy-load heavy routes (quality analyser, market, post-harvest, admin) and vendor chunks; keep the Stitch design intact.
- **Dependencies/risks:** Route guards and loading states must remain correct after splitting.

### PERF-04 — SQLite concurrency configuration is minimal
- **Module:** `backend/app/database/session.py:8-14`, `backend/app/services/delivery_service.py:169`.
- **Description:** Engine uses `check_same_thread=False` but no explicit WAL mode or `busy_timeout`; delivery creation issues `BEGIN IMMEDIATE`. Default SQLite busy timeout is short and writes are serialized.
- **Status:** `[Verified]` (configuration); `[Potential risk]` (concurrent-write failures not reproduced).
- **Severity:** Medium.
- **Impact:** Under concurrent writes (multiple deliveries/settlements/ingestion runs), `database is locked` errors and request failures are possible.
- **Recommended action:** Configure WAL + busy timeout for SQLite, or move to PostgreSQL for multi-worker deployment; add a documented single-writer policy if SQLite is retained.
- **Dependencies/risks:** No schema changes; validate with existing concurrency-sensitive delivery tests.

### PERF-05 — Dual schema management: Alembic plus startup `create_all`
- **Module:** `backend/app/main.py:46-55`, `backend/app/database/init_db.py:24-33`.
- **Description:** Lifespan calls `init_db()`, which runs `Base.metadata.create_all()` and seeds reference data; Alembic migrations are maintained separately (`0011_settlements`, `0018_market` etc.). `create_all()` creates missing tables but never applies ALTER-style migrations to existing ones.
- **Status:** `[Verified]`.
- **Severity:** Medium.
- **Impact:** Schema drift between model metadata, migration history and an existing database is possible; fresh installs and upgraded installs may differ.
- **Recommended action:** Make Alembic the single schema authority and keep seeding idempotent; document the upgrade path.
- **Dependencies/risks:** High — must not modify migrations in this audit; plan a checked migration-verification step for Phase 5.

### PERF-06 — Upload limits are inconsistent and applied after buffering
- **Module:** `backend/app/config.py:73-75`, `backend/app/routes/vision.py:46-59`, `backend/app/services/vision_service.py:40,66-72`, `backend/app/services/quality_service.py:63-73`.
- **Description:** Configured `MAX_UPLOAD_BYTES` = 8 MB is unused by both upload paths. Vision validator enforces 15 MB after `file.file.read()`, quality persistence hardcodes 10 MB. The vision route trusts client `content_type` only indirectly (validator checks decoded format), but the whole payload is already in memory.
- **Status:** `[Verified]`.
- **Severity:** Medium.
- **Impact:** Memory spikes on large uploads; operators cannot tune limits via the documented environment variable.
- **Recommended action:** Use one configured limit in middleware/route before reading, stream to a bounded spool, and align quality/vision limits.
- **Dependencies/risks:** Do not change model weights or inference logic.

### PERF-07 — Database initialization failures are swallowed
- **Module:** `backend/app/main.py:46-55`.
- **Description:** `init_db()` exceptions are logged but not raised; the application continues serving requests and the root endpoint reports `"status": "operational"`.
- **Status:** `[Verified]` (code); `[Potential risk]` (production impact).
- **Severity:** Low.
- **Impact:** A broken/missing database may be detected only when a request fails.
- **Recommended action:** Fail startup on schema/seed errors or expose a genuine degraded state via `/health`.
- **Dependencies/risks:** None.

---

## 8. Testing and quality-assurance findings

### QA-01 — Frontend tests cover API helpers, not pages, guards or router behaviour
- **Module:** `src/test/*` (8 files, 49 tests).
- **Description:** Tests cover B2C/contract/industry/offer/procurement API clients, presentation helpers, provenance helpers, one component (`OffersPanel`) and a sanity test. No tests exercise `AppRouter`, role guards, `LotContext`, `SettlementSlipPage`, `MandiMarketAnalysisPage`, the alerts/toggles, or the demo-lot selectors.
- **Status:** `[Verified]`.
- **Severity:** Medium.
- **Impact:** High-risk UI gaps (FC-01–FC-08) are invisible to CI.
- **Recommended action:** Add focused component/integration tests for guards, lot selection, settlement list/slip, and provenance labelling; mock `fetch` consistently via the existing pattern.
- **Dependencies/risks:** This audit does not modify existing tests; new tests would be Phase 5 work subject to approval.

### QA-02 — Existing tests encode the insecure settlement payment behaviour as expected
- **Module:** `backend/tests/test_settlements.py:166-172`.
- **Description:** A test asserts that a farmer PATCH sets `payment_status` to `paid` and preserves the reference. This is consistent with current implementation but conflicts with a stricter control model.
- **Status:** `[Verified]`.
- **Severity:** Medium.
- **Impact:** Fixing SEC-02 will require deliberately updating an accepted test — a governance decision, not a silent change.
- **Recommended action:** Treat SEC-02 as a Phase 5 decision item; obtain explicit approval before altering the test or endpoint semantics.

### QA-03 — Security-focused tests are absent for several verified gaps
- **Module:** `backend/tests/test_vision.py`, `backend/tests/test_auth.py`, settlement tests.
- **Description:** Vision route tests call `run_vision_inference()` directly and never assert authentication; auth tests verify 401s and refresh reuse rejection but not rate limiting or token-family revocation; settlement tests do not cover self-verification (`verify-payment`) or transaction-field mutation after confirmation.
- **Status:** `[Verified]`.
- **Severity:** Medium.
- **Impact:** Regressions in trust boundaries would not be caught.
- **Recommended action:** Add negative tests for unauthenticated vision calls, repeated failed logins, replayed rotated refresh tokens, and farmer attempts to verify payments.
- **Dependencies/risks:** Must keep existing tests unchanged until approval.

### QA-04 — Minor test-tooling warning
- **Module:** backend test output.
- **Description:** Backend suite emits `StarletteDeprecationWarning` about `httpx` with `starlette.testclient`; all tests still pass.
- **Status:** `[Verified]`.
- **Severity:** Low.
- **Impact:** Future dependency upgrades may break the test client.
- **Recommended action:** Track upstream guidance; do not upgrade dependencies as part of this audit.
- **Dependencies/risks:** Dependency freeze applies.

---

## 9. Deployment-readiness findings

### DEP-01 — Backend dependencies are loosely pinned and heavy
- **Module:** `backend/requirements.txt`.
- **Description:** All packages use `>=` lower bounds (only `ultralytics` has an upper bound). The stack includes torch, torchvision, ultralytics, opencv and pandas; no lock file or hashes are present.
- **Status:** `[Verified]`.
- **Severity:** Medium.
- **Impact:** Non-reproducible builds; a future release can break inference or API behaviour without a code change.
- **Recommended action:** Produce a pinned requirements lock with hashes in Phase 5 (dependency changes are out of scope for this audit).
- **Dependencies/risks:** Pinning must match the tested environment (FastAPI 0.163, Vite 6.4).

### DEP-02 — Missing production deployment configuration
- **Module:** `backend/app/main.py`, `backend/app/config.py`, repository root.
- **Description:** No Dockerfile, process-manager config, production server command, or environment-driven CORS/docs controls; README describes only `uvicorn ... --reload`. Interactive docs are enabled by default (SEC-07).
- **Status:** `[Verified]`.
- **Severity:** Medium.
- **Impact:** Deploying as-is risks using a development server and unrestricted docs/CORS in production.
- **Recommended action:** Add deployment documentation and a production entrypoint with explicit env configuration; keep ports/TLS/proxy settings documented.
- **Dependencies/risks:** No application-code changes in this audit.

### DEP-03 — Documentation is stale relative to implemented scope
- **Module:** `backend/README.md:60-92`, `src/pages/planned/index.tsx`.
- **Description:** Backend README lists only 7 endpoints and "9 registered crops"; the application has 161 operations and 11 crops. Several UI status banners describe features as undeployed when they are live.
- **Status:** `[Verified]`.
- **Severity:** Low.
- **Impact:** Operators cannot rely on the README for deployment or support.
- **Recommended action:** Refresh docs as part of Phase 5 acceptance, without changing behaviour.
- **Dependencies/risks:** None.

### DEP-04 — No documented monitoring, log retention or backup procedure
- **Module:** repository documentation, `backend/app/core/audit.py`, `backend/anvaya_nova.db`.
- **Description:** Structured logging and an audit table exist, but there is no documented retention, alerting, backup/restore, or integrity-check procedure for the SQLite database and uploaded `backend/media/` files.
- **Status:** `[Verified]` (documentation absence).
- **Severity:** Medium.
- **Impact:** Data loss or undetected failures in production; audit evidence may be lost.
- **Recommended action:** Define backup cadence for DB + media, log retention, and minimal health/metrics alerting.
- **Dependencies/risks:** No code changes required for the documentation itself.

### DEP-05 — Unused configuration flag
- **Module:** `backend/app/config.py:83-84`.
- **Description:** `ALLOW_DEMO_DATA` is defined and documented in `.env.example`, but no backend module reads it (scan of `backend/app/**/*.py` finds only the definition).
- **Status:** `[Verified]`.
- **Severity:** Low.
- **Impact:** Operators may believe demo data can be disabled via configuration when it cannot.
- **Recommended action:** Either implement the flag where demo records are loaded or remove it from configuration and documentation.
- **Dependencies/risks:** No stored data changes.

---

## 10. Existing strengths and correctly implemented features

1. **Clean verification baseline.** 367 backend tests, 22 acceptance tests and 49 frontend tests pass; TypeScript has 0 errors; production build succeeds; backend byte-compiles; Alembic has one head.
2. **Complete, coherent API surface.** All 91 unique `/api/v1/...` literals in frontend source map to real backend paths — no broken endpoint literals were found. 149 paths / 161 operations are documented via `app.openapi()`.
3. **Strong Phase 1 provenance design.** 11 explicit statuses with "requires evidence" metadata, conservative freshness thresholds, and an explicit `STALE`/`PENDING_VERIFICATION` taxonomy. Ingestion writes provenance records with admin audit entries.
4. **Truth-in-agriculture market guardrails.** Ingestion rejects missing/invalid modal prices instead of fabricating them (the only zero substitutions are flagged fields for min/max/arrivals). `/market/status` reports `NO_CREDENTIALS`/standby state, and KPI computation filters invalid/zero prices, uses one observation date for all KPIs, and takes one latest valid observation per market.
5. **Real end-to-end commerce workflows.** Procurement requests → offers/counteroffers/history → contracts → deliveries (with scheduling, dispatch, transit, acknowledgement and PDF receipts) → settlements are implemented in the backend with role-scoped lists and owner/counterparty isolation.
6. **Authentication fundamentals.** scrypt password hashing, uniform login failures, hashed and rotated refresh tokens, role guards re-validated from `/auth/me` on boot, audit logging of auth events, and approved-buyer gating for commercial actions.
7. **SQL-injection resistance.** Queries use SQLAlchemy ORM; the only raw SQL is `SELECT 1` in the health check. No `eval`/`exec`/unsafe YAML/pickle usage was found in application code.
8. **Quality persistence and PDF reporting.** `/quality/analyses` is farmer-scoped, paginated, validates image type/size, records model/weights provenance, and serves a PDF report; `QualityHistoryPage` is genuinely wired to it.
9. **Responsive, role-aware navigation.** A single navigation model drives sidebar, drawer and bottom bar; route guards re-read the user profile and offer explicit access-denied and offline-retry states.
10. **Git hygiene.** Protected Phase 4 tag and accepted commit are intact; secrets, runtime DBs, media and archives are git-ignored; the audit left the working tree clean.

---

## 11. Identified limitations and risks

- **Scope limitation:** This is static source review plus safe local commands. No live OGD API key, no production deployment, no multi-user/concurrency load test and no browser-driven runtime walkthrough were performed. Items marked `[Potential risk]` need runtime confirmation.
- **Data limitation:** The local database contains no ingested market records in the reviewed state; behaviour with large ingested datasets was not measured.
- **Preservation constraint:** Fixing SEC-02/SEC-04 and PERF-05 would require test, migration or schema changes. Those are explicitly out of scope and need approval.
- **Dependency constraint:** No packages may be installed or upgraded; DEP-01 remediation must wait.
- **Demo-state risk:** Several pages intentionally contain demonstration data. Even when labelled, the simultaneous presence of official-looking certificates, escrow claims and operational alerts creates a misleading whole-page impression (DQ-05, FC-04, FC-06).
- **Trust-boundary risk:** Client-supplied values are accepted for quality-analysis provenance (SEC-11) and market "live" labelling (DQ-02), weakening the evidentiary chain that Phase 1 established.
- **Operational risk:** SQLite single-file persistence with no documented backup or WAL tuning (PERF-04, DEP-04) is acceptable for local use but not yet for multi-user production.

---

## 12. Prioritized improvement recommendations

**P0 — Trust and safety (do first)**
1. Remove or neutralise contradictory/fabricated settlement and procurement artefacts (DQ-05, FC-04, FC-06).
2. Require authentication and a request budget for vision inference (SEC-01); align upload limits before reading bodies (PERF-06).
3. Move settlement payment status/verification and transaction money fields behind buyer/system control, then update the corresponding accepted test only after approval (SEC-02, QA-02).
4. Fail startup without an explicit `SECRET_KEY` in production mode (SEC-06).

**P1 — Make accepted backend usable from the UI**
5. Build the real settlement list/detail/PDF flow (FC-03) and fix download refresh (INT-02).
6. Wire market alerts, time ranges, grade-wise estimates and ingestion history to existing endpoints; remove fabricated operational actions (FC-02, FC-05, INT-01).
7. Replace the static procurement desk with the real offers/contracts/deliveries components (FC-04).
8. Use real lots in both lot selectors and connect header notifications (FC-07, FC-08, INT-05).

**P2 — Data integrity and provenance**
9. Expose market quality flags and derive provenance badges from server data rather than hardcoded labels (DQ-01, DQ-02, DQ-03).
10. Stamp quality-analysis model metadata server-side and label client-supplied results honestly (SEC-11).

**P3 — Reliability, performance and deployment**
11. Optimize market queries (no leading-wildcard `ILIKE`, server-side aggregation/pagination) without changing KPI semantics (PERF-01, PERF-02).
12. Add frontend code splitting and a default API timeout; convert silent catches to visible error states (PERF-03, INT-03, INT-04).
13. Configure SQLite WAL/busy timeout or document a single-writer policy; make Alembic the schema authority (PERF-04, PERF-05).
14. Add login throttling, refresh-family revocation, env-driven CORS and disabled production docs (SEC-03, SEC-04, SEC-07).
15. Publish pinned dependencies, production deployment docs, backup/log-retention procedures, and fix the README/status copy (DEP-01–DEP-04, FC-09).

---

## Verification results (safe commands only)

| Check | Command | Result |
|---|---|---|
| Git state | `git branch --show-current`, `git rev-parse --short HEAD`, `git status --porcelain`, `git tag --list` | `phase5-development`, `e4c602b`, 0 modified files, tag `phase4-acceptance-checkpoint` present |
| Backend tests | `.venv/Scripts/python.exe -m pytest backend/tests -q --no-header -p no:cacheprovider` | **367 passed**, 1 deprecation warning, 133.68 s |
| Phase 4 acceptance subset | `pytest backend/tests/test_phase4_acceptance_audit.py --collect-only -q` | **22 tests collected** |
| Frontend tests | `npm test -- --run` | **8 files / 49 tests passed**, 13.20 s |
| TypeScript | `npx tsc --noEmit` | exit 0, no errors |
| Frontend production build | `npx vite build` | exit 0; 1670 modules; 773.89 kB JS chunk (>500 kB warning) |
| Backend compilation | `python -m compileall -q backend/app` | exit 0 |
| Migration status | `python -m alembic -c backend/alembic.ini current` (from `backend/`) | `0018_market_ingestion_enhancements (head)` — single head |
| Route inventory | `app.openapi()` dump to temp file | 149 paths / 161 operations, FastAPI 0.163.0 |
| Working tree after audit | `git status --porcelain` | 1 untracked file: `reports/ANVAYA_PHASE5_READ_ONLY_AUDIT.md`; no tracked file modified, no commit or tag created |

Notes: running Alembic from the repository root fails with "No 'script_location' key" because `alembic.ini` lives under `backend/`; the command above was run from `backend/` and succeeded. No destructive test, migration upgrade/downgrade, server start against production data, dependency install, or browser mutation was performed.

---

## Final summary

### Finding counts by severity
| Severity | Count |
|---|---:|
| Critical | 0 |
| High | 10 |
| Medium | 29 |
| Low | 9 |
| **Total** | **48** |

### Category counts
- **Incomplete features:** 9 finding-level items (FC-01–FC-08, FC-10); FC-01 alone covers **10 planned-module pages**; plus static/demo surfaces at `/settlements` and `/procurement`.
- **Integration issues:** 5 dedicated findings (INT-01–INT-05), with additional integration gaps cross-referenced in FC-02, FC-03, FC-05, FC-07 and FC-08.
- **Security concerns:** 11 findings (SEC-01–SEC-11): 4 High, 4 Medium, 3 Low.
- **Data-quality concerns:** 6 findings (DQ-01–DQ-06): 1 High, 5 Medium.
- **Performance/reliability findings:** 7 (PERF-01–PERF-07).
- **Testing/QA findings:** 4 (QA-01–QA-04).
- **Deployment-readiness findings:** 5 (DEP-01–DEP-05).

### Test and build results
Backend 367 passed; acceptance subset 22 collected; frontend 49 passed; TypeScript 0 errors; Vite build succeeded with a chunk-size warning; backend compileall succeeded; Alembic single head `0018_market_ingestion_enhancements`; Git tree clean.

### Top 10 recommended improvements (ranked)
1. Remove misleading settlement/procurement settlement and escrow claims (DQ-05, FC-04, FC-06).
2. Authenticate and budget vision inference (SEC-01).
3. Restrict settlement payment/verification and transaction money-field mutation (SEC-02).
4. Enforce production `SECRET_KEY` (SEC-06).
5. Wire real settlement list/detail/PDF into the UI and fix download token refresh (FC-03, INT-02).
6. Wire market alerts, time ranges and grade-wise estimates to existing endpoints (FC-02, FC-05, INT-01).
7. Use real lots and real notifications in the header (FC-07, FC-08, INT-05).
8. Expose market quality flags and derive provenance labels from server data (DQ-01, DQ-02).
9. Stamp quality-analysis model metadata server-side (SEC-11).
10. Add login throttling, refresh-family revocation, env-driven CORS and code splitting (SEC-03, SEC-04, SEC-07, PERF-03).

### Features that must not be modified
- Phase 1 provenance definitions, thresholds, status vocabulary and existing provenance records.
- Phase 2 market ingestion/KPI logic, source validation and stored market data.
- AI model weights (`backend/app/models/weights/*`), training pipelines, and the tomato grading/detection logic embodied in them.
- The accepted Stitch UI design language and component styling.
- Database schemas, Alembic migrations and existing tests (any change requires explicit approval).
- Dependencies and lockfiles (no install/upgrade in this phase).
- Protected tag `phase4-acceptance-checkpoint` and commit `e4c602b`; no commits or tags during the audit.

### Suggested Phase 5 implementation roadmap (sequential, approval-gated)
1. **Governance gate:** review and approve this audit; decide explicitly on SEC-02 and SEC-04 because they alter accepted behaviour/tests.
2. **Truth-in-UI sprint:** FC-04, FC-05 (remove fake actions), FC-06, DQ-05, DQ-06, FC-09.
3. **Integration sprint 1:** FC-03 + INT-02, then FC-07, FC-08/INT-05, DQ-01–DQ-03.
4. **Integration sprint 2:** FC-02, INT-01 alerts/ingestion history, FC-01 pages that have backend support (admin buyer approval, audit viewer, ingestion runs), with the rest kept explicitly labelled as planned.
5. **Security hardening:** SEC-01, SEC-03, SEC-04, SEC-05, SEC-06, SEC-07, SEC-09, SEC-10, SEC-11.
6. **Reliability/performance:** PERF-01–PERF-07, INT-03, INT-04, QA-01–QA-03.
7. **Deployment readiness:** DEP-01–DEP-05, then a full re-run of backend, acceptance and frontend suites, TypeScript, build and migration checks before Phase 5 acceptance.

**No implementation has been started. Explicit approval of the findings and roadmap is required before any application code is changed.**
