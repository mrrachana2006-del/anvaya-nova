# Stage 6.3 — Farmer Produce Listings

Implementation report for the third increment of **Stage 6 — Real-World Agricultural Connectivity**.

- **Status:** TESTED
- **Scope:** lifecycle-managed farmer produce listings on the existing `produce_listings` model: draft creation and editing, publish/withdraw, server-side expiry, explicit quantity and price units, harvest/availability dates, location and collection detail, optional quality-analysis reference, owner images, append-only history, owner-only RBAC, public and approved-buyer discovery, and optimistic concurrency.
- **Out of scope (later stages):** industry matching extensions (6.4), farmer enquiries/buyer responses (6.5), negotiation and procurement tracking (6.6), payments, delivery tracking, new notification infrastructure and pilot claims (6.8).

The existing `produce_listings` table, listing routes and downstream offer/procurement/dashboard consumers were **extended in place**. No duplicate listing model or parallel procurement path was introduced.

---

## 1. Data model

### 1.1 `produce_listings` (additive columns)

| Column | Type | Purpose |
| --- | --- | --- |
| `title` | `String(200)` | Farmer-facing listing title. Auto-generated from crop/variety/quantity when blank. |
| `price_original` | `Numeric(12, 2)` | Asking price exactly as entered by the farmer. |
| `price_unit` | `String(16)`, default `INR_per_kg` | Explicit price basis: `INR_per_kg`, `INR_per_quintal`, `INR_per_tonne`. |
| `available_from` | `Date` | Start of the availability window. Defaults to today on direct publish. |
| `available_until` | `Date`, indexed | End of the availability window; drives lazy expiry. |
| `village` | `String(120)` | Optional village detail alongside state/district. |
| `collection_location` | `String(255)` | Where the buyer can collect the lot. |
| `image_paths` | `Text` (JSON array) | Relative paths of owner-uploaded listing photos. |
| `published_at` | `DateTime` | First/last publish timestamp. |
| `withdrawn_at` | `DateTime` | Withdrawal timestamp. |
| `expired_at` | `DateTime` | Server-side expiry timestamp. |
| `version` | `Integer`, default `1` | Optimistic concurrency token. |

Retained columns include `listing_code`, server-derived `farmer_id`, `crop_id`, `variety`, `quantity_kg`, `quantity_original`, `unit`, `grade`, `freshness_label`, `freshness_score`, `quality_analysis_id`, `harvest_date`, `state`, `district`, `asking_price_per_kg`, `status`, `notes` and timestamps.

`quantity_kg` remains the canonical normalised quantity; `quantity_original` plus `unit` preserve exactly what the farmer entered. `asking_price_per_kg` remains the canonical normalised price; `price_original` plus `price_unit` preserve the quoted price.

### 1.2 `produce_listing_events` (new, append-only)

| Column | Purpose |
| --- | --- |
| `id` | Primary key. |
| `listing_id` | FK to `produce_listings.id` (`CASCADE`), indexed. |
| `action` | `created`, `updated`, `published`, `withdrawn`, `expired`, `deactivated`, `activated`, `marked_sold`, `image_added`, `image_removed`. |
| `from_status` / `to_status` | Previous and new lifecycle state. |
| `actor_user_id` / `actor_role` | Who performed the action (nullable for system expiry). |
| `reason` | Optional farmer/system note. |
| `changes` | JSON diff of material edits, or image/count metadata. |
| `created_at` | Event timestamp, indexed. |

Rows are never edited or deleted by the application. The route layer also writes to the platform-wide `audit_logs` trail for every create/update/transition.

### 1.3 Backfill semantics

Migration `0023` preserves existing rows:

- `status = active` → `published`
- `status = inactive` → `withdrawn`
- `price_original = asking_price_per_kg`, `price_unit = INR_per_kg` where missing
- `version = 1` where missing
- `published_at = created_at` for published rows with no timestamp

`draft`, `partially_available`, `sold`, `matched` and `expired` rows are left untouched so historical procurement/offer references remain coherent.

---

## 2. Lifecycle rules

```
DRAFT ──publish──▶ PUBLISHED ──withdraw──▶ WITHDRAWN
  │                    │
  │                    └──availability window passed──▶ EXPIRED
  └──direct create──▶ PUBLISHED
```

| Transition | Allowed from | Enforced conditions |
| --- | --- | --- |
| Create directly as published | — | Farmer role, valid crop, positive quantity, explicit unit, non-negative 2-decimal price, coherent dates; defaults `available_from` to today. |
| Save draft | — | Same validation except the listing is private; `published_at` stays empty. |
| Publish | `draft` only | Positive quantity, valid crop, coherent date window not already ended, valid price/unit, valid owned quality reference if attached. |
| Withdraw | `published`, legacy `active`/`partially_available` | Sets `withdrawn_at`; terminal for public discovery. |
| Expire | canonical/legacy open states with `available_until < today` | Server-side lazy pass; writes `expired_at` and an `expired` event. |

Additional rules:

- A new listing defaults to `published` so existing one-call clients keep working. `status="draft"` or `POST /listings/drafts` creates a private draft. Legacy `status="active"` input is normalised to `published`.
- Drafts can be edited freely. Published listings can be edited, but the crop cannot be changed once published.
- Withdrawn, sold, inactive and expired listings cannot be edited or re-published through the canonical lifecycle. Legacy `activate` can reactivate legacy inactive/withdrawn rows but refuses sold and expired rows.
- No background scheduler exists. Expiry runs on owner reads/lists, public/buyer discovery, detail reads and every matching-relevant read, so an out-of-window listing is never served as active.
- Legacy `deactivate`, `activate` and `mark-sold` endpoints are retained so existing procurement/offer flows continue to work.

### 2.1 Optimistic concurrency

`PATCH`, publish and withdraw accept `version`. When it does not match the stored `version`, the API returns **HTTP 409** with `listing_conflict`:

> `This listing was changed by another request. Reload it and try again.`

Every successful edit, transition or image change increments `version`, preventing blind overwrites and double transitions.

---

## 3. Validation and integrity

| Area | Rule |
| --- | --- |
| Quantity | Must be finite and greater than zero; bounded to prevent absurd overflow. |
| Units | Only `kg`, `quintal` and `tonne` are accepted. `ton` is normalised to `tonne`; any other unit is rejected. |
| Price | Must be non-negative, finite and have at most two decimal places (INR paise). |
| Price unit | Only `INR_per_kg`, `INR_per_quintal` and `INR_per_tonne` (with known aliases). Unknown price bases are rejected rather than guessed. |
| Conversion | Quantity and price are converted only through explicit fixed factors (100 kg/quintal, 1000 kg/tonne). No density or incompatible-unit conversion is attempted. |
| Dates | Harvest date cannot be in the future; availability end cannot precede start; harvest cannot be after availability end; a published listing cannot end availability in the past. |
| Commodity | `crop_id` must exist in the registered crop registry. |
| Grade/freshness | Grade must be A/B/C or ungraded; freshness must be Fresh/Moderate/Poor/Unavailable. |
| Images | JPEG/PNG/WebP only, non-empty, within the configured upload limit, at most 8 per listing. |
| Quality reference | Must belong to the same farmer, match the listing crop, and be `completed`. |
| Duplicate/conflict | A stale `version`, illegal transition or invalid crop/date/unit is rejected instead of partially applied. |

Representative errors:

- `Quantity must be greater than zero.`
- `Unit must be one of: kg, quintal or tonne.`
- `Price may have at most two decimal places (INR paise).`
- `Price unit must be INR_per_kg, INR_per_quintal or INR_per_tonne.`
- `Harvest date cannot be in the future.`
- `Availability end date cannot be before the start date.`
- `A published listing cannot end availability in the past.`
- `Invalid crop_id. Choose from the registered crop registry.`
- `Only a completed quality analysis can be attached.`
- `The quality analysis was recorded for a different crop.`

---

## 4. Quality integration and honesty

- A listing may be created and published **without any quality analysis**.
- An attached analysis must be one of the farmer's own completed analyses for the same crop. The API re-validates this on create, edit and publish.
- The quality projection exposes the AI analysis code, source, grade, freshness counts, marketable recovery, model name and analysis date.
- Every attached quality block includes `independently_verified: false` and the disclaimer:

  > `Attached quality results are AI-assisted visual assessments supplied by the farmer. They are not an independent laboratory certificate and do not verify food safety.`

- The frontend labels attached scans as **“not lab verified”** and never presents visual grading as food-safety verification.
- No tomato model was modified, retrained or re-run by this work. Existing quality analyses are referenced as-is; results are never fabricated.

---

## 5. Access control and visibility

| Action | Owner farmer | Other farmer | Approved buyer | Anonymous |
| --- | --- | --- | --- | --- |
| Create listing / draft | allowed | — | `403` | `401` |
| Read/edit/publish/withdraw own listing | allowed | `404` | `403` | `401` |
| Read own history | allowed | `404` | `403` | `401` |
| Upload/remove own images | allowed | `404` | `403` | `401` |
| List own listings (`/listings/mine`) | allowed | — | `403` | `401` |
| Public discovery (`/listings/public`) | allowed | allowed | allowed | allowed |
| Approved-buyer discovery and details | — | — | allowed | `401` |

Cross-farmer reads resolve ownership through the authenticated user's farmer profile and return `404` rather than revealing that the listing exists.

`PublicListingOut` deliberately omits `farmer_id`, user identity and private contact detail. It exposes the public listing code, produce/quantity/price/location/quality detail needed for discovery.

---

## 6. API surface

| Method | Path | Access | Notes |
| --- | --- | --- | --- |
| `POST` | `/api/v1/listings` | farmer | Create a listing; defaults to `published` for compatibility. |
| `POST` | `/api/v1/listings/drafts` | farmer | Create a private draft. |
| `GET` | `/api/v1/listings/mine` | farmer | Paginated owner list; optional `status` filter. |
| `GET` | `/api/v1/listings/mine/{id}` | owner farmer | Full owner projection including private fields and version. |
| `GET` | `/api/v1/listings/mine/{id}/history` | owner farmer | Chronological append-only lifecycle/edit history. |
| `PATCH` | `/api/v1/listings/mine/{id}` | owner farmer | Edit draft/published listing; accepts `version`, returns `409` on stale writes. |
| `POST` | `/api/v1/listings/mine/{id}/publish` | owner farmer | `draft → published`; optional `version` and `reason`. |
| `POST` | `/api/v1/listings/mine/{id}/withdraw` | owner farmer | Open → `withdrawn`; optional `version` and `reason`. |
| `POST` | `/api/v1/listings/mine/{id}/images` | owner farmer | Multipart image upload; enforces type/size/count limits. |
| `DELETE` | `/api/v1/listings/mine/{id}/images/{index}` | owner farmer | Remove one image by index. |
| `GET` | `/api/v1/listings/public` | public | Published, date-valid, positive-quantity listings only. Filters: crop, variety, grade, freshness, state, district, price range, minimum quantity, search. |
| `GET` | `/api/v1/listings/public/{id}` | public | Public detail; `404` for drafts/withdrawn/sold/expired/out-of-window rows. |
| `GET` | `/api/v1/listings` | approved buyer | Existing buyer discovery, now driven by the same open-listing rules. |
| `GET` | `/api/v1/listings/{id}` | approved buyer | Existing buyer detail. |
| `POST` | `/api/v1/listings/mine/{id}/deactivate` | owner farmer | Legacy compatibility transition. |
| `POST` | `/api/v1/listings/mine/{id}/activate` | owner farmer | Legacy compatibility transition. |
| `POST` | `/api/v1/listings/mine/{id}/mark-sold` | owner farmer | Legacy compatibility transition. |

`ListingOut` exposes title, crop/variety, normalised and original quantity/unit, grade/freshness, harvest/availability dates, state/district/village/collection, normalised and original price/unit, status, notes, quality projection, images, lifecycle timestamps, `version` and `is_expired`.

---

## 7. Audit history

Every material action appends a `ProduceListingEvent`:

- listing id and action;
- previous/new status;
- actor user id and role (or `system` for expiry);
- timestamp;
- optional reason;
- JSON `changes` for edits (status, crop, quantity/unit, price, dates, location, quality reference, image count).

History is readable only by the owning farmer, ordered oldest-first. There is no application path that updates or deletes history rows.

---

## 8. Frontend

- `src/data/types.ts`
  - `ListingStatusValue` extended with `published`;
  - `ListingQuality`, `ListingEvent`, `ListingHistory` types;
  - `ProduceListing` extended with title, original quantity/unit, dates, village/collection, original price/unit, images, lifecycle timestamps, quality, version and expiry.
- `src/services/api.ts`
  - `getQualityAnalyses` helper for the optional quality selector;
  - existing crop/procurement helpers continue to power the page.
- `src/pages/FarmerListingsPage.tsx`
  - create/edit form with title, crop, variety, quantity and explicit unit, grade, freshness, harvest date, availability window, price and explicit price unit, village, collection location, notes and optional quality analysis;
  - image selection with post-save upload and owner-only removal;
  - draft/publish choice, publish/withdraw/mark-sold/deactivate/reactivate actions;
  - status chips for draft, published, legacy active/partial, sold, withdrawn, inactive and expired;
  - listing cards showing quantity/unit, harvest/availability window, location, price and per-kg equivalent, attached quality provenance, image count and private/expired indicators;
  - append-only history modal;
  - client-side guards for missing crop, non-positive quantity, negative price, more than two decimal places, future harvest date, inverted availability window and past availability end; the backend remains authoritative;
  - errors are surfaced in a clear “Not saved” notice while successful actions show “Saved”.
- Existing unrelated pages were not redesigned.

---

## 9. Migration

`backend/alembic/versions/0023_farmer_listing_lifecycle.py`

- Chains from `0022_procurement_requirement_lifecycle`; new head is `0023_farmer_listing_lifecycle`.
- Adds the Stage 6.3 columns, the `available_until` index and the `produce_listing_events` table with indexes.
- Guards every operation with inspector checks, so fresh installs created from SQLAlchemy metadata and already-current databases remain valid.
- Backfills legacy status/price/version/publish timestamps as described in §1.3.
- Downgrade raises `RuntimeError`: listing events are audit history and must not be discarded. Operators restore the pre-upgrade backup instead.
- The development database `backend/anvaya_nova.db` was **not** migrated or written by this work; tests use isolated temporary databases.

Migration tests cover:

- fresh install to head and metadata parity;
- upgrade from `0022` with `active`/`inactive` listings preserved as `published`/`withdrawn`, price backfill and event-table creation;
- migration head, revision order and pending-change derivation.

---

## 10. Test results

| Suite | Command | Result |
| --- | --- | --- |
| Stage 6.3 listing API/lifecycle/validation | `pytest backend/tests/test_listings_stage63.py` | **12 passed** |
| Existing listing module | `pytest backend/tests/test_listings.py` | **11 passed** |
| Schema / migrations | `pytest backend/tests/test_schema_management.py` | **101 passed** |
| Industry module regression | `pytest backend/tests/test_industries.py` | **64 passed** |
| Procurement/offers/b2c/contracts/deliveries/settlements/comparison/pagination | targeted `pytest` run | **193 passed** (two legacy `active` expectations updated for `published`, then re-run green) |
| Full backend | `pytest backend/tests` | **645 passed, 1 skipped** |
| Frontend type-check | `npx tsc --noEmit` | **clean** |
| Frontend listing page tests | `vitest run src/test/farmerListingsPage.test.tsx` | **6 passed** |
| Full frontend suite | `vitest run --maxWorkers=1` | **18 files / 98 tests passed** |

The parallel frontend pool hit environment worker-start timeouts during the first full run in this session; the suite was re-run with `--maxWorkers=1`, where all files passed. This is a test-runner resource issue, not a test failure.

### Stage 6.3 backend cases

- `test_create_published_listing_normalises_units_and_price` — quintal→kg and INR/quintal→INR/kg normalisation, published defaults, version 1.
- `test_save_and_edit_draft` — draft privacy/edit, unit and price recomputation, version increment.
- `test_quantity_price_and_date_validation` — non-positive quantity, negative price, invalid unit/price unit, INR precision, future harvest, inverted/past availability, unknown commodity.
- `test_publish_withdraw_and_history` — draft publish, double-publish rejection, ordered history, withdrawal, double-withdraw and draft-withdraw rejection.
- `test_expired_listing_leaves_public_discovery` — lazy expiry persists `expired`, sets `expired_at`, removes the listing from public discovery.
- `test_public_discovery_only_published_and_hides_private_farmer_data` — drafts excluded, public projection has no `farmer_id`, detail follows the same rule.
- `test_ownership_and_authentication` — cross-farmer `404` for reads/edits/transitions/images; unauthenticated writes `401`; public reads open.
- `test_buyer_cannot_use_farmer_listing_endpoints` — buyer role `403`.
- `test_listing_image_upload_and_removal` — image upload, invalid type rejection, removal and missing-index rejection.
- `test_quality_reference_must_be_owned_and_match_crop` — own matching completed analysis attaches with disclaimer; another farmer's analysis and wrong-crop analysis are rejected.
- `test_listing_without_quality_analysis_is_valid` — quality is optional.
- `test_stale_version_is_rejected` — stale `PATCH` returns `409` and does not overwrite the first edit; current version can publish.

Frontend cases cover non-positive quantity blocking before the API call, explicit unit/price-unit payloads, draft status, API error display, and publish/withdraw version propagation.

The one skipped test is an existing platform-level skip, not a Stage 6.3 failure.

---

## 11. Known limitations

- **Lazy expiry:** no scheduler exists. Expiry is persisted on the next read/list/discovery/update/transition. The stored row may still read `published` in the database until one of those paths runs, but no API or discovery path serves it as active. A future scheduler can call the expiry pass without changing semantics.
- **Legacy statuses:** `active`, `partially_available`, `sold`, `inactive` remain readable for compatibility. Legacy transition endpoints can create those states; the canonical UI uses `draft`/`published`/`withdrawn`/`expired`.
- **Crop immutability after publish:** changing the crop requires returning to a draft or creating a new listing, protecting quality references and buyer expectations.
- **Images are local media files:** only paths are stored in the listing row. There is no image CDN, transformation pipeline or orphan-file garbage collector in this stage.
- **No reservation or commitment:** listings express availability only. Procurement requests, offers and contracts never deduct quantity and no stock is reserved by this module.
- **Quality is optional and farmer-supplied:** AI results are not laboratory certification, are not independently verified, and never imply food safety.
- **No real acceptance:** passing tests demonstrate implemented behaviour, not independent acceptance or real-world usage. No real farmer, price, quantity or quality result was invented.

---

## 12. Trust and honesty constraints

- Server-derived farmer identity only; clients cannot supply or override `farmer_id`.
- No fabricated listings, prices, quantities or quality results were added.
- Quality results are referenced only from existing completed analyses owned by the farmer; no tomato model was modified or retrained.
- Public discovery never exposes private farmer identity or contact detail.
- History contains only real actor actions; no fake lifecycle events were backfilled.
- No commit, push, staging, branch switch, tag change or destructive migration was performed; uncommitted work from earlier stages was preserved.

---

## 13. Next stage

**Stage 6.4 — Intelligent industry matching**: extend the existing deterministic matcher for capacity/availability and explanations, building on published listings and published procurement requirements, while keeping enquiries (6.5) and procurement tracking (6.6) out of scope.
