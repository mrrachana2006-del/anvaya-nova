# Stage 6.2 — Procurement Requirements Management

Implementation report for the second increment of **Stage 6 — Real-World Agricultural Connectivity**.

- **Status:** TESTED
- **Scope:** lifecycle-managed procurement requirements on the existing industry registry: creation and draft management, verified-only publishing, pause/resume/close, server-side expiry, quantity/price/unit/deadline integrity, append-only history, role-based access, cross-organisation isolation, admin monitoring and optimistic concurrency.
- **Out of scope (later stages):** farmer enquiries (6.5), buyer accept/reject, negotiation, procurement tracking, payments, delivery confirmation, new notification infrastructure, external factory integrations and pilot claims (6.8).

The existing `industry_requirements` table, matching engine and procurement modules were **extended in place**. No duplicate requirement model, matching path or procurement workflow was introduced.

---

## 1. Data model

### 1.1 `industry_requirements` (additive columns)

| Column | Type | Purpose |
| --- | --- | --- |
| `status` | `String(16)` (`requirement_status` semantics) | Authoritative lifecycle state: `draft`, `published`, `paused`, `closed`, `expired`. Default `draft`. Indexed. |
| `title` | `String(200)` | Human-readable requirement title. Defaults to `Procurement requirement for <crop_id>` when blank. |
| `total_quantity_kg` | `Numeric(12, 2)` | Total quantity sought. Derived from `max_quantity_kg` (or `min_quantity_kg`) when omitted at creation. |
| `quantity_unit` | `String(16)` | Only `kg` is accepted. |
| `currency` | `String(3)` | Only `INR` is accepted. |
| `price_unit` | `String(16)` | Only `INR_per_kg` is accepted. |
| `price_type` | `String(16)` | `indicative` (expected) or `confirmed` (actual offer). |
| `min_price_per_kg` / `max_price_per_kg` | `Numeric(10, 2)` | Optional price band alongside `offered_price_per_kg`. |
| `price_updated_at` | `DateTime` | Set whenever a price field or `price_type` changes. |
| `collection_location` | `String(255)` | Delivery / collection location detail. |
| `quality_requirements` | `Text` | Quality, grade, defect or handling expectations. |
| `moisture_max_pct` | `Float` | Maximum acceptable moisture. |
| `published_at` / `paused_at` / `closed_at` / `expired_at` | `DateTime` | Lifecycle timestamps. |
| `created_by` | `Integer → users.id (SET NULL)` | Requirement creator. |
| `version` | `Integer`, default `1` | Optimistic concurrency token. |

`is_active` is retained and kept in sync for historical callers and existing matching queries: **only `PUBLISHED` rows are active**. Drafts, paused, closed and expired rows are inactive and never matchable.

`IndustryRequirement` continues to use the existing quantity-range and positive-price `CHECK` constraints. Financial values use fixed-precision `Numeric` columns rather than floats.

### 1.2 `industry_requirement_events` (new, append-only)

| Column | Purpose |
| --- | --- |
| `id` | Primary key. |
| `requirement_id` | FK to `industry_requirements.id` (`CASCADE`). |
| `action` | `created`, `updated`, `published`, `paused`, `resumed`, `closed`, `expired`. |
| `from_status` / `to_status` | Previous and new lifecycle state. |
| `actor_user_id` / `actor_role` | Who performed the action. |
| `reason` | Operator note; suspension and expiry reasons are recorded here. |
| `changes` | JSON diff of material quantity, price, date, title and quality changes. |
| `created_at` | Event timestamp. |

Rows are never edited or deleted by the application. The platform-wide `audit_logs` trail is still written by the route layer for every create/update/transition.

### 1.3 Backfill semantics

Existing rows are preserved by migration `0022`:

- `is_active = 1` → `status = published`
- `is_active = 0` → `status = closed`
- `total_quantity_kg = COALESCE(max_quantity_kg, min_quantity_kg)` when missing
- `version = 1`

No historical row is silently hidden or resurrected. Because `is_active` and `status` are aligned, previously matching requirements keep matching and previously retired ones stay retired.

---

## 2. Lifecycle rules

```
DRAFT ──publish──▶ PUBLISHED ──pause──▶ PAUSED
  │                    │                  │
  │                    │                  └──resume──▶ PUBLISHED
  │                    ├──────────close───────────┐
  │                    └──deadline passed──▶ EXPIRED
  ├──────────close───────────┐                   │
  └─────deadline passed────▶ EXPIRED             ▼
                                              CLOSED
```

| Transition | Allowed from | Enforced conditions |
| --- | --- | --- |
| Save draft | — | Owner, buyer role, active industry, valid crop, valid units. Quantities and prices may be incomplete but must not be negative or contradictory. |
| Publish | `draft` only | Industry **verified and active**, not suspended; title present; min/max/total quantities complete and consistent; at least one positive price; valid units; deadline present or defaulted to today + 90 days; deadline not in the past. |
| Pause | `published` only | Deadline must still be in the future; an already-passed deadline is persisted as `expired` and the request is rejected. |
| Resume | `paused` only | Deadline still in the future; industry must still be verified and active; suspended/rejected/unverified industries cannot resume. |
| Close | `draft`, `published` or `paused` | Terminal; `closed_at` and history are recorded. |
| Expire | `published` or `paused` | Server-side: `valid_to < today`. Persisted with `expired_at` and an `expired` event. |

Additional rules:

- A new requirement defaults to `published` for backward compatibility with the previous API. `status="draft"` (or the historical `is_active=False`) saves a private draft instead.
- A published requirement created with an already-past deadline is stored directly as `expired`, never as a live opportunity.
- `PATCH` may close a live requirement through the historical `is_active=False` flag, but may not publish/resume: users are directed to the explicit publish/resume actions.
- Closed and expired requirements cannot be edited.
- Suspending an industry pauses every `published` requirement of that industry with the suspension reason. Reinstatement returns the industry to `under_review`; it never auto-resumes or auto-publishes requirements.
- No background scheduler exists in this codebase. Expiry is evaluated and persisted on requirement reads, owner/admin lists, update/pause/resume paths and every matching request. A requirement past its deadline can therefore never be served or matched as active, even if no one has opened the page since it lapsed.

### 2.1 Optimistic concurrency

`PATCH`, publish, pause, resume and close accept `expected_version`. When the supplied version does not match the stored `version`, the service raises a conflict and the API returns **HTTP 409** with:

> `This requirement was changed by another request. Reload it before saving.`

Every successful edit or transition increments `version`. This blocks blind overwrites of concurrent quantity/price edits and double transitions.

---

## 3. Validation and integrity

| Area | Rule |
| --- | --- |
| Quantities | Minimum and maximum cannot be negative; maximum cannot be below minimum; total must be > 0 when supplied; minimum and maximum cannot exceed total; publishing requires all three to be complete. |
| Prices | Prices cannot be negative; maximum price cannot be below minimum price; publishing requires at least one positive expected/confirmed price. |
| Units | `quantity_unit` must be `kg`; `price_unit` must be `INR_per_kg`; `currency` must be `INR`. Anything else is rejected. |
| Dates | `valid_from` / `valid_to` must be ISO dates; `valid_to` must be on or after `valid_from`; publishing requires a deadline not in the past. |
| Commodity | `crop_id` must exist in `crops.crop_id`. |
| Industry | Demonstration records and inactive industries cannot create requirements; unverified industries may save drafts but cannot publish. |
| Price timestamps | `price_updated_at` is set whenever an offered/min/max price or `price_type` is written. |
| Financial precision | `Numeric(12, 2)` quantities and `Numeric(10, 2)` prices; values are serialised as numbers without fabricated precision. |

Representative error messages:

- `Unapproved industries cannot publish active requirements.`
- `Suspended industries cannot publish procurement requirements.`
- `Maximum acceptable quantity cannot be below the minimum quantity.`
- `Total required quantity must be greater than zero.`
- `Maximum price cannot be below the minimum price.`
- `An expected procurement price or price range is required before publishing.`
- `The procurement deadline has already passed.`
- `Closed or expired requirements cannot be edited.`
- `Only a draft requirement can be published.`

---

## 4. Access control and visibility

| Action | Owner (buyer) | Administrator | Farmer / anonymous |
| --- | --- | --- | --- |
| Create requirement for own industry | allowed | — | — |
| Read own requirement (any status) | allowed | allowed | — |
| Edit own draft / published / paused requirement | allowed | — | — |
| Publish / pause / resume / close | allowed | — | — |
| Read owner requirement history | allowed | allowed | — |
| Read another organisation's requirement | not found (`404`) | allowed | `404` / `401` |
| List own requirements (`/requirements/mine`) | allowed | — | `401` / `403` |
| List all requirements (`/requirements/admin/all`) | — | allowed | `403` / `401` |
| Public single requirement | only currently published, date-valid records of verified active industries | allowed | not found (`404`) |
| Public industry profile/directory requirements | only currently published, date-valid records | all statuses | only currently published, date-valid records |

Cross-organisation reads resolve ownership through the industry's `buyer_id`; non-owners receive `404` rather than a hint that the record exists. Admin monitoring is exposure-limited: it returns requirements and lifecycle metadata, not private contact details.

---

## 5. API surface

| Method | Path | Access | Notes |
| --- | --- | --- | --- |
| `POST` | `/api/v1/industries/{industry_id}/requirements` | owner buyer | Creates a draft or published requirement. `status` optional; defaults to `published` for compatibility. |
| `GET` | `/api/v1/industries/requirements/mine` | owner buyer | Paginated list across the buyer's industries, all lifecycle states. |
| `GET` | `/api/v1/industries/requirements/admin/all` | admin | Paginated monitoring list; optional `status` and `industry_id` filters. |
| `GET` | `/api/v1/industries/requirements/{id}` | owner/admin/public | Owner/admin see any state; the public sees only eligible published records, otherwise `404`. |
| `PATCH` | `/api/v1/industries/requirements/{id}` | owner buyer | Edit draft/published/paused requirement. Accepts `expected_version`; stale writes return `409`. Existing URL preserved. |
| `POST` | `/api/v1/industries/requirements/{id}/publish` | owner buyer | `draft → published`, with `reason` and `expected_version` optional. |
| `POST` | `/api/v1/industries/requirements/{id}/pause` | owner buyer | `published → paused`. |
| `POST` | `/api/v1/industries/requirements/{id}/resume` | owner buyer | `paused → published`, re-validated against the industry and deadline. |
| `POST` | `/api/v1/industries/requirements/{id}/close` | owner buyer | Open state → `closed`. |
| `POST` | `/api/v1/industries/requirements/{id}/deactivate` | owner buyer | Existing URL preserved; now closes the requirement. |
| `GET` | `/api/v1/industries/requirements/{id}/history` | owner/admin | Chronological append-only lifecycle and edit history. |

`IndustryRequirementOut` now exposes `status`, `title`, `total_quantity_kg`, `quantity_unit`, `currency`, `price_unit`, `price_type`, `min_price_per_kg`, `max_price_per_kg`, `price_updated_at`, `collection_location`, `quality_requirements`, `moisture_max_pct`, `published_at`, `paused_at`, `closed_at`, `expired_at`, `created_by` and `version`, in addition to the pre-existing fields.

---

## 6. Audit history

Every lifecycle change writes an `IndustryRequirementEvent`:

- requirement id and action;
- previous and new status;
- actor user id and role;
- timestamp;
- optional reason/note;
- a JSON `changes` diff for material edits (quantity, price, price type, validity dates, title, grades, freshness, moisture, collection and quality requirements).

Examples recorded:

- `created` (with the resulting status; a past-deadline creation additionally records `expired`);
- `updated` with the field-level diff and any automatic expiry;
- `published` / `paused` / `resumed` / `closed`;
- `expired` with the server-side reason;
- `paused` with the suspension reason when an administrator suspends the industry.

History is readable only by the owning buyer or an administrator and is ordered oldest-first. There is no application path that updates or deletes history rows.

---

## 7. Frontend

- `src/lib/industries.ts`
  - lifecycle types and status labels/tones;
  - action availability helpers (`canEditRequirement`, `canPublishRequirementStatus`, `canPauseRequirement`, `canResumeRequirement`, `canCloseRequirement`);
  - `formatPriceRange` and `formatTotalQuantity`;
  - `requirementIsLive` now requires a published, active, date-valid requirement.
- `src/services/industriesApi.ts`
  - `listMyRequirements`, `listAllRequirements`, `getRequirement`, `getRequirementHistory`;
  - `publishRequirement`, `pauseRequirement`, `resumeRequirement`, `closeRequirement`;
  - extended create/update payloads with lifecycle and procurement detail;
  - `deactivateRequirement` retained as a compatibility wrapper around close.
- `src/pages/IndustryConnectPage.tsx`
  - create form with title, total quantity, delivery quantity band, price band, indicative/confirmed basis, collection location, quality requirements, moisture, validity and draft/publish choice;
  - owner requirement cards showing status chip, live indicator, total quantity, delivery range, price range and price basis, validity, publication date and quality detail;
  - per-status actions: edit, publish, pause, resume, close and history;
  - history modal rendering action, status transition, actor role, reason and change diff;
  - client-side guardrails for negative quantities, inverted ranges/prices and missing crop; the backend remains authoritative;
  - unverified owners can save drafts, with an explicit note that verification is required to publish. Existing unrelated pages were not redesigned.

---

## 8. Migration

`backend/alembic/versions/0022_procurement_requirement_lifecycle.py`

- Chains from `0021_industry_verification_workflow`; new head is `0022_procurement_requirement_lifecycle`.
- Adds all Stage 6.2 columns, the `status` index and the `industry_requirement_events` table with four indexes.
- Guards every operation with inspector checks, so fresh installs created from SQLAlchemy metadata by `0001_baseline` and already-current databases remain valid.
- Backfills lifecycle, total quantity and version as described in §1.3. Existing requirement rows are preserved.
- Downgrade raises `RuntimeError`: requirement events are audit history and must not be discarded. Operators restore the pre-upgrade backup instead (documented in `backend/README.md`).
- The development database was **not** migrated or written by this work; tests use isolated temporary databases.

Migration tests cover:

- fresh install to head and metadata parity;
- upgrade from `0021` with active/inactive requirements preserved as `published`/`closed`;
- total-quantity/version backfill and creation of the event table;
- migration head and pending-change derivation for the new revision.

---

## 9. Test results

| Suite | Command | Result |
| --- | --- | --- |
| Industry API, lifecycle, RBAC and integrity | `pytest backend/tests/test_industries.py` | **64 passed** |
| Schema / migrations | `pytest backend/tests/test_schema_management.py` | **100 passed** |
| Full backend | `pytest backend/tests` | **632 passed, 1 skipped** |
| Frontend type-check | `npx tsc --noEmit` | **clean** |
| Frontend industry API tests | `vitest run src/test/industryApi.test.ts` | **22 passed** |

Stage 6.2 backend cases:

- `test_requirement_draft_is_private_and_editable` — draft is invisible publicly, owner can read/edit, cross-org isolation.
- `test_unverified_industry_can_draft_but_not_publish` — unverified owners may save drafts; publishing is rejected.
- `test_suspension_pauses_requirements_and_blocks_resume` — suspension pauses live requirements and blocks resume/publish.
- `test_quantity_price_and_unit_integrity` — negative/inverted quantities, price ranges and unsupported units are rejected.
- `test_price_metadata_and_default_deadline_on_publish` — indicative/confirmed basis, price timestamp and 90-day default deadline.
- `test_deadline_expiry_is_evaluated_server_side` — passed deadlines are persisted as expired and disappear from public reads.
- `test_expired_requirement_cannot_be_resumed` — expired rows are terminal.
- `test_transitions_are_validated_and_history_is_append_only` — illegal transitions rejected; complete ordered history retained.
- `test_optimistic_concurrency_blocks_stale_updates` — stale versions return `409`.
- `test_cross_organisation_access_and_admin_monitoring` — owner/admin visibility and cross-organisation `404`.

Frontend cases cover status labels/tones, action gating, formatting, owner/admin list calls, all lifecycle transition requests, history loading and the new procurement payload fields.

The one skipped test is an existing platform-level skip, not a Stage 6.2 failure.

---

## 10. Known limitations

- **Lazy expiry:** there is no scheduler in the codebase. Expiry is persisted on the next read/list/match/update/transition. The stored row may remain `published` in the database until one of those paths runs, but every API and matching path calls the expiry pass first, so it is never served as active. A future scheduler can call `RequirementService.expire_due()` without changing semantics.
- **Legacy rows:** rows migrated from `0016`–`0021` are mapped from `is_active` as `published`/`closed`; they are not given fabricated creation events. Their historical price/quantity data is preserved as-is.
- **Units:** only kilograms and INR per kilogram are supported. Other units are rejected rather than converted.
- **Draft deletion:** drafts are closed rather than hard-deleted, preserving the append-only history. No destructive delete endpoint was added.
- **Price history granularity:** price changes are captured in the `updated` event diff and `price_updated_at`; there is no separate time-series price table.
- **Notifications:** no new notification infrastructure was introduced; existing notification behaviour is unchanged.
- **No real acceptance:** passing tests demonstrate implemented behaviour, not independent acceptance or real-world usage. No real industry price, demand or capacity was invented.

---

## 11. Trust and honesty constraints

- No fabricated prices, quantities, demand or capacity were added. Demonstration records remain labelled and cannot publish requirements.
- Unverified/suspended/rejected industries cannot publish; suspension pauses existing published requirements rather than leaving them silently valid.
- Reinstatement does not auto-verify and does not auto-publish or auto-resume requirements.
- Cross-organisation access returns `404` and does not leak private requirement details.
- History contains only real actor actions; no fake lifecycle events were backfilled.
- No commit, push, staging, branch switch or destructive migration was performed; uncommitted work from earlier stages was preserved.

---

## 12. Next stage

**Stage 6.3 — Farmer produce listings**: extend the existing `produce_listings` model and listing routes for structured availability, quality/quantity/price metadata and discovery, while keeping farmer enquiries (6.5), matching extensions (6.4) and procurement tracking (6.6) out of scope.
