# PHASE C TEST RESULTS — B2C DIRECT SELLING

**Project:** ANVAYA NOVA
**Date:** 2026-11-18
**Verdict:** Backend and frontend suites pass; build succeeds; live API verified. Visual acceptance
is manual because browser automation is unavailable in this sandbox.

---

## 1. Backend

Command:

```
.venv\Scripts\python.exe -m pytest backend/tests/test_b2c.py -q
```

Result:

```
49 passed, 1 warning in 17.23s
```

Full regression suite:

```
.venv\Scripts\python.exe -m pytest backend/tests -q
261 passed, 1 warning in 81.96s
```

Baseline before Phase C was 212 tests. All 212 still pass; 49 new tests were added. No test was
removed, skipped or weakened.

### 1.1 Coverage in `backend/tests/test_b2c.py`

Reference prices and permissions:
1. Channels are public, exactly five, no currency claims.
2. Public reference list is empty and carries the explanatory note.
3. Admin creates a reference; provenance is `VERIFIED_REFERENCE`.
4. Farmer cannot create a reference (403).
5. Buyer cannot create a reference (403).
6. Missing `source_name` rejected (422).
7. Missing `observed_on` rejected (422).
8. Future observation date rejected (422).
9. Zero and negative price rejected (422).
10. Unknown crop rejected (400) with a clear message.
11. Unknown channel rejected (422).
12. List filters by crop, grade (case-normalised) and channel; empty filter returns the note.
13. Deactivated reference disappears from the public list.
14. Deactivating an unknown reference returns 404.
15. Unauthenticated creation rejected (401/403).

Plans:
16. Farmer creates a plan with zeroed defaults.
17. Partial update is idempotent and preserves earlier inputs.
18. Absent plan returns `null` rather than a fabricated object.
19. Plan is isolated between farmers: other farmer gets 404 on read, write and estimate.
20. Buyer gets 403 on catalogue and plans.
21. Eleven parametrised invalid-number cases rejected (negative costs, wastage 100/-1,
    commission 100/-1, zero quantity, zero price).
22. Reference for another crop rejected (400).
23. Inactive reference rejected (400).
24. Manual price plus reference rejected (400).
25. Switching from manual price to reference by sending an explicit null succeeds.

Estimates:
26. Exact arithmetic: 100 kg, 10% wastage, ₹40/kg, ₹2/kg packaging, ₹180 fixed, 5% commission
    → sellable 90, gross 3600, expenses 540, net 3060, net/kg 34, break-even 4.21.
27. Quantity defaults to the listing quantity.
28. Estimate without a saved plan works from overrides.
29. Missing price rejected (400) with the "No retail price supplied" message.
30. 99.9% wastage still yields a positive sellable quantity (0.1 kg).
31. Verified reference is used, cited and echoed with source and date.
32. Farmer-entered price is labelled `USER_ENTERED` and not cited.
33. A loss is returned as a negative number and called out in the assumptions.
34. Response carries `provenance = ESTIMATE`, a disclaimer and at least six assumptions.
35. Commission reduces net return by exactly the commission amount.

Catalogue:
36. Catalogue lists only the caller's listings; another farmer's listing is absent.
37. Entry returns applicable references and the saved plan.
38. Entry notes the absence of references honestly.
39. Another farmer's / unknown listing id returns 404.

(The 49 total includes the parametrised cases counted individually.)

---

## 2. Frontend

```
npx tsc --noEmit        -> clean (no output)
npx vitest run          -> 7 files passed, 46 tests passed in 7.58s
npm run build           -> built in 8.25s
```

Baseline before Phase C was 32 frontend tests. 14 were added in `src/test/b2cApi.test.ts`; none
were removed or weakened.

### 2.1 Coverage in `src/test/b2cApi.test.ts`

1. Channel labels, including unknown-value fallback.
2. Price provenance labels (`Verified reference`, `Your own input`).
3. Money, weight and percentage formatting, including null handling.
4. Reference citation line (source · place · observation date).
5. Verified-reference detection and crop-applicability rule.
6. Loss rendering ("Loss of …") and tone selection.
7. `getChannels` hits `/b2c/channels` with the bearer token.
8. `listReferencePrices` builds crop/grade/channel query parameters.
9. `createReferencePrice` is a POST with an admin token and the exact body.
10. `deactivateReferencePrice` posts to the nested deactivate path.
11. `getCatalogue` returns the honest note.
12. `getPlan` returns `null` when no plan exists.
13. `savePlan` is a PUT to `/plans/{id}` with the expected payload.
14. `estimatePlan` is a POST with overrides; server 400 messages surface to the caller.

Note: the build emits the pre-existing "chunks larger than 500 kB" advisory. It is unchanged by
Phase C and does not fail the build.

---

## 3. Live API verification

Against `http://127.0.0.1:8000` with the seeded demo accounts:

| Check | Result |
| --- | --- |
| `GET /api/v1/b2c/channels` | 200, 5 channels |
| `GET /api/v1/b2c/catalogue` (farmer) | 200, 1 lot, 0 references, no plan |
| `POST /api/v1/b2c/plans/1/estimate` (overrides) | 200, correct arithmetic, `ESTIMATE`, `USER_ENTERED` |
| `POST /api/v1/b2c/reference-prices` (farmer) | 403 |
| `GET /api/v1/b2c/catalogue` (buyer) | 403 |
| `GET /api/v1/b2c/reference-prices` | 200, total 0 + explanatory note |
| Database after smoke test | `retail_price_references` 0, `b2c_selling_plans` 0 |

---

## 4. Manual browser acceptance checklist

Browser automation is not available in this environment, so please verify in the running app at
`http://localhost:3000` as `farmer@anvaya.local` / `AnvayaDemo#2026`:

1. Sign in as the farmer. The sidebar shows **Sell direct** under "Sell my produce", and it opens
   `/b2c-selling` without disturbing any other menu entry.
2. The page header shows "Sell direct" and an "All figures are estimates" badge.
3. The lot selector lists the farmer's tomato lot; the three summary tiles show quantity,
   freshness and asking price.
4. The retail price section shows the warning that no verified reference exists, and the manual
   price field is enabled.
5. Clicking **Save inputs and calculate estimate** with no price shows the inline "Cannot
   calculate yet" notice and no estimate.
6. Enter `5` kg, price `40`, wastage `10`, packaging cost `2`, transport `50`, marketing `20`,
   labour `10`, commission `5`, then calculate.
7. The breakdown shows gross ₹180, expenses ₹98, net ₹82, net/kg ₹18.22, break-even ₹20.82/kg,
   with an `ESTIMATE` badge, the price-source card and the assumptions list.
8. Set transport to `500` and recalculate: net becomes a "Loss of …" in red, and an assumption
   sentence mentions the loss.
9. Reload the page: the saved inputs reappear and no stale result is displayed until you
   calculate again.
10. Check the page at mobile width: cards stack, controls remain usable, and the new nav item is
    reachable from the drawer.
11. As `buyer@anvaya.local`, navigate to `/b2c-selling` directly: access is denied by the route
    guard.

---

## 5. Test-integrity statement

- No existing backend or frontend test was modified to accommodate Phase C.
- No assertions were loosened; the parametrised validation cases assert the specific HTTP status.
- Every fixed defect in this phase has a regression test (permission scoping, mutually exclusive
  price sources, lost-return display, honest empty states).
