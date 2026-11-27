# PHASE B — B2B INDUSTRY DISCOVERY AND MATCHING: IMPLEMENTATION REPORT

**Project:** ANVAYA NOVA
**Status:** Implemented, tested and running locally. Awaiting user acceptance.
**Date:** 2026-11-18

---

## 1. Scope delivered

| Requirement | Status | Where |
| --- | --- | --- |
| Industry directory (filter by crop, category, state, district, name, verification) | Done | `GET /api/v1/industries` |
| Industry profile pages (deep-linkable URL) | Done | `/industry-connect/:industryId` |
| Industry procurement requirements | Done | requirement endpoints |
| Matching with per-criterion explanations | Done | `POST /api/v1/industries/match` |
| Farmer workflow (match a saved listing) | Done | Discover tab |
| Industry workflow (edit profile, publish requirements) | Done | My industry tab |
| Admin verification workflow | Done | Verification queue tab |
| Procurement integration | Reused, unchanged | existing `/procurement` module |
| Demonstration records never verified | Enforced server-side | `IndustryService.verify` |

No existing UI layout, navigation, responsive behaviour or AI model was modified. The only
frontend replacements were the placeholder `IndustryConnectPage` (removed from
`src/pages/planned/index.tsx`) and its route import.

---

## 2. Files created

### Backend

| File | Purpose |
| --- | --- |
| `backend/alembic/versions/0013_industry_discovery.py` | Adds 9 nullable industry detail columns |
| `backend/alembic/versions/0014_industry_requirement_location.py` | Adds 4 nullable requirement location columns |
| `backend/app/schemas/industries.py` | API contracts for industry, requirement, match, contact |
| `backend/app/services/industries_service.py` | Directory, requirements, matching, contact masking |
| `backend/app/routes/industries.py` | 13 industry endpoints |
| `backend/tests/test_industries.py` | 43 Phase B tests |

### Frontend

| File | Purpose |
| --- | --- |
| `src/lib/industries.ts` | Types + pure presentation/formatting helpers |
| `src/services/industriesApi.ts` | Typed API client wrappers |
| `src/pages/IndustryConnectPage.tsx` | Three-tab workspace (Discover / My industry / Verification queue) |
| `src/pages/IndustryProfilePage.tsx` | Deep-linked public industry profile |
| `src/test/industryApi.test.ts` | 11 frontend tests |

### Documentation

`PHASE_B_GAP_ANALYSIS.md`, `PHASE_B_IMPLEMENTATION_REPORT.md`,
`PHASE_B_MATCHING_LOGIC.md`, `PHASE_B_DATA_VERIFICATION_REPORT.md`,
`PHASE_B_TEST_RESULTS.md`.

---

## 3. Files modified

| File | Change |
| --- | --- |
| `backend/app/database/domain/identity.py` | Additive columns on `Industry` and `IndustryRequirement` models |
| `backend/app/main.py` | Import + register the industries router |
| `src/app/AppRouter.tsx` | Import real pages; add `/industry-connect/:industryId` route |
| `src/app/paths.ts` | Add `ROUTES.industryProfile(id)` |
| `src/pages/planned/index.tsx` | Remove placeholder `IndustryConnectPage` and unused `Handshake` import |

No table was dropped, no row deleted, no test removed or weakened.

---

## 4. Database changes

Both migrations are **additive and nullable**, so pre-existing rows remain valid.

### `0013_industry_discovery` → `industries`

| Column | Type | Null |
| --- | --- | --- |
| `description` | Text | yes |
| `city` | String(120) | yes |
| `contact_person` | String(120) | yes |
| `contact_phone` | String(32) | yes |
| `contact_email` | String(120) | yes |
| `website` | String(255) | yes |
| `acceptable_defects` | String(64) | yes |
| `processing_purpose` | String(255) | yes |
| `pickup_available` | Boolean | yes |

### `0014_industry_requirement_location` → `industry_requirements`

| Column | Type | Null |
| --- | --- | --- |
| `preferred_state` | String(64) | yes |
| `preferred_district` | String(64) | yes |
| `max_distance_km` | Float | yes |
| `processing_purpose` | String(255) | yes |

Current Alembic head: `0014_industry_requirement_location`. Verified with
`.venv\Scripts\python.exe -m alembic current`.

---

## 5. API surface

All endpoints are under `/api/v1/industries`.

| Method | Path | Auth | Purpose |
| --- | --- | --- | --- |
| GET | `` | Public | Directory with filters + pagination |
| GET | `/{industry_id}` | Public | Industry profile with active requirements |
| GET | `/{industry_id}/contact` | Public | Contact details (withheld unless verified) |
| GET | `/{industry_id}/requirements` | Public | Active requirements |
| POST | `/match` | Farmer | Match declared lot fields |
| POST | `/match/listing/{listing_code}` | Farmer | Match one of the farmer's own listings |
| GET | `/mine/list` | Approved buyer | Facilities owned by the caller |
| POST | `` | Approved buyer | Register an additional facility |
| PATCH | `/{industry_id}` | Approved buyer (owner) | Edit profile / verification-relevant fields |
| POST | `/{industry_id}/deactivate` | Approved buyer (owner) | Deactivate own facility |
| POST | `/{industry_id}/requirements` | Approved buyer (owner) | Publish a requirement (verified only) |
| GET | `/requirements/{requirement_id}` | Public | Single requirement |
| PATCH | `/requirements/{requirement_id}` | Approved buyer (owner) | Edit requirement |
| POST | `/requirements/{requirement_id}/deactivate` | Approved buyer (owner) | Retire requirement |
| GET | `/admin/pending` | Admin | Verification queue |
| POST | `/{industry_id}/verify?approved=` | Admin | Approve or reject |
| POST | `/{industry_id}/admin-deactivate` | Admin | Deactivate on moderation grounds |

Route ordering: literal paths (`/match`, `/mine/list`, `/admin/pending`,
`/requirements/...`) are declared before `/{industry_id}` so they always win.

---

## 6. Permissions

| Action | Rule | Test |
| --- | --- | --- |
| Register facility | Role `buyer` **and** `BuyerProfile.is_approved` | `test_farmer_cannot_register_industry`, `test_unauthenticated_cannot_register_industry` |
| Edit facility | Must own the `BuyerProfile` (otherwise 404, not 403, to avoid leaking ids) | `test_cross_buyer_requirement_isolation` |
| Publish requirement | Owner **and** industry `verified` | `test_unverified_industry_cannot_publish_requirement` |
| Verify / reject / deactivate | Role `admin` only | `test_buyer_cannot_verify_own_industry` |
| Match | Role `farmer` with a farmer profile | `test_match_requires_farmer_role` |
| Match another farmer's listing | 404 | `test_match_listing_of_another_farmer_is_blocked` |
| Verify a demonstration record | 400 | `test_demonstration_record_cannot_be_verified` |

Contact masking: `contact_person/phone/email/website` are returned only when the industry is
`verified`. Pending records return a note explaining the withholding.

---

## 7. Transparency / anti-fabrication controls

- The directory returns **only rows that exist in the database**. There is no fallback sample
  data and no generated industry.
- Every demonstration row is flagged twice: `is_demonstration = true` and a visible
  "Demonstration record — not a real facility" chip.
- Match results carry a `disclaimer`, a `source` string and `verification` / `data_origin`
  provenance values.
- Match score is described as a heuristic criterion ratio, never a probability.

---

## 8. Verification performed

| Check | Result |
| --- | --- |
| `npx tsc --noEmit` | clean |
| `npx vitest run` | 6 files, 32 tests passed (11 new) |
| `npm run build` | success (9.36 s) |
| `pytest backend/tests` | 212 passed, 0 failed (43 new) |
| Alembic head | `0014_industry_requirement_location` |
| Live directory | `GET /api/v1/industries` → `total = 1` (the `[DEMO]` row) |
| Live admin queue | `GET /industries/admin/pending` → 1 record |
| Live contact masking | `GET /industries/1/contact` → withheld note |
| Live farmer match | `POST /industries/match` → `0` results (correct: no verified requirement exists) |

---

## 9. Known limitations (honest)

1. **The directory is nearly empty in production data.** Only the demonstration record exists.
   Real content appears once a real buyer registers and an admin verifies the facility — that is
   by design, not a bug.
2. **No distance matching from farmer profiles.** Farmer profiles have no coordinates, so
   distance is evaluated only when the match request supplies `latitude`/`longitude`. When absent
   the criterion is reported as *missing information* (`partial`), never as a pass.
3. **Requirement-level coordinates do not exist.** Distance uses the industry's coordinates plus
   the request's coordinates; there is no per-requirement pin.
4. **No document upload.** Verification is an administrative judgement on the declared data; no
   GST/licence document is attached in this phase.
5. **No in-app enquiry thread.** Contact details (verified facilities only) plus the existing
   procurement workflow are the connection path; a dedicated messaging thread is out of scope.
6. **Browser E2E not automated.** The sandbox cannot reach `localhost:3000`, so the UI was
   verified by type-check, unit tests, production build and direct API calls. Manual browser
   confirmation is requested below.

---

## 10. Manual acceptance checklist

Open `http://localhost:3000/industry-connect`:

1. Discover tab loads and shows the `[DEMO]` record with a demonstration chip.
2. Filters (search / crop / category / state / district / verified-only) change the list.
3. "View profile" navigates to `/industry-connect/1` and the back link returns.
4. As `farmer@anvaya.local`, the "Match one of your listings" card is visible and running a match
   returns an honest empty state when no verified requirement exists.
5. As `buyer@anvaya.local`, "My industry" shows the owned facility, the edit form saves, and
   "Add requirement" is disabled while the facility is pending.
6. As `admin@anvaya.local`, the "Verification queue" tab lists pending records and
   Approve / Reject / Deactivate work.

Demo credentials: `admin@anvaya.local` / `farmer@anvaya.local` / `buyer@anvaya.local`,
password `AnvayaDemo#2026`.
