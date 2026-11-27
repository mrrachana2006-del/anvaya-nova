# PHASE 3.2.2.5 — Settlement Management: Initial Audit & Implementation Plan

**Phase:** 3.2.2.5 — Settlement Management (after 3.2.2.4 — Delivery Management).
**Prepared before any database change, per phase instructions.**

---

## 1. Initial Audit Findings

### 1.1 Existing settlement/transaction database model — REUSABLE, additive evolution

- `Transaction` (table `transactions`): `id`, `transaction_code` (unique), `contract_id` (FK → contracts, NOT NULL, cascade), `delivery_id` (FK → deliveries, nullable, set null), `quantity_kg`, `gross_amount`, `transport_charge`, `processing_charge`, `other_deductions`, `deductions_total`, `net_payable`, `status` (VARCHAR 16, default "pending"), `settled_at`, timestamps. Unique index on transaction_code.
- `Settlement` (table `settlements`): `id`, `settlement_code` (unique), `transaction_id` (FK → transactions, unique, NOT NULL, cascade), `farmer_id`, `buyer_id`, `quantity_received_kg`, `grade_breakdown_json`, `agreed_price_per_kg`, `gross_amount`, `transport_charge`, `processing_charge`, `other_deductions`, `deductions_total`, `net_payable`, `payment_status` (enum PaymentStatus, default PENDING), `payment_reference`, `payment_date`, `settlement_date`, `remarks`, `pdf_path`, timestamps. Checks: net_payable ≥ 0, quantity_received_kg > 0. Unique transaction_id.
- `PaymentStatus` enum: `pending, processing, paid, failed`.
- Relationship: `Contract` has no `transactions` backref defined; `Transaction` has `contract`/`delivery` relationships. `Settlement` has `transaction` (via unique FK). No `back_populates` wired — acceptable, can add if needed.

**Gaps vs. phase requirements:**
- No settlement routes, services, or schemas exist yet.
- No role-protected endpoints.
- No PDF settlement slip endpoint (frontend has a static `SettlementSlipPage`).
- Transaction `status` is a free string ("pending") with no enum; should be formalised (optional, additive).
- No link from delivery acknowledgement quantities to settlement creation.
- No audit actions for settlement.
- No frontend wiring to backend (SettlementSlipPage is static mock).

### 1.2 Source-of-truth chain
- Contract (CONFIRMED) → Delivery (DELIVERED/PARTIALLY_RECEIVED) → Transaction → Settlement.
- Settlement must be created only from a completed delivery (DELIVERED or PARTIALLY_RECEIVED), using the delivery's received quantity and the frozen contract price.
- A completed delivery must NOT automatically create a settlement (strict scope — manual initiation only).
- One transaction per delivery/contract; one settlement per transaction (unique FK already enforces).

### 1.3 Contract & delivery workflows (to reuse)
- Contract: confirmed status, frozen `agreed_price_per_kg`, `quantity_kg`, `gross_amount`, `delivery_location`, snapshots (crop_name, variety, grade, unit, buyer_organization, farmer_name).
- Delivery: `status`, `quantity_kg` (scheduled), `net_received_kg` (buyer-acknowledged), `verified_grade`, `buyer_notes`, `received_at`, `dispatched_at`, `delivery_code`, `contract_id`.
- Acknowledgement history: `DeliveryAcknowledgement` rows (received_kg, rejected_kg, buyer_notes, actor, is_correction, created_at). Latest valid ack = current summary.

### 1.4 Authentication dependencies (reuse)
- `FarmerUser`, `ApprovedBuyerUser`, `BuyerUser`, `StaffUser`, `DbSession`, `Pagination` from `backend/app/core/deps.py`.
- Role errors: `insufficient_role`, `buyer_not_approved`; 401/403/404/400/422 pattern established.

### 1.5 File upload / PDF utilities (reuse)
- ReportLab `SimpleDocTemplate` → bytes → `Response(... application/pdf, Content-Disposition attachment)`.
- `api.download(path, fallbackName)` on frontend.
- `settings.MEDIA_DIR`, `MAX_UPLOAD_BYTES`, `ALLOWED_IMAGE_TYPES`.

### 1.6 Audit logging (reuse)
- `record_audit(db, action, user, actor_role, entity_type, entity_id, request, metadata)`.
- Planned settlement actions: `settlement_created`, `settlement_updated`, `settlement_paid`, `settlement_failed`, `settlement_pdf_exported`.

### 1.7 Frontend design system (reuse)
- `Button`, `Card`, `EmptyState`, `ErrorState`, `LoadingState`, `Notice`, `PageHeader`, `Field`, `Input`, `Select`, `Textarea`, `Modal`, `DataTable`, `StatusChip` patterns.
- `src/services/api.ts` fetchJson/postJson/patchJson helpers; `src/lib/apiClient.ts` api.get/post/patch/download.
- `ContractWorkspacePage` / `DeliveryWorkspacePage` as workspace templates.

### 1.8 Alembic migration history
- Head: `0010_delivery_acknowledgements`. Next: `0011_settlements_phase3225`.

### 1.9 Existing records
- transactions: 0, settlements: 0, contracts: 0, deliveries: 0, delivery_acknowledgements: 0. Clean slate.

---

## 2. Implementation Plan (Phase 3.2.2.5)

### 2.1 Scope (strict)
- Settlement Management only. NO payment processing, refunds, bank transfers, commission, auto-deduction, auto-price change, contract amendments, AI changes.
- A completed delivery does NOT automatically create a settlement — manual initiation only.
- Settlement is a financial record derived from frozen contract + delivered quantity; it does not mutate contract/delivery.

### 2.2 Database & migration
- Backup: `backend/backups/anvaya_nova_pre_phase3225_<stamp>.db`.
- Migration `0011_settlements_phase3225` (additive only, down_revision = 0010):
  - Reuse existing `transactions` and `settlements` tables (no new tables).
  - Optional: add `transaction_status` enum column? Keep as VARCHAR(16) to avoid migration churn; formalise via StrEnum in code (`pending/processing/completed/cancelled`).
  - Add `settlement_code` already exists; `transaction_code` already exists.
  - Add columns only if needed: `created_by_user_id` (who initiated), `notes` on transaction. Keep minimal — reuse `remarks` on settlement.
  - No destructive changes.

### 2.3 Backend domain changes
- Add `TransactionStatus` StrEnum to `enums.py`: `PENDING`, `PROCESSING`, `COMPLETED`, `CANCELLED` (keep "pending" default).
- Change `Transaction.status` column to use `enum_col(TransactionStatus, "transaction_status", 16)` (additive type change via migration? The column is already VARCHAR(16); just change the Python enum binding — no migration needed since native_enum=False). Update model accordingly.
- Add relationships: `Contract.transactions`, `Transaction.settlement` (back_populates) if useful.

### 2.4 Backend API surface
- Farmer (initiator, since farmer is paid): `POST /settlements` (create transaction+settlement from a delivery), `GET /settlements/mine`, `GET /settlements/mine/{code}`, `PATCH /settlements/mine/{code}` (update charges/remarks before payment), `GET /settlements/mine/{code}/slip.pdf`.
- Buyer (view): `GET /settlements/incoming`, `GET /settlements/incoming/{code}`, `GET /settlements/incoming/{code}/slip.pdf`.
- Admin (optional): `GET /settlements` (all) — defer to keep scope tight; can add later.
- No payment-status mutation endpoints that imply money movement? Payment status can be tracked as a record field (pending/paid) but must not trigger transfers. I'll include `PATCH .../payment-status` only as a bookkeeping field update with audit, clearly documented as record-keeping, not processing. Actually, to respect "no payment processing", I'll make payment_status read-only-ish but allow marking as "paid" with a reference/date as bookkeeping (audited). This is consistent with the existing model. I'll keep it minimal and clearly labelled "record-keeping only".

### 2.5 Settlement creation rules
- Requires a delivery with status `DELIVERED` or `PARTIALLY_RECEIVED`.
- Uses delivery.net_received_kg (or quantity_kg if no ack) as quantity_received_kg.
- Uses frozen contract.agreed_price_per_kg.
- gross_amount = quantity_received_kg × agreed_price_per_kg.
- Deductions: transport_charge, processing_charge, other_deductions (default 0), deductions_total = sum, net_payable = gross_amount - deductions_total (must be ≥ 0).
- One transaction per delivery (enforce: if a transaction already exists for the delivery → 409).
- Farmer (contract.farmer) initiates; buyer is the counterparty.
- Identities derived from session; ownership enforced.

### 2.6 Settlement lifecycle / status
- Transaction status: `pending → processing → completed → cancelled` (bookkeeping).
- Payment status: `pending → processing → paid | failed` (bookkeeping only; no money movement).
- No automatic transitions; all manual and audited.

### 2.7 Settlement slip PDF
- ReportLab PDF with: settlement code, transaction code, parties (farmer/buyer org), frozen contract terms (crop, variety, grade, quantity, price), received quantity, gross amount, deductions breakdown, net payable, payment status/reference/date, settlement date, remarks. Reuse contracts PDF pattern.

### 2.8 Frontend plan
- Wire `SettlementSlipPage` to real data (or create `SettlementWorkspacePage` mirroring Contract/Delivery workspaces).
- Add types `TransactionRecord`, `SettlementRecord`, `SettlementListResponse` to `types.ts`.
- Add API helpers to `services/api.ts`.
- Add `src/lib/settlements.ts` pure helpers (labels, tones).
- Add routes: farmer `/settlements` (already exists, page `SettlementSlipPage`), buyer `/buyer/settlements`. Wire list + detail + create + PDF download.
- Nav entries already present for farmer (`settlement-slip` → Payments) and buyer (Settlements).
- Update `SettlementSlipPage` to fetch real settlement by code and render, with print/PDF download. Keep the Stitch design.

### 2.9 Tests plan
- Backend `backend/tests/test_settlements.py`: creation from delivered/partial delivery, rejection from non-delivered, ownership, role auth, one-per-delivery, deduction validation, net_payable ≥ 0, quantity > 0, lists, PDF, audit.
- Run full suite + frontend checks.

### 2.10 Verification order
1. Backup DB.
2. Migration 0011.
3. Backend tests.
4. Restart backend; live flow (deliver → settle → slip PDF).
5. Frontend tests + build.
6. Browser verify.
7. Phase completion report.

---

## 3. Strict scope restrictions (reiterated)
No settlement calculations beyond the frozen price × received quantity; no payment processing, refunds, bank transfers, commission, auto-deduction, auto-price change, contract amendments, AI changes. Settlement does not auto-create from delivery completion.

---

**Next action after this plan:** execute §2.1 (backup) and §2.2 (migration 0011), only after user acceptance. No DB changes made yet.