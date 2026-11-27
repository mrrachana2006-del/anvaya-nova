# PHASE 3.2.2.4 — Delivery Management: Initial Audit & Implementation Plan

**Phase:** 3.2.2.4 — Delivery Management (immediately after Phase 3.2.2.3 — Contract Management).
**Prepared before:** any database change, per the phase instructions.

---

## 1. Initial Audit Findings

### 1.1 Existing Delivery database model — **REUSABLE, additive evolution required**

- Location: `backend/app/database/domain/commerce.py` (`class Delivery`, line ~248), table `deliveries`.
- Existing columns: `id`, `contract_id` (FK → `contracts.id`, ON DELETE CASCADE, NOT NULL, indexed),
  `scheduled_date` (Date), `dispatched_at`, `received_at`, `vehicle_number`, `driver_name`,
  `weighbridge_gross_kg`, `weighbench_tare_kg` (sic: `weighbridge_tare_kg`), `net_received_kg`,
  `verified_grade`, `status`, `notes`, timestamps.
- Existing check constraint: `ck_delivery_weights` (gross ≥ tare when both set).
- Relationship: `contract = relationship("Contract", back_populates="deliveries")`.
- `Contract.deliveries` already exists (one-to-many, cascade delete) — **no relationship work needed**.

**Gaps against the phase's delivery requirements:**

| Requirement | Current state | Gap |
|---|---|---|
| Unique delivery reference number | Missing | Add `delivery_code` (unique). |
| Contract ID / Buyer / Farmer | Via `contract_id` + contract snapshot | Farmer identity derivable from contract; acceptable. |
| Crop + variety | Via contract snapshot (`crop_name`, `variety`) | Acceptable. |
| Agreed grade | Via contract snapshot / `verified_grade` | Acceptable. |
| Scheduled quantity | Missing (quantity implied by contract) | Add `quantity_kg` per delivery (partial deliveries). |
| Unit | Via contract snapshot (`unit`) | Acceptable. |
| Scheduled dispatch date | `scheduled_date` | Acceptable. |
| Expected arrival date | Missing | Add `expected_arrival_date`. |
| Delivery location | Via contract snapshot (`delivery_location`) | Acceptable. |
| Transport details | Partial (`vehicle_number`, `driver_name`) | Add `transport_reference`. |
| Farmer remarks | `notes` | Acceptable (reuse documented). |
| Buyer remarks / acknowledgement | Missing (`received_kg`, `rejected_kg`, ack remarks) | Add `buyer_notes`; use `received_at`/`net_received_kg` for acknowledgement. |
| Delivery status | `scheduled, in_transit, received, rejected` (VARCHAR(16)) | Phase needs `ready_for_dispatch, dispatched, delivered, partially_received, cancelled` → **widen to VARCHAR(32) + extend enum**. |
| Status history | Missing | Reuse `audit_logs` (`entity_type='delivery'`, action = transition, metadata prev/new). |
| Evidence | Missing | Add nullable evidence path columns (or JSON) + store via `MEDIA_DIR`. |

### 1.2 Contract model & workflow (source of truth)

- Contract status machine (Phase 3.2.2.3): `generated → pending_confirmation → partially_confirmed → confirmed`; legacy `draft/active/in_transit/delivered/settled/cancelled`.
- Delivery creation requires contract status `confirmed`; deliveries snapshot nothing commercial (read from contract).
- Phase decision: cancellation allowed from any non-cancelled state incl. `confirmed`.

### 1.3 Contract API / service patterns (to mirror)

- `backend/app/services/contracts_service.py`: static methods, typed domain errors, `_status_text`, error classes (`ContractNotFoundError`, `ContractInvalidError`, `ContractExistsError`), scoping helpers, `to_out`, ReportLab PDF in service, audit in routes.
- `backend/app/routes/contracts.py`: error envelope `{"code","message"}`, 404/400/409, `ApprovedBuyerUser`/`FarmerUser`, `DbSession`, `Pagination`, audit via `record_audit`.
- Error responses observed: `not_found`, `invalid_contract`, `contract_exists`; role errors: `insufficient_role`, `buyer_not_approved`.

### 1.4 Authentication dependencies

- `backend/app/core/deps.py`: `get_current_user`, `require_role`, `FarmerUser`, `BuyerUser`, `StaffUser`, `ApprovedBuyerUser` (approved-buyer guard → 403 `buyer_not_approved`), `DbSession`, `Pagination`.
- Phase requires: farmer ops via `FarmerUser`; buyer ops via `ApprovedBuyerUser`; 401 unauthenticated, 403 wrong role/unapproved, 404 unknown, 400/422 invalid transition.

### 1.5 File upload / PDF utilities (to reuse)

- `backend/app/services/quality_service.py`: `UploadFile` handling — allowed `image/jpeg|png|webp`, `MAX_UPLOAD_BYTES` (8 MB default), `MEDIA_DIR / quality / <farmer_id>`, suffix from filename, `shutil.copyfileobj`, store relative path in model (`image_path`), then DB row update.
- `backend/app/routes/quality.py` + `vision.py`: FastAPI `File`/`Form` multipart pattern.
- Frontend: `api.upload(path, FormData)` with `fd.append('file', ...)` + `fd.append('payload', JSON.stringify(...))`; `api.download(path, fallbackName)`.
- PDF: ReportLab `SimpleDocTemplate` → `Response(content=bytes, media_type="application/pdf", headers={"Content-Disposition": ...})` (contracts + quality report).

### 1.6 Audit logging

- `backend/app/core/audit.py`: `record_audit(db, action, user, actor_role, entity_type, entity_id, request, metadata)`; never raises.
- Phase delivery actions: `delivery_created`, `delivery_scheduled`, `delivery_ready`, `delivery_dispatched`, `delivery_in_transit`, `delivery_acknowledged`, `delivery_partially_received`, `delivery_rejected`, `delivery_cancelled`.

### 1.7 Frontend design system & patterns (to reuse)

- Components: `Button` (variants primary/secondary/outline/ghost/danger/gold; sizes sm/md/lg; props icon/loading/trailingIcon), `Card`/`SectionCard`, `Field`/`Input`/`Select`/`Textarea`/`Checkbox`, `EmptyState`, `ErrorState`, `LoadingState`, `Notice` (tones info/warning/success/neutral), `PageHeader`, `StatCard`, `DataTable`, `ProvenanceBadge`, `SourceLine`, `Tabs`.
- API client: `src/lib/apiClient.ts` (`tokenStore`, `buildUrl`, `request`, `api.get/post/patch/put/del/upload/download`); `src/services/api.ts` fetchJson/postJson wrappers + domain fns; `src/lib/contracts.ts` pure status helpers.
- Page pattern: `src/pages/ContractWorkspacePage.tsx` (shared workspace with `role`).

### 1.8 Alembic migration history

- Head: `0007_contracts_phase3223` (additive; widen status, snapshots, confirmations, cancellations).
- Previous: `0006_offers_phase3222`, `0005_procurement_phase3221`, `0004_listing_quantity_nonnegative`, `0003_listing_quantity_original`, `0002_listing_phase321`, `0001_baseline`.

### 1.9 Existing records / relationships

- `deliveries`: 0 rows. `contracts`: 0 rows (post Phase 3.2.2.3 cleanup). `buyer_offers`: 3. `procurement_requests`: 4. `produce_listings`: 1. `audit_logs`: 67 (contract/auth/offer/procurement actions only — no delivery actions yet).

---

## 2. Implementation Plan (Phase 3.2.2.4)

### 2.1 Database & migration

1. Create timestamped backup: `backend/backups/anvaya_nova_pre_phase3224_<stamp>.db`.
2. Migration `0008_deliveries_phase3224` (additive only, `down_revision = 0007_contracts_phase3223`):
   - `batch_alter_table("deliveries")`:
     - `alter_column("status", existing_type=VARCHAR(16), type_=VARCHAR(32), nullable=False)`.
     - add `delivery_code` VARCHAR(48) nullable, unique.
     - add `quantity_kg` NUMERIC(12,2) nullable.
     - add `expected_arrival_date` DATE nullable.
     - add `transport_reference` VARCHAR(64) nullable.
     - add `dispatch_evidence_path` VARCHAR(255) nullable.
     - add `loading_evidence_path` VARCHAR(255) nullable.
     - add `receipt_evidence_path` VARCHAR(255) nullable.
     - add `buyer_notes` Text nullable.
   - No drops, no destructive changes, no data backfill required (table empty).

### 2.2 Domain changes

- `backend/app/database/domain/enums.py`: extend `DeliveryStatus` with `READY_FOR_DISPATCH`, `DISPATCHED`, `DELIVERED`, `PARTIALLY_RECEIVED`, `CANCELLED` (keep legacy `scheduled/in_transit/received/rejected`).
- `backend/app/database/domain/commerce.py`: extend `Delivery` with the additive columns above.

### 2.3 Backend API surface (planned)

Farmer (`FarmerUser`):
- `POST /api/v1/deliveries` — create delivery from a `CONFIRMED` contract (body: contract_id, quantity_kg?, scheduled_date?, expected_arrival_date?, transport_reference?, vehicle_number?, driver_name?, farmer_notes?, evidence?). 201; 400 unconfirmed; 404 unknown; over-allocation 400.
- `GET /api/v1/deliveries/mine` — list farmer's deliveries (optional status filter, pagination).
- `GET /api/v1/deliveries/mine/{delivery_id}` — detail.
- `PATCH /api/v1/deliveries/mine/{delivery_id}/schedule` — schedule (from `scheduled`).
- `POST /api/v1/deliveries/mine/{delivery_id}/ready` — `scheduled → ready_for_dispatch`.
- `POST /api/v1/deliveries/mine/{delivery_id}/dispatch` — `ready_for_dispatch → dispatched` (+ vehicle/transport/evidence, dispatched_at).
- `POST /api/v1/deliveries/mine/{delivery_id}/transit` — `dispatched → in_transit`.
- `POST /api/v1/deliveries/mine/{delivery_id}/cancel` — non-terminal → `cancelled` (reason).
- `GET /api/v1/deliveries/mine/{delivery_id}/history` — status history (from audit).

Buyer (`ApprovedBuyerUser`):
- `GET /api/v1/deliveries/incoming` — list buyer deliveries (contracts where buyer = user).
- `GET /api/v1/deliveries/incoming/{delivery_id}` — detail.
- `POST /api/v1/deliveries/incoming/{delivery_id}/acknowledge` — buyer receipt acknowledgement.
- `GET /api/v1/deliveries/incoming/{delivery_id}/history` — status history.

Optional: `GET /api/v1/deliveries/{role}/{id}/receipt.pdf` — delivery receipt PDF (farmer mine / buyer incoming).

### 2.4 Lifecycle transitions (final design)

```
farmer: create(CONFIRMED contract) ──PATCH schedule──> SCHEDULED
      ──POST ready──> READY_FOR_DISPATCH ──POST dispatch──> DISPATCHED ──POST transit──> IN_TRANSIT
      ──POST cancel──> CANCELLED            (from SCHEDULED / READY_FOR_DISPATCH / DISPATCHED / IN_TRANSIT)

buyer: acknowledge(IN_TRANSIT) with received_kg / rejected_kg / buyer_notes / receipt_evidence
      → DELIVERED   (received + rejected >= dispatched and received > 0)
      → PARTIALLY_RECEIVED (received > 0 and received < dispatched)
      → REJECTED    (received == 0 and rejected >= dispatched)
```

- Terminal states (`delivered`, `rejected`, `cancelled`) cannot be reopened via ordinary transitions.
- Acknowledge idempotent (already-acknowledged → return current state).
- Dispatch idempotent-safe (only from `ready_for_dispatch`).

### 2.5 Over-allocation & concurrency

- On create: `sum(quantity_kg) of deliveries for contract (status not cancelled/delivered-ish) + new ≤ contract.quantity_kg`; performed inside the service transaction; IntegrityError-safe not strictly required (FK + unique code) but commit/rollback discipline used.

### 2.6 Evidence

- Upload endpoints take optional image (`File`) + JSON payload; store under `settings.MEDIA_DIR / deliveries / <contract_id> / <delivery_code> / <kind>`; allowed types jpeg/png/webp; ≤ `MAX_UPLOAD_BYTES`; record path on delivery (`dispatch_evidence_path`, `loading_evidence_path`, `receipt_evidence_path`). Not required.

### 2.7 Frontend plan

- Types: `DeliveryStatusValue`, `DeliveryRecord`, `DeliveryListResponse` in `src/data/types.ts`.
- API client fns in `src/services/api.ts`; PDF path helper `deliveryDocumentPath`.
- Pure helpers in `src/lib/deliveries.ts` (labels, tones, transitions, awaiting actions).
- Shared `src/pages/DeliveryWorkspacePage.tsx` with `role: 'farmer' | 'buyer'`.
- Routes: farmer `/deliveries` (`ROUTES.deliveries`), buyer `/buyer/deliveries` (`ROUTES.buyerDeliveries`).
- Nav: farmer + buyer entries.

### 2.8 Tests plan

- Backend `backend/tests/test_deliveries.py`: creation from confirmed/unconfirmed, ownership, over-allocation, lifecycle transitions, dispatch/ack, partial receipt, reject, duplicate ack, history, audit, receipt PDF, evidence validation.
- Frontend `src/test/deliveryApi.test.ts` (+ offersPanel-style workspace test if needed).

### 2.9 Verification order

1. Backup DB.
2. Migration → alembic upgrade head (temp copy first).
3. Backend tests (new + full).
4. Restart backend; live flow.
5. Frontend tests + build.
6. Browser verify.
7. Phase completion report.

---

**Next action after this plan:** execute §2.1 (timestamped backup) and §2.2 (migration 0008).
