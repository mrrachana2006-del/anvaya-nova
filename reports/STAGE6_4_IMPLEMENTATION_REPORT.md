# Stage 6.4 — Intelligent Industry Matching

Implementation report for the fourth increment of **Stage 6 — Real-World Agricultural Connectivity**.

- **Status:** TESTED
- **Scope:** a weighted, explainable matching engine over the existing Stage 6.3 farmer listings and Stage 6.2 procurement requirements, in both directions, with strict eligibility, capacity, quantity/unit, quality, distance, price, lifecycle, RBAC and privacy rules.
- **Out of scope (later stages):** enquiries and buyer responses (6.5), negotiation, acceptance/rejection, agreements and procurement tracking (6.6), payments, delivery scheduling, notification infrastructure and pilot claims (6.7–6.8). No new external AI service and no AI-generated procurement data were added.

The existing deterministic `MatchingService`, `MatchRequest`/`MatchResult` contracts, matching routes and frontend matching surface were **extended in place**. No duplicate matching engine or parallel opportunity path was introduced.

**No Stage 6.4 migration was added.** Matching is computed from the existing tables on every read, so persistence was not required.

---

## 1. Architecture

| Layer | Change |
| --- | --- |
| `backend/app/services/industries_service.py` | `MatchingService` rewritten in place as a weighted, explainable evaluator; reverse `match_requirement_listings` added; unit/price helpers reused from `listings_service`. |
| `backend/app/schemas/industries.py` | `MatchWeights`, `MatchScoreFactor`, extended `MatchRequest`/`MatchResult`, new `ListingMatchResult` and `RequirementMatchListResponse`. |
| `backend/app/routes/industries.py` | Existing `POST /industries/match` and `POST /industries/match/listing/{listing_code}` preserved; new `GET /industries/requirements/{requirement_id}/matches`. |
| `src/lib/industries.ts` | Extended types and pure filter/sort/presentation helpers. |
| `src/services/industriesApi.ts` | `matchRequirement()` client call. |
| `src/pages/IndustryConnectPage.tsx` | Farmer filters/sort and explanation detail; industry requirement → matching-listings modal with filters, sorting, explanations and empty/error states. |

No new route prefix or duplicate service was created.

---

## 2. Eligibility (hard gates)

A match is **eligible** only when all of these hold:

1. The procurement requirement is `published`, `is_active`, and inside its validity window.
2. The industry is `verified`, active, and **not** a demonstration record.
3. The commodity IDs are identical (`requirement.crop_id == listing/crop_id`).

Any explicit requirement incompatibility (grade, freshness, defects, quantity band, capacity, location, distance, price) produces `match_status = "not_matched"` but does not by itself turn an otherwise live procurement opportunity into an ineligible one. Missing data produces `"partial"` and is never treated as a pass.

Excluded on every read:

- draft, withdrawn, sold, expired or out-of-window farmer listings;
- draft, paused, closed, expired or out-of-window requirements;
- unverified, suspended, rejected, inactive or demonstration industries;
- wrong-commodity requirements and listings.

Status is revalidated on **every** call: `RequirementService.expire_due()` and the listing expiry pass run before matching, so a stale cached opportunity is never served.

---

## 3. Weighted, explainable score

Default weights (configurable per request through `MatchWeights`):

| Factor | Default weight |
| --- | --- |
| Commodity compatibility | 0.30 |
| Quality compatibility | 0.20 |
| Quantity compatibility | 0.15 |
| Location compatibility | 0.12 |
| Distance | 0.08 |
| Price compatibility | 0.10 |
| Procurement availability | 0.05 |

Rules:

- Weights are normalised over factors that could actually be evaluated; `not_applicable` factors do not dilute or reward the score.
- A zero weight removes a factor from the score but **not** from the explanation.
- At least one weight must be greater than zero; an all-zero payload is rejected with HTTP 422.
- Every result exposes `score_breakdown` with factor label, weight, status (`matched` / `unmet` / `missing` / `not_applicable`), contribution and detail.
- `match_score` is a weighted rule-based comparison on a 0–100 scale. It is never described as an AI accuracy percentage and never as a guarantee, reservation or offer.
- The final explanation lists satisfied factors, unmet factors and missing information in plain language.

---

## 4. Factor rules

### 4.1 Commodity

Matching uses registered crop IDs only. A different registered commodity is incompatible and is excluded from the candidate set; no fuzzy name or free-text matching is used.

### 4.2 Quantity and capacity

- Listing quantities are normalised to kilograms with explicit factors: `1 kg`, `100 kg/quintal`, `1000 kg/tonne`. `ton` is accepted as an alias for `tonne`; no other unit is guessed.
- The lot quantity is compared with `min_quantity_kg`, `max_quantity_kg` and the remaining procurement capacity.
- `total_quantity_kg` is the current capacity ceiling; no committed-quantity ledger exists in this scope, so no allocation is invented.
- A lot above the capacity ceiling is unmet, even when it is inside the listed quantity band.
- Results report `quantity_kg`, the required band and `remaining_capacity_kg`.

### 4.3 Quality

- Required grades are compared against the listing/request grade.
- Minimum freshness is compared against the declared freshness score.
- Industry defect tolerance (for example `<=10%`) is compared with declared defects when present.
- Missing grade, freshness or defects are reported in `missing_information`; the outcome is `partial`, never a silent pass.
- Quality provenance is explicit: `quality_source` distinguishes `farmer_declared`, `manual_declared` and `ai_assisted`; `quality_certified` is always `false` for AI-assisted farmer assessments.
- The result disclaimer states that AI-assisted grades are not an independent laboratory certificate or food-safety verification.

### 4.4 Location and distance

- Preferred state/district are compared only when published.
- Distance is computed with the haversine formula **only** when both the industry and the lot have real coordinates.
- If either side lacks coordinates, `distance_km` is `null`, the reason is stated, and a distance limit is reported as unverifiable (`missing`) rather than failed or invented.
- Farmer listings do not store latitude/longitude, so an industry-side listing match honestly reports distance as unavailable unless future data supplies coordinates. No placeholder coordinates are generated.

### 4.5 Price

- Prices are normalised to INR per kilogram with explicit factors: `INR_per_kg`, `INR_per_quintal` (÷100) and `INR_per_tonne` (÷1000).
- The asking price is compared with the offered price or published price band after normalisation.
- `price_type = indicative` is labelled as indicative and explicitly not a confirmed buying offer; `confirmed` is still not described as a purchase contract.
- Missing industry price or missing lot price is reported as unknown, not as a match.

### 4.6 Procurement availability

- Published processing purpose and pickup availability are used only when present.
- Missing processing purpose or pickup availability is reported as missing information.

---

## 5. Both matching directions

### 5.1 Farmer listing → industries

- `POST /api/v1/industries/match` (manual/lot payload) and `POST /api/v1/industries/match/listing/{listing_code}` (saved listing) remain compatible.
- Saved-listing matching refuses draft, withdrawn, sold and expired listings with HTTP 400 instead of advertising them as current.
- Optional `sort_by=score|distance`, `eligible_only`, `min_score` and `weights` are supported on the request contract.
- The farmer UI adds eligibility/minimum-score filters, score/distance sorting, and an expanded explanation with factor breakdown, quantity/capacity, distance, price, required quality and provenance.

### 5.2 Industry requirement → farmer listings

- New `GET /api/v1/industries/requirements/{requirement_id}/matches`.
- Owner buyer or administrator only; an unapproved buyer receives HTTP 403 before ownership lookup, and a different buyer or a farmer receives HTTP 404 without leaking existence.
- Query filters: `state`, `district`, `min_quantity_kg`, `grade`, `eligible_only`, `min_score`; sorting: `sort_by=score|distance`.
- Only currently published, unexpired, positive-quantity listings for the requirement's commodity are considered.
- The industry UI opens a modal from a live requirement, with filters, sorting, listing score, quantity, location, price, quality, explanation, factor breakdown and empty/error states.

### 5.3 Privacy

`ListingMatchResult` is an industry-facing projection. It deliberately omits farmer ID, farmer code/name, phone, e-mail and exact coordinates; it exposes only the published lot, region, price and quality provenance. Farmer-side results expose industry contact details only for verified industries, consistent with the Stage 6.1 rule.

---

## 6. API additions

```http
GET /api/v1/industries/requirements/{requirement_id}/matches
    ?state=Karnataka
    &district=Kolar
    &min_quantity_kg=100
    &grade=A
    &sort_by=score
    &eligible_only=true
    &min_score=50
```

Response (`RequirementMatchListResponse`):

```json
{
  "requirement_id": 11,
  "industry_id": 7,
  "total": 1,
  "eligible_total": 1,
  "sort_by": "score",
  "items": [
    {
      "listing_id": 21,
      "listing_code": "PL-...",
      "crop_id": "crop_tomato",
      "quantity_kg": 500,
      "asking_price_per_kg": 25,
      "quality_source": "ai_assisted",
      "quality_certified": false,
      "match_status": "matched",
      "match_score": 91.0,
      "eligible": true,
      "score_breakdown": [
        {"factor": "commodity", "label": "Commodity compatibility", "weight": 0.3,
         "status": "matched", "contribution": 0.3, "detail": "accepts crop_tomato"}
      ],
      "unmet_requirements": [],
      "missing_information": [],
      "explanation": "...weighted rule-based comparison, not an AI accuracy percentage...",
      "disclaimer": "..."
    }
  ]
}
```

`MatchResult` gains the same explainability fields plus the requirement-side quantity/capacity/price/quality detail.

---

## 7. Tests

### 7.1 Backend

New file `backend/tests/test_matching_stage64.py` — **34 passed**:

- commodity compatibility and wrong-crop exclusion;
- unverified/draft requirement exclusion;
- quantity below minimum, above maximum and above remaining capacity;
- reverse quantity conversion from quintals to kg;
- grade and freshness incompatibility;
- missing grade/freshness treated as `partial` with `missing_information`;
- AI-assisted quality labelled and not certified;
- indicative/confirmed price wording and per-quintal price normalisation;
- distance computed with coordinates, unavailable without lot/industry coordinates, and distance-limit rejection;
- paused, closed and expired requirements excluded;
- suspended industry excluded;
- withdrawn and expired listings excluded in both directions;
- farmer cannot match a withdrawn listing;
- score breakdown/explanation, configurable weights, unmet factors;
- reverse-match privacy (no farmer contact fields);
- owner/admin RBAC, anonymous 401, unapproved buyer 403;
- grade/quantity filters; score and distance sorting; farmer eligibility/min-score filters; all-zero weights rejected (422).

Regression and full-suite results:

- `backend/tests/test_industries.py` — **64 passed**.
- Full backend suite — **679 passed, 1 skipped**.
- Stage 6.1–6.3 listing, schema and industry suites are included in that run and remain green.

### 7.2 Frontend

- `npx tsc --noEmit` — clean.
- `src/test/industryApi.test.ts` + `src/test/industryConnectStage64.test.tsx` — **29 passed**.
- Full frontend suite — **19 files / 105 tests passed** with `vitest run --maxWorkers=1`.

Frontend coverage includes farmer score/explanation rendering, filter/sort helpers, honest empty state, industry requirement→listing modal, AI-assisted quality labelling, missing-information display and error state.

---

## 8. Known limits and honesty notes

- **Capacity is a ceiling, not a ledger.** `total_quantity_kg` is the only capacity signal; no committed/allocated quantity exists yet, so remaining capacity is reported as the published total.
- **Reverse distance is often unavailable.** Farmer listings do not publish coordinates; the service reports distance as unavailable rather than inventing a location.
- **Candidate evaluation is exact, not capped.** After SQL prefiltering, every surviving requirement is evaluated in Python so the weighted ranking is never replaced by an arbitrary candidate limit.
- **Weights are API-configurable, not user-editable.** The UI uses the documented defaults; custom weights are available to API clients and future UI work.
- No enquiries, acceptance/rejection, negotiation, agreement, payment, scheduling or delivery action was added.
- No demonstration procurement record is presented as a genuine opportunity.
- No mock or fabricated industry/requirement/listing data was introduced for matching.

---

## 9. File map

| File | Purpose |
| --- | --- |
| `backend/app/services/industries_service.py` | Weighted matching, eligibility, reverse matching, projections, sorting. |
| `backend/app/schemas/industries.py` | Match weights, factors, results and reverse-match response. |
| `backend/app/routes/industries.py` | New requirement→listings endpoint; existing match routes preserved. |
| `backend/tests/test_matching_stage64.py` | Stage 6.4 backend coverage. |
| `src/lib/industries.ts` | Types and pure filter/sort/presentation helpers. |
| `src/services/industriesApi.ts` | `matchRequirement()` client. |
| `src/pages/IndustryConnectPage.tsx` | Farmer and industry matching UI. |
| `src/test/industryApi.test.ts` | Helper/API coverage. |
| `src/test/industryConnectStage64.test.tsx` | Matching-view coverage. |
| `reports/STAGE6_IMPLEMENTATION_TRACKER.md` | Stage 6.4 marked TESTED. |

---

## 10. Git safety

- No staging, commit, push, branch switch, rebase or tag change was performed.
- All pre-existing uncommitted work and Stages 6.1–6.3 were preserved.
- The development database was not mutated by the test suite.
- Independent acceptance remains a separate step; this report marks the stage **TESTED**, not ACCEPTED.
