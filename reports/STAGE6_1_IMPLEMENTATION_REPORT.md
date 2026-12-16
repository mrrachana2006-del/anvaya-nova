# Stage 6.1 — Verified Industry Registry & Verification Workflow

Implementation report for the first increment of **Stage 6 — Real-World Agricultural Connectivity**.

- **Status:** TESTED
- **Scope:** verified industry registry, registration fields, `REGISTERED → UNDER REVIEW → VERIFIED / REJECTED / SUSPENDED` workflow, approval evidence, approval history, role-based access, suspension enforcement.
- **Out of scope (later stages):** procurement requirement status machine (6.2), produce listings (6.3), matching extensions (6.4), enquiries/responses (6.5), negotiation/tracking (6.6), notifications/dashboards (6.7), pilot (6.8).

The existing Phase 1–5 industry module was **extended in place**; no industry-registration, authentication or procurement module was duplicated.

---

## 1. Data model

### 1.1 `industries` (additive columns)

| Column | Type | Purpose |
| --- | --- | --- |
| `business_registration_number` | `String(128)` | CIN / Udyam / partnership registration reference. Owner/admin-only. |
| `business_registration_type` | `String(64)` | Registration category (e.g. `private_limited`, `partnership`). |
| `gstin` | `String(20)` | GSTIN, validated against a 15-character pattern and normalised to upper case. Owner/admin-only. |
| `supported_commodities` | `Text` | Ordered, comma-separated crop ids; validated against `crops.crop_id`. |
| `processing_capacity_note` | `String(255)` | Human-readable capacity detail (e.g. tonnes/day). |
| `review_started_at` | `DateTime` | Non-null means the record is **UNDER REVIEW** (derived state, no enum rewrite). |
| `reviewed_at` | `DateTime` | Timestamp of the last approval/rejection/suspension decision. |
| `reviewed_by` | `Integer → users.id (SET NULL)` | Administrator user id that made the decision. |
| `verification_note` | `Text` | Reason / review note shown to the owner. |
| `suspended_at` | `DateTime` | Timestamp of the current suspension. |

The historical four-value `industry_verification` enum (`pending`, `verified`, `rejected`, `suspended`) was intentionally **not** rewritten. `UNDER REVIEW` is derived from `review_started_at`, which keeps existing databases and their CHECK constraints valid.

### 1.2 `industry_verification_events` (new, append-only)

| Column | Purpose |
| --- | --- |
| `id` | Primary key. |
| `industry_id` | FK to `industries.id` (`CASCADE`). |
| `action` | `submitted_for_review`, `approved`, `rejected`, `suspended`, `reinstated`. |
| `from_state` / `to_state` | Workflow transition. |
| `actor_user_id` / `actor_role` | Who performed the action. |
| `reason` | Required for rejection/suspension, optional otherwise. |
| `evidence_type` / `evidence_reference` | Real evidence checked before approval. |
| `notes` | Free-form internal note. |
| `created_at` | Event timestamp. |

Rows are never edited or deleted by the application. The platform-wide `audit_logs` trail is still written for every workflow action.

### 1.3 Derived workflow state

```
review_started_at IS NULL, verification=pending     → registered
review_started_at IS NOT NULL, verification=pending → under_review
verification=verified                               → verified
verification=rejected                               → rejected
verification=suspended                              → suspended
```

---

## 2. Workflow rules enforced by the service layer

- **REGISTERED → UNDER REVIEW** via `POST /industries/{id}/submit-review`.
  - Owners may submit their own facility; administrators may start review on behalf of a registered organisation.
  - Repeating the action is idempotent (no duplicate event, no timestamp churn).
  - Already-verified records are rejected; suspended records must be reinstated first.
  - Demonstration records cannot be submitted.
- **UNDER REVIEW → VERIFIED / REJECTED** via `POST /industries/{id}/verify`.
  - Only records in `under_review` may be decided; deciding a `registered` or already-decided record returns `400`.
  - **Approval requires `evidence_reference`**; **rejection requires `reason`**.
  - Every decision writes an `IndustryVerificationEvent` and an audit-log entry.
- **→ SUSPENDED** via `POST /industries/{id}/suspend` (administrator only, reason required).
  - Suspension does not force `is_active=False`; it changes `verification`/timestamps.
- **SUSPENDED → UNDER REVIEW** via `POST /industries/{id}/reinstate`.
  - Reinstatement never auto-verifies; the facility must be approved again with evidence.
- **Suspended industries cannot publish new procurement requirements** — create and update paths return `400` with `"Suspended industries cannot publish new procurement requirements."`.
- **Duplicate/conflicting records prevented**: same buyer + case-insensitive industry name is rejected on create and rename.
- **Commodity integrity**: `supported_commodities` must reference existing `crops.crop_id`; unknown ids return `400`.
- **GSTIN integrity**: malformed values return `422`.

---

## 3. Role-based access control

| Action | Owner (buyer) | Administrator | Farmer / anonymous |
| --- | --- | --- | --- |
| Create / update own industry | allowed | — | — |
| Submit own industry for review | allowed | allowed | — |
| Approve / reject | — | allowed | — |
| Suspend / reinstate | — | allowed | — |
| Read own verification history | allowed | allowed | — |
| Read another organisation's history | `404` | allowed | `404` / `401` |
| List verification history (`/admin/history`) | — | allowed | `403` / `401` |

Contact details and business registration identifiers are returned only to the owner or an administrator (`include_contact=True`). Public responses omit `business_registration_number`, `business_registration_type`, `gstin`, `contact_person`, `contact_phone` and `contact_email`.

---

## 4. API surface added/extended

| Method | Path | Access | Notes |
| --- | --- | --- | --- |
| `POST` | `/api/v1/industries/{id}/submit-review` | owner or admin | REGISTERED/REJECTED → UNDER REVIEW, idempotent. |
| `POST` | `/api/v1/industries/{id}/verify?approved=…` | admin | Existing URL preserved. Optional body: `reason`, `evidence_type`, `evidence_reference`, `notes`. |
| `POST` | `/api/v1/industries/{id}/suspend` | admin | Requires `reason`; optional `notes`. |
| `POST` | `/api/v1/industries/{id}/reinstate` | admin | Returns record to UNDER REVIEW. |
| `GET` | `/api/v1/industries/{id}/verification-history` | owner or admin | Chronological append-only events. |
| `GET` | `/api/v1/industries/admin/history` | admin | Paginated cross-industry history, optional `industry_id` filter. |

`IndustryOut` now exposes `workflow_state`, `review_started_at`, `reviewed_at`, `reviewed_by`, `verification_note`, `suspended_at`, and the registry fields (contact/registration values only for owner/admin).

Buyer registration (`/auth/register/buyer`) additionally accepts `business_registration_number`, `business_registration_type`, `supported_commodities` and `processing_capacity_note`, so the registry can be populated at onboarding.

---

## 5. Migration

`backend/alembic/versions/0021_industry_verification_workflow.py`

- Chains from `0020_reconcile_schema_history`.
- Adds the ten Stage 6.1 columns and creates `industry_verification_events` plus four indexes.
- Every operation is guarded with an inspector check, so it is idempotent on fresh installs (which receive the schema from `Base.metadata` via `0001_baseline`).
- Downgrade raises `RuntimeError("...forward-only...")`: verification events are audit history and must not be discarded. Restore the pre-upgrade backup instead.

---

## 6. Frontend

- `src/lib/industries.ts`: `WorkflowState`, `WORKFLOW_LABELS`, `workflowStateLabel`, `workflowStateTone`, `canSubmitForReview`, `VerificationEvent`/history types.
- `src/services/industriesApi.ts`: `submitIndustryForReview`, extended `verifyIndustry(id, approved, decision?)` (URL unchanged), `suspendIndustry`, `reinstateIndustry`, `getIndustryVerificationHistory`, `listVerificationHistory`.
- `src/pages/IndustryConnectPage.tsx`: workflow chips, "Submit for verification", admin "Start review", approve/reject evidence modal, suspension-aware state, verification-history modal.
- `src/pages/IndustryProfilePage.tsx`: workflow status, registry fields, review note, admin suspend/reinstate actions, suspension modal.
- `src/pages/auth/RegisterBuyerPage.tsx`: business registration number/type, supported commodities and capacity detail fields.

The UI never presents demo records as verifiable and never pre-fills evidence; approval requires the administrator to enter a real evidence reference.

---

## 7. Test results

| Suite | Command | Result |
| --- | --- | --- |
| Industry API & workflow | `pytest backend/tests/test_industries.py` | **54 passed** |
| Schema / migrations | `pytest backend/tests/test_schema_management.py` | **99 passed** |
| Full backend | `pytest backend/tests` | **621 passed, 1 skipped** |
| Frontend type-check | `npx tsc --noEmit` | **clean** |
| Frontend industry tests | `vitest run src/test/industryApi.test.ts` | **16 passed** |

Stage 6.1 cases cover:

- registry fields round-trip, GSTIN validation, unknown-commodity rejection;
- registration identifiers hidden from public responses but visible to owner/admin;
- decision only from `under_review`; approval requires evidence; rejection requires a reason;
- repeated decisions rejected; repeated submit-review idempotent;
- cross-buyer submit/history isolation (`404`), farmer/anonymous denial;
- admin history endpoint pagination/filtering;
- suspension blocks requirement publishing; reinstatement returns to review and still blocks until re-verified;
- demonstration records cannot be verified or submitted;
- duplicate industry names rejected on create and rename;
- migration upgrade from `0016`/`0017`/`0018`/`0019` and pending-change derivation to head `0021`.

Run with the repository virtualenv:

```powershell
$env:DEBUG='true'; $env:SECRET_KEY='test-secret-key-for-pytest'
.\.venv\Scripts\python.exe -m pytest backend/tests -q --no-header
```

---

## 8. Trust and honesty constraints

- No verification result is invented; approval demands a real evidence reference and the administrator's identity.
- Historical `verified` rows are not backfilled with fabricated approval events.
- Demonstration records stay labelled and are excluded from review/verification.
- Contact and registration identifiers are withheld publicly.
- Suspended facilities are blocked from new procurement requirements and are not presented as verified buyers.
- No commit, push or destructive migration was performed; the development database was not written by the test suite.

## 9. Known limitations / deferred

- Workflow state is derived rather than stored; this is intentional to avoid a destructive enum migration.
- Evidence is a reference/type string, not an uploaded document store; document upload belongs to a later increment if required.
- Procurement requirement status machine, listings, matching extensions, enquiries, negotiation, tracking and dashboards remain for Stages 6.2–6.8.
- No real industry has been verified. Stage 6.8 cannot begin until verified organisations actually participate.

## 10. Next stage

**Stage 6.2 — Procurement requirements management**: implement `DRAFT → PUBLISHED → PAUSED → CLOSED / EXPIRED` on the existing `IndustryRequirement` model, with quantity/price/expiry integrity and verified-only publishing, then test before moving to Stage 6.3.
