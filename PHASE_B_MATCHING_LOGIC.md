# PHASE B — MATCHING LOGIC (REFERENCE)

**Project:** ANVAYA NOVA
**Implementation:** `backend/app/services/industries_service.py` → `MatchingService`
**Date:** 2026-11-18

---

## 1. What matching is, and is not

Matching compares **a farmer's declared lot** against **procurement requirements published by
verified industries**. It is a deterministic rule comparison.

It is **not**:
- a price prediction,
- a recommendation engine,
- a probability of purchase,
- an offer, reservation or contract.

Every result carries this disclaimer:

> A match is an algorithmic comparison of published requirements against your declared produce.
> It is not an offer, reservation or confirmed purchase. Confirm terms directly or through the
> procurement workflow.

The `match_score` is a **criterion pass ratio**, not a confidence or probability.

---

## 2. Candidate selection

Before any criterion is evaluated, candidates are filtered to:

```python
Industry.is_active == True
Industry.verification == VERIFIED
requirement.crop_id == request.crop_id
requirement is currently valid   # is_active, valid_from <= today, valid_to >= today
```

Consequences:

- A pending or rejected facility can never appear in a match, even if it has requirements.
- An expired or deactivated requirement is skipped, not scored.
- A crop mismatch produces **no row at all** — not a `not_matched` row. This avoids a list of
  meaningless rejections for every other crop in the catalogue.

---

## 3. Inputs

`MatchRequest` fields (all optional except that either `listing_code` or `crop_id` must be given):

| Field | Meaning |
| --- | --- |
| `listing_code` | Use one of the farmer's saved listings as the source of truth |
| `crop_id` | Crop of the lot |
| `variety` | Declared variety |
| `grade` | A / B / C (as declared or graded) |
| `freshness_score` | 0–100 |
| `defects_pct` | 0–100 |
| `quantity_kg` | Lot size in kg |
| `asking_price_per_kg` | Farmer's expected price |
| `state`, `district` | Lot location |
| `latitude`, `longitude` | Lot coordinates (optional) |
| `max_distance_km` | Farmer's own travel tolerance (currently not used in scoring) |

### Listing resolution

When `listing_code` is supplied, `resolve_request` loads the listing **scoped to the calling
farmer's profile**. Fields supplied explicitly in the request override the listing; otherwise the
listing supplies `crop_id`, `variety`, `grade`, `freshness_score`, `quantity_kg`,
`asking_price_per_kg`, `state` and `district`.

Notes:
- A listing owned by another farmer returns 404, never 403, so listing codes cannot be probed.
- `defects_pct` is **not** on `ProduceListing`, so it is never filled from a listing. A defect
  tolerance therefore produces *missing information* unless the caller declares defects.
- `freshness_score` may be null on a listing if the farmer only set a freshness label.

---

## 4. The eleven criteria

Each criterion produces either a **pass** (`matched_criteria`), an explicit **failure**
(`unmatched_criteria` + `rejection_reasons`), or a **missing-information** entry (also placed in
`unmatched_criteria` for display, plus named in `missing_information`).

| # | Criterion | Pass condition | Failure condition | Missing information |
| --- | --- | --- | --- | --- |
| 1 | `crop` | requirement crop equals lot crop | — (non-matches filtered out earlier) | — |
| 2 | `variety` | no restriction, or the requirement variety is a substring of the lot variety (case-insensitive) | declared variety differs | lot variety not declared |
| 3 | `grade` | no restriction, or lot grade is in `required_grades` | lot grade not accepted | lot grade not declared |
| 4 | `freshness` | no threshold, or `lot >= min_freshness_pct` | `lot < min_freshness_pct` | lot freshness not declared |
| 5 | `defects` | no published tolerance, or `lot <= tolerance` | `lot > tolerance` | lot defects not declared, but a tolerance exists |
| 6 | `quantity` | `min <= lot <= max` (max optional) | below min / above max | lot quantity not declared |
| 7 | `location` | no preference, or state matches and district matches | state differs, or both districts known and differ | lot state not declared |
| 8 | `distance` | industry and lot coordinates known and `distance <= limit` (or no limit) | `distance > limit` | either side's coordinates missing |
| 9 | `price` | `asking <= offered` | `asking > offered` | offered price or asking price missing |
| 10 | `processing` | a processing purpose exists on requirement or industry | — | no purpose published |
| 11 | `pickup` | `pickup_available is True` | `pickup_available is False` | `pickup_available` not set |

Details worth stating plainly:

- **Defect tolerance is parsed from free text.** `acceptable_defects` such as `<=10%`,
  `max 8 %` or `7` yields the first numeric value. If no number can be parsed the tolerance is
  treated as unpublished, so it cannot silently reject a lot.
- **Location preference falls back to the facility's own location** when the requirement does
  not name one. That means an industry in Kolar, Karnataka prefers Kolar by default.
- **District comparison only runs when the lot district is known.** A missing district is not a
  failure.
- **Distance uses the haversine great-circle formula**, rounded to 0.1 km, using the industry's
  stored coordinates and the request's coordinates.
- **Price direction matters:** the farmer's asking price must not exceed the industry's offered
  price. Above-offer is a failure, not a negotiation hint.
- **Every criterion is evaluated**, so a result is always fully explained. Evaluation never stops
  at the first failure.

---

## 5. Status rule

```python
if any explicit failure:      status = "not_matched"
elif any missing information: status = "partial"
else:                         status = "matched"
```

This rule was **fixed during this phase.** The first implementation only treated four criteria
(crop, variety, grade, quantity) as "hard" failures, so a price or distance rejection could still
be reported as `matched`. That is a correctness bug: it would have shown a farmer a "match" for a
lot the facility would not accept. Any explicit failure now rejects the match, and missing
information can never be reported as success.

| Status | Meaning to the user |
| --- | --- |
| `matched` | Every criterion that could be evaluated passed, and nothing essential is missing |
| `partial` | Nothing failed, but at least one criterion cannot be evaluated from the data supplied |
| `not_matched` | At least one published requirement is explicitly not met |

---

## 6. Score

```python
evaluated = matched + unmatched        # unmatched includes missing-information entries
score = round(100 * matched / evaluated, 1)   # None when nothing was evaluated
```

Implications, stated honestly:

- A `partial` result **is penalised** because unevaluable criteria sit in the denominator. A lot
  with six passes and one missing field scores `85.7`, not `100`.
- A `not_matched` result still shows a score (for example `72.7`), which is why the status label
  matters more than the number. The UI always shows the status chip next to the score.
- The score is a presentation aid. Business decisions should read the criterion list.

---

## 7. Ordering

```python
results.sort(key=lambda r: (r.match_status != "matched", -(r.match_score or 0.0)))
```

- `matched` before `partial` before `not_matched`.
- Within a status, higher score first.
- The frontend applies the same ordering through `sortMatches` in `src/lib/industries.ts`, so the
  UI cannot drift from the API.

---

## 8. Worked examples

### 8.1 Full match

Requirement: tomato, variety Hybrid, grades A,B, freshness ≥ 70%, qty 100–5000 kg,
price ₹30/kg, preferred Karnataka/Kolar, max 150 km, pickup available, defects `<=10%`.
Industry coordinates 13.1357, 78.1325.

Lot: tomato Hybrid, grade A, freshness 85, defects 5%, 500 kg, asking ₹25/kg, Karnataka/Kolar,
coordinates 13.0, 78.0 (≈ 21 km).

→ All eleven criteria pass → `matched`, score `100.0`, empty `missing_information`.

### 8.2 Price rejection

Same requirement, but offered price ₹20/kg and the lot asks ₹45/kg.

→ `price` fails (`asking ₹45/kg exceeds offered ₹20/kg`) → `not_matched`, and the rejection
reason is shown verbatim. This is the regression case that exposed the status bug.

### 8.3 Missing grade

Requirement grades A,B; the farmer supplies crop, quantity, state and district only.

→ `grade`, `variety`, `freshness`, `defects`, `price` are reported as missing
→ `partial`; `missing_information` contains `grade`, `variety`, `freshness`, `defects`,
`farmer_price` (depending on what is absent).

### 8.4 Distance rejection

Requirement max 100 km; lot coordinates in Gujarat (23.02, 72.57) versus Kolar
(13.14, 78.13) → ≈ 1,220 km → `distance` fails → `not_matched`.

### 8.5 No coordinates

Same requirement, lot without coordinates → `farmer_coordinates` is reported as missing, status
`partial`. Distance is never assumed to be zero.

---

## 9. Determinism and testability

- No randomness, no model inference, no external calls.
- The same inputs always produce the same output.
- Pure helpers (`haversine`, defect parsing) are deterministic and covered indirectly by the
  matching tests.
- The matching tests scope results to the created industry id because the test database is shared
  per module — this keeps assertions meaningful without resetting data.
