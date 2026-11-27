# PHASE B — TEST RESULTS

**Project:** ANVAYA NOVA
**Date:** 2026-11-18
**Environment:** Windows, Python venv `.venv`, Node/Vite, SQLite

---

## 1. Summary

| Suite | Command | Result |
| --- | --- | --- |
| Backend — full regression | `pytest backend/tests -q` | **212 passed**, 0 failed, 1 warning (122.6 s) |
| Backend — Phase B only | `pytest backend/tests/test_industries.py -q` | **43 passed** |
| Frontend — type check | `npx tsc --noEmit` | **clean** |
| Frontend — unit tests | `npx vitest run` | **32 passed** in 6 files (11 new) |
| Frontend — production build | `npm run build` | **success**, 9.36 s |

Before Phase B the backend suite was 169 tests. Phase B adds 43 and leaves all 169 passing, so
212 is accounted for: 169 + 43 = 212. No existing test was removed, skipped or weakened.

---

## 2. Backend test coverage — `backend/tests/test_industries.py` (43 tests)

### Registration, directory, verification (12)

| Test | What it protects |
| --- | --- |
| `test_buyer_registration_creates_pending_industry` | Registration creates exactly one pending `user_registered` industry; unapproved buyers cannot manage it |
| `test_industry_directory_lists_active_records` | Public directory returns active records with pagination |
| `test_directory_pagination_and_search` | `search` + `page_size` narrow results |
| `test_farmer_cannot_register_industry` | Farmers get 403 on `POST /industries` |
| `test_unauthenticated_cannot_register_industry` | Anonymous callers get 401 |
| `test_invalid_category_rejected` | Unknown category → 400 with a category message |
| `test_admin_can_verify_industry_and_audit_is_written` | Verification succeeds **and** an `industry_verified` audit row exists |
| `test_admin_can_reject_industry` | Rejection sets `rejected` |
| `test_buyer_cannot_verify_own_industry` | Buyers cannot self-verify (403) |
| `test_demonstration_record_cannot_be_verified` | Demonstration rows → 400 |
| `test_pending_queue_lists_only_pending` | Queue contains only pending; a verified row leaves the queue |
| `test_contact_withheld_until_verified` | Contact hidden before verification, exposed after |

### Requirements (8)

| Test | What it protects |
| --- | --- |
| `test_unverified_industry_cannot_publish_requirement` | Pending facility cannot publish (400) |
| `test_requirement_create_and_update` | Create returns stored values; PATCH updates price and quantity |
| `test_requirement_unknown_crop_rejected` | Unknown `crop_id` → 400 |
| `test_requirement_invalid_quantity_range_rejected` | `max < min` → 400 |
| `test_requirement_invalid_date_rejected` | Non-ISO date → 400 with an ISO message |
| `test_expired_requirement_is_not_current` | Past window → `is_currently_valid = false` |
| `test_deactivated_requirement_leaves_public_listing` | Deactivation hides it from the public list |
| `test_cross_buyer_requirement_isolation` | Another buyer cannot PATCH a requirement or facility (404) |

### Matching (16)

| Test | What it protects |
| --- | --- |
| `test_match_full_compatibility` | All criteria pass → `matched`, score 100, disclaimer present |
| `test_match_wrong_crop_returns_nothing` | Different crop yields no row |
| `test_match_grade_incompatible` | Grade rejection → `not_matched` + reason |
| `test_match_freshness_incompatible` | Freshness rejection → `not_matched` |
| `test_match_quantity_out_of_range` | Quantity rejection → `not_matched` |
| `test_match_missing_grade_is_partial_not_success` | Missing fields → `partial`, never `matched` **and** never `not_matched` |
| `test_match_missing_coordinates_reported` | Absent coordinates → `farmer_coordinates` in missing info, `partial` |
| `test_match_distance_limit_enforced` | ~1,220 km vs 100 km limit → `not_matched` |
| `test_match_price_incompatible` | Asking above offer → `not_matched` **(regression test for the status bug)** |
| `test_match_location_mismatch` | District mismatch → `location` in unmatched |
| `test_unverified_industries_are_not_matched` | Pending facility cannot publish, so no match rows |
| `test_match_requires_farmer_role` | Buyer calling `/match` → 403 |
| `test_match_from_saved_listing` | Listing code fills crop/quantity/grade and matches |
| `test_match_listing_of_another_farmer_is_blocked` | Other farmer's listing → 404 |
| `test_match_requires_crop_or_listing` | Empty body → 400 |
| `test_procurement_still_works_for_matched_crop` | A matched lot can still go through the existing procurement request endpoint |

### Directory filters and persistence (7)

| Test | What it protects |
| --- | --- |
| `test_directory_crop_filter` | Crop filter includes/excludes correctly |
| `test_directory_state_and_category_filter` | State + category combination |
| `test_verified_only_filter` | Pending facilities excluded from `verified_only` |
| `test_deactivated_industry_hidden_from_directory` | Deactivated facility disappears |
| `test_profile_endpoint_returns_requirements` | Profile includes active requirements |
| `test_missing_industry_returns_404` | Unknown id → 404 |
| `test_industry_persists_in_database` | Row is really committed, not only returned |

> The last test sits under the procurement section in the file but is counted here.

---

## 3. Defect found and fixed during testing

**Defect:** non-hard criteria failures were reported as `matched`.

- **Cause:** status used a hard-coded subset (`crop`, `variety`, `grade`, `quantity`) to decide
  rejection, so a price/freshness/distance failure could produce `matched`.
- **Symptom:** `test_match_price_incompatible` failed with `'matched' == 'not_matched'`.
- **Fix:** track an explicit `failed` list in `MatchingService.evaluate`; any entry makes the
  status `not_matched`.
- **Regression test:** `test_match_price_incompatible` (and the freshness/distance variants)
  now guard it permanently.

A second issue was a **test isolation** problem, not a product bug: the session-scoped database
meant `len(results) == 1` failed once earlier tests had created industries. Fixed by scoping
assertions to the industry under test (`_match_for` helper). No production behaviour changed.

---

## 4. Frontend tests — `src/test/industryApi.test.ts` (11 tests)

| Test | What it protects |
| --- | --- |
| labels categories and verification states | `categoryLabel`, `verificationLabel`, `verificationTone` |
| labels match outcomes and orders the strongest first | `matchStatusLabel`, `matchStatusTone`, `sortMatches` |
| formats prices, quantities, distances and validity honestly | `formatPricePerKg`, `formatQuantityRange`, `formatDistance`, `formatValidity` — including "Not published" |
| parses grade lists and gates requirement publishing on verification | `gradeList`, `isVerified`, `canPublishRequirement` |
| only treats active and currently-valid requirements as live | `requirementIsLive` |
| lists the public directory with filters and bearer auth | Query string + `Authorization` header |
| fetches contact details and hides them for pending industries server-side | Withheld note surfaces |
| runs a match for a saved listing | POST to `/industries/match/listing/{code}` |
| verifies an industry as an administrator | `verify?approved=true` URL |
| surfaces backend validation errors instead of swallowing them | Error text reaches the UI |
| loads the pending verification queue for admins | `/industries/admin/pending` |

Full frontend suite: **6 files, 32 tests, all passing**. The 21 pre-existing tests are unchanged.

---

## 5. Static analysis and build

| Check | Outcome |
| --- | --- |
| `npx tsc --noEmit` | No output → no type errors |
| `npm run build` | Vite build succeeded; only the pre-existing chunk-size advisory |
| Python import of the app | Router registers 13 industry paths (checked via OpenAPI) |

---

## 6. Live API smoke test

Run against the restarted server (`127.0.0.1:8000`, no `--reload`):

| Call | Result |
| --- | --- |
| `GET /api/v1/health` | 200 `healthy` |
| `GET /api/v1/industries` | 200, `total = 1`, `[DEMO] Sample Tomato Processing Unit`, pending/demonstration |
| `GET /api/v1/industries/admin/pending` (admin) | 200, 1 record |
| `GET /api/v1/industries/1/contact` | 200, contact null, note explains withholding |
| `POST /api/v1/industries/match` (farmer) | 200, `[]` |

---

## 7. What is *not* covered by automated tests

| Gap | Reason | Mitigation |
| --- | --- | --- |
| Browser click-through of the three tabs | Sandbox cannot reach `localhost:3000` | Manual checklist in `PHASE_B_IMPLEMENTATION_REPORT.md` §10 |
| Real buyer registration → admin approval → verification → requirement → match, end to end in the browser | Same | Same checklist; each step is covered at API level |
| Visual regression / responsive layout | No visual test harness in this repo | Layout reuses existing `SectionCard`, `Field`, `Tabs` components |
| Distance accuracy against real road distance | Haversine is straight-line by design | Documented in `PHASE_B_MATCHING_LOGIC.md` §4 |
| Concurrency (two admins verifying the same row) | Single-user demo scope | Last write wins; audited |

---

## 8. Reproduction

```powershell
cd "C:\Users\Dell\New project folder"

# Backend
& ".venv\Scripts\python.exe" -m pytest backend/tests/test_industries.py -q
& ".venv\Scripts\python.exe" -m pytest backend/tests -q

# Frontend
npx tsc --noEmit
npx vitest run
npm run build
```
