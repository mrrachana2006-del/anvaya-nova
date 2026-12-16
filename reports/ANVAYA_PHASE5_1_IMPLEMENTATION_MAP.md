# ANVAYA NOVA — Phase 5.1 Read-Only Implementation Map
Task: Inspection and planning only. No implementation was performed.
Scope: SEC-01, SEC-02, SEC-04, SEC-06 and PERF-06 from reports/ANVAYA_PHASE5_READ_ONLY_AUDIT.md.
Revision: 1 — review corrections incorporated on 2026-11-27.
Date: 2026-11-27.
Evidence rules: Every statement below is derived from source/config/test inspection or a safe read-only command. No secret value, token, API key or password is reproduced.

## 1. Executive summary
The Phase 5.1 implementation map is complete. All five findings were traced to exact files, endpoints, models, tests and frontend call sites.

Key discoveries and approved design decisions that affect planning:
1. SEC-01: POST /api/v1/vision/inference has no authentication dependency. The route reads the entire upload into memory (file.file.read()) before the service enforces a 15 MB limit, and runs YOLO11n + two EfficientNet-B0 classifiers on CPU through a singleton pipeline with no concurrency cap or rate limit. The frontend calls it from src/services/api.ts:362-424 without an Authorization header, uses a different environment variable (VITE_API_BASE_URL) from the rest of the app (VITE_API_URL), and constructs ApiError with reversed arguments.
2. SEC-02: Farmer-authored routes currently allow a farmer to set payment_status = paid, set a reference/date, and self-set payment_verified = True / verified_by_user_id = farmer.id. The same farmer PATCH /settlements/mine/{code} also mutates the associated Transaction deductions and recomputes net_payable, even though the settlement derives from a confirmed contract. Minimum rule enforcement needs no schema change; an optional immutable-snapshot design would need one.
3. SEC-04: Refresh tokens are hashed and rotated, but there is no family/session identifier in RefreshToken or the JWT payload. Replaying an old rotated token returns 401 but leaves descendants valid. A migration is required. The legacy backfill must assign one family ID to every existing refresh-token row for each user, including active, revoked and expired rows. This preserves currently valid sessions and lets replay of a legacy rotated token identify and revoke its descendants. The trade-off is that legacy sessions for the same user are grouped together, so replay of one legacy token can revoke all sessions in that user's legacy family. Rotation must use an atomic conditional database update and issue the replacement pair in the same transaction.
4. SEC-06: SECRET_KEY falls back to a persistent backend/.dev_secret when unset. DEBUG is defined in config but never used in application code, so "development mode" is not currently distinguishable at runtime. Production can start silently with the development fallback. No test covers this.
5. PERF-06: Only two upload endpoints exist (vision and quality). Neither enforces a limit before the multipart body is buffered. MAX_UPLOAD_BYTES (8 MB) is configured but unused; vision hardcodes 15 MB, quality hardcodes 10 MB. The approved single limit is the existing configured 8 MB, enforced by backend ASGI middleware before multipart parsing. Frontend pre-flight checks are supplementary.
6. Frontend settlement gap: There is no settlement API client in src/. /settlements renders a static SettlementSlipPage. SEC-02 is therefore backend-only to enforce; any buyer payment UI is new work, not a modification of an existing integration.
Approved implementation order: SEC-06 → SEC-02 → SEC-04 → SEC-01 → PERF-06. SEC-01 and PERF-06 touch the same vision upload path and must be reviewed as one coherent change set even if implemented sequentially.

Review decisions incorporated in this revision:
- SEC-02: buyer records payment status/reference/date; farmer may acknowledge receipt only after payment is recorded as paid. Farmer cannot mark payment paid or alter confirmed financial values. Buyer cannot acknowledge receipt on the farmer's behalf.
- SEC-04: preserve valid legacy sessions by assigning a shared legacy family ID to every existing token row for that user, including revoked and expired rows; atomically rotate tokens and revoke a family on replay.
- SEC-06: parse DEBUG as a real boolean; production without SECRET_KEY must fail fast, while the development fallback remains available only in debug mode.
- PERF-06: use one backend-enforced 8 MB upload limit for both upload endpoints.
- Test changes: explicitly approved for the two tests that currently encode insecure behaviour. Add security tests; do not delete tests to make the suite pass.
- SEC-02 immutable snapshot: not included in this minimum fix; retain as a separate future design decision.

## 2. Git and project-state verification
| Item | Verified value | Evidence |
|---|---|---|
| Working directory | C:\Users\Dell\New project folder | Get-Location |
| Current branch | phase5-development | git branch --show-current |
| HEAD commit | e4c602b9c7f926e5c10f6426e0a3281d5ff7f2c3 (e4c602b) | git rev-parse HEAD |
| Protected tag | phase4-acceptance-checkpoint (annotated tag object 0dc5ef0…) resolves to commit e4c602b9…; message: "Phase 4 acceptance checkpoint - Six-Module Decision Advisor" | git rev-list -n 1 phase4-acceptance-checkpoint, git tag -n1 |
| Working tree before audit | 1 untracked file: reports/ANVAYA_PHASE5_READ_ONLY_AUDIT.md; no tracked modifications | git status --short |
| Existing Phase 5 audit | reports/ANVAYA_PHASE5_READ_ONLY_AUDIT.md exists (61,086 bytes) and contains SEC-01/02/04/06 High/High/Medium/High and PERF-06 Medium | Get-ChildItem reports, Select-String on finding headings |
| Actions taken | Only this new report file was created. No reset, clean, checkout, stage, commit, tag, migration or dependency action. | git status --short after creation (§16) |

Note: the annotated tag object hash differs from the commit hash. This is normal; the tag's target commit is the accepted HEAD. The tag was not moved.

## 3. Existing architecture relevant to Phase 5.1
### 3.1 Auth / authorization
- backend/app/core/deps.py: get_current_user() (lines 30–51) decodes an access JWT, loads User, rejects inactive accounts; require_role() (57–72) provides FarmerUser, BuyerUser, AdminUser, StaffUser (75–78); _approved_buyer_guard() (81–93) requires role buyer and BuyerProfile.is_approved; ApprovedBuyerUser at line 100.
- backend/app/core/security.py: scrypt password hashing; create_access_token() (90–104); create_refresh_token() (107–121) returns (token, jti, expires); decode_token() (124–141); token_hash() (144–146) SHA-256 fingerprint.
- backend/app/core/audit.py: record_audit() (21–61) appends AuditLog rows; caller controls commit; never raises.
### 3.2 Upload handling
- Only two endpoints declare UploadFile: POST /api/v1/vision/inference (routes/vision.py:26) and POST /api/v1/quality/analyses (routes/quality.py:27).
- backend/app/main.py:67-74 installs only CORSMiddleware; no body-size middleware exists.
- FastAPI/Starlette must parse the multipart body before the route function runs; UploadFile may spool to disk, but the whole request body is consumed before any endpoint-level check.
### 3.3 Persistence / migrations
- SQLite via backend/app/database/session.py:8-14.
- backend/app/database/init_db.py:24-33 calls Base.metadata.create_all() and seeds reference data at startup.
- Alembic has 18 revisions; head is 0018_market_ingestion_enhancements (verified with alembic current).
- 0001_baseline.py:41-46 also calls Base.metadata.create_all(bind), which is why refresh_tokens exists without a dedicated migration.
### 3.4 Frontend API layers
- src/lib/apiClient.ts: API_BASE_URL from VITE_API_URL (lines 12–14); token store in localStorage (16–50); refreshAccessToken() (100–134) with an in-flight dedupe promise; request() (174–234) with one refresh retry; api.download() (246–265) without refresh.
- src/services/api.ts: separate API_BASE_URL from VITE_API_BASE_URL (line 30), defaulting to http://127.0.0.1:8000; authHeaders() (24–28); analyzeTomatoVision() (362–424); other helper functions use postJson() (429–472).
- src/test/: 8 test files (b2cApi, contractApi, industryApi, offerApi, offersPanel, procurementApi, provenance, sanity) — no auth, vision, settlement, router or guard tests.

## 4. SEC-01 implementation map — Vision inference authentication and request protection
| Field | Required information |
|---|---|
| Finding ID | SEC-01 |
| Severity | High (from existing audit) |
| Backend files | backend/app/routes/vision.py; backend/app/services/vision_service.py; backend/app/config.py; backend/app/core/deps.py (dependency source only); backend/app/schemas/vision.py (response contract, not expected to change) |
| Frontend files | src/services/api.ts (analyzeTomatoVision, lines 362–424; API_BASE_URL, line 30); src/pages/TomatoQualityAnalyzerPage.tsx (call site 314–319; save 333–353); src/lib/apiClient.ts (tokenStore/refresh); src/lib/auth.tsx (session state) |
| Database models | None — inference endpoint performs no DB writes. Downstream save uses QualityAnalysis / AIPrediction via /quality/analyses |
| Existing endpoints | POST /api/v1/vision/inference (public today); POST /api/v1/quality/analyses (farmer-only save) |
| Authorization | None on vision. FarmerUser, DbSession, Pagination exist in core/deps.py but are not imported by routes/vision.py. Quality save already uses FarmerUser (routes/quality.py:23-28) |
| Tests | backend/tests/test_vision.py: test_validator_valid_image, test_validator_rejects_empty, test_validator_rejects_corrupted, test_validator_rejects_undersized, test_validator_rejects_oversized, test_pipeline_singleton_identity, test_pipeline_model_hashes, test_inference_endpoint_empty_file, test_inference_endpoint_corrupted_file, test_inference_endpoint_undersized_file, test_inference_endpoint_no_detections, test_inference_endpoint_real_tomato, test_inference_endpoint_multi_tomato. These call the function directly, so adding a FastAPI dependency does not break them. No frontend vision test exists |
| Migration | Not required |
| Dependencies | Role deps; CORS; upload config; frontend token/refresh handling; model weights (must not change) |
| Risk | Frontend 401 unless auth header/refresh added; buyer/admin inference calls become 403; oversized-image behaviour may change when limits are unified; no model logic may be altered |
| Proposed fix | Add FarmerUser (or CurrentUser + explicit role policy) to run_vision_inference(); keep all validation/inference code intact; frontend add authHeaders() to the multipart fetch and retry once after refreshAccessToken() on 401; unify VITE_API_* usage and fix ApiError argument order |
| Acceptance criteria | Anonymous POST /api/v1/vision/inference → 401; buyer/admin → 403; authenticated farmer → 200 with existing response shape; frontend sends Authorization: Bearer … and refreshes once on 401; all 13 existing vision tests still pass; model hashes unchanged |

Step 2 detailed determinations
1. Exact endpoint / method: POST /api/v1/vision/inference (APIRouter(prefix="/vision"), decorator "/inference", mounted under /api/v1 in main.py:122).
2. Authentication enforced: No. Function signature (vision.py:25-34) contains only file, crop_id, grading_standard_id, confidence_threshold.
3. Existing authorization dependencies: None used. Available but unused: FarmerUser, CurrentUser, require_role() in deps.py.
4. Where upload size is checked: VisionImageValidator.validate_and_decode() at vision_service.py:66-72 (MAX_IMAGE_BYTES = 15 * 1024 * 1024, line 40), reached only at analyze_image() line 282. The route itself checks only zero bytes (vision.py:55-59). Quality persistence checks 10 MB at quality_service.py:69-73.
5. Entire upload buffered before validation: Yes. The route calls file.file.read() at line 47 before any size/format check. Multipart parsing has already consumed the body; Starlette may spool >1 MB to disk, but content is a full bytes allocation.
6. Request limits / rate limiting: None. confidence_threshold has ge=0.05, le=0.95; no Content-Length check, no middleware, no per-user quota.
7. CPU / memory consumption: Singleton pipeline (vision_service.py:409-420), device = torch.device("cpu") (255), YOLO detector at imgsz=1280 (286-288), then freshness classification for every detection and grading for every fresh specimen (311-322). Memory holds the full image bytes, PIL image, numpy/OpenCV arrays and per-specimen crops. No concurrency semaphore or queue.
8. Frontend changes necessary: Yes — add auth header, 401 refresh retry, consistent base URL, correct ApiError construction. Current code calls new ApiError(detail, res.status) at line 406 while the class constructor is (status, code, message, details) in apiClient.ts:57-63; the same reversal exists in postJson() line 458. VITE_API_BASE_URL (api.ts) is not documented in .env.example, which only defines VITE_API_URL.
9. Exact tests to add: Backend (new tests in backend/tests/test_vision.py or a new test_vision_auth.py): test_vision_inference_requires_auth (expect 401), test_vision_inference_rejects_buyer (expect 403), test_vision_inference_allows_farmer (200, existing schema), test_vision_oversized_upload_rejected_before_inference (413/400 and pipeline not invoked), test_vision_invalid_content_type_rejected. Frontend (new src/test/visionApi.test.ts): asserts Authorization header present, asserts one refresh + retry on 401, asserts abort/timeout path, asserts VITE_API_BASE_URL handling.

## 5. SEC-02 implementation map — Settlement authorization and financial integrity
| Field | Required information |
|---|---|
| Finding ID | SEC-02 |
| Severity | High (from existing audit) |
| Backend files | backend/app/routes/settlements.py; backend/app/services/settlements_service.py; backend/app/schemas/settlements.py; backend/app/core/deps.py; backend/app/core/audit.py; backend/app/database/domain/enums.py (PaymentStatus, ContractStatus) |
| Frontend files | No settlement API client exists. Relevant UI/routing only: src/app/AppRouter.tsx:96-99,199-200; src/pages/SettlementSlipPage.tsx; src/app/paths.ts:28-29; src/app/navigation.ts:57,73 |
| Database models | Settlement, Transaction (backend/app/database/domain/commerce.py:321-397); AuditLog (core/audit.py); FarmerProfile, BuyerProfile (ownership scoping) |
| Existing endpoints | POST /api/v1/settlements; GET /mine; GET /incoming; GET /mine/{code}; GET /incoming/{code}; PATCH /mine/{code}; PATCH /mine/{code}/payment; POST /mine/{code}/verify-payment; GET /mine/{code}/slip.pdf; GET /incoming/{code}/slip.pdf |
| Authorization | Create/update/payment/verify: FarmerUser. Incoming reads/PDF: ApprovedBuyerUser (role buyer and is_approved). Service ownership: _scope_farmer()/`get_mine()` filter farmer_id; _scope_buyer()/`get_incoming()` filter buyer_id. Create checks contract.farmer_id == farmer.id and delivery status |
| Tests | backend/tests/test_settlements.py: test_settlement_requires_auth, test_settlement_created_from_delivered_delivery, test_settlement_rejected_from_nondelivered_delivery, test_settlement_one_per_delivery, test_settlement_scoped_to_farmer, test_settlement_lists_and_pdf, test_settlement_payment_bookkeeping (conflicting), test_settlement_authorization, test_concurrent_settlement_creation_one_per_delivery. Related: test_contracts.py, test_deliveries.py, test_auth.py::test_role_guard_blocks_wrong_role |
| Migration | Not required for minimum rule enforcement. Needs investigation only if an immutable financial snapshot/version column is added |
| Dependencies | Contract/delivery workflow, record_audit, role deps, buyer approval state, future buyer UI |
| Risk | Changing farmer payment semantics breaks test_settlement_payment_bookkeeping; must be an explicit governance decision. Over-tightening deductions could break settlement creation if create-time deductions are also blocked |
| Proposed fix | Keep create-time deductions (SettlementCreate) and read/PDF flows unchanged. Disallow farmer mutation of financial fields after creation (allow remarks only). Move payment status/reference/date writes to buyer-scoped endpoints using ApprovedBuyerUser + get_incoming() ownership. Keep farmer receipt acknowledgement on a farmer-owned endpoint, but allow it only when the buyer has already recorded payment_status = paid; it records the farmer as the acknowledging actor. A buyer must not acknowledge receipt on the farmer's behalf. Audit every change with prior/after values. |
| Acceptance criteria | Farmer can create/list/view/download but cannot set paid or change deductions/net payable; approved buyer can record payment only for their own settlement; farmer can acknowledge receipt only after payment is marked paid; buyer cannot self-acknowledge receipt; all mutations produce audit rows; create/list/detail/PDF tests unchanged and passing |

Step 3 detailed determinations
A. PATCH /settlements/mine/{code}/payment
- Route: settlements.py:97-107, dependency user: FarmerUser.
- Service: settlements_service.py:236-247 — get_mine(db, user.id, code) gives ownership; assigns settlement.payment_status = payload.payment_status, payment_reference, and parsed payment_date; commits.
- Schema: SettlementPaymentUpdate (schemas/settlements.py:29-34) accepts any of pending|processing|paid|failed.
- Audit: _audit(action="settlement_payment_updated", extra={"payment_status": ...}) at line 105.
- No state machine, no buyer evidence, no role other than farmer.
B. POST /settlements/mine/{code}/verify-payment
- Route: settlements.py:110-118, dependency FarmerUser.
- Service: settlements_service.py:250-257 — currently sets payment_verified = True, verified_at = _now(), and verified_by_user_id = user_id (the farmer).
- Revised meaning: this action is a farmer acknowledgement of receipt, not a payment-status update. Preserve farmer ownership, but reject acknowledgement unless the buyer has already recorded payment_status = paid. Do not let a buyer call this endpoint or mark their own payment as received.
- Audit: retain settlement_payment_verified or use a clearly named receipt-acknowledged action; include actor and prior/after values.
C. Financial field modification
- PATCH /settlements/mine/{code} route at settlements.py:84-94; service update() at settlements_service.py:197-233.
- SettlementUpdate (schemas/settlements.py:20-26) accepts transport_charge, processing_charge, other_deductions, remarks.
- Service writes both settlement.* and the linked Transaction (tx.transport_charge, tx.processing_charge, tx.other_deductions, then tx.deductions_total, tx.net_payable) at lines 201–230 and commits at line 231. Route commits again at line 93.
- Settlement creation requires delivery status delivered|partially_received (settlements_service.py:79-81) from a contract whose farmer_id matches; delivery creation already requires a confirmed contract, so post-creation mutation affects a confirmed transaction. No freeze exists.
- The Transaction model money columns are plain money() columns (commerce.py:332-338); there is no immutable ledger or version field.
Minimum rule enforcement (no migration):
1. settlements_service.update() — reject any of the three financial fields (and net_payable is never directly writable) with 400 for existing settlements; permit remarks only. Create-time deductions remain accepted.
2. Remove the farmer's ability to update payment status/reference/date. Add a buyer-scoped payment-recording endpoint such as PATCH /settlements/incoming/{code}/payment, guarded by ApprovedBuyerUser and get_incoming() ownership. Keep the farmer receipt-acknowledgement endpoint farmer-scoped, but require payment_status == paid.
3. Set verified_by_user_id = farmer.id only for the farmer's explicit receipt acknowledgement after payment is recorded as paid. The buyer is the payment recorder, not the receipt confirmer. Do not represent a buyer-entered payment status as independently verified payment evidence.
4. Extend _audit() metadata with changed field names and old/new values; audit buyer payment recording and farmer receipt acknowledgement separately.

## 6. SEC-04 implementation map — Refresh-token family revocation
| Field | Required information |
|---|---|
| Finding ID | SEC-04 |
| Severity | Medium (from existing audit) |
| Backend files | backend/app/services/auth_service.py; backend/app/routes/auth.py; backend/app/core/security.py; backend/app/schemas/auth.py; backend/app/core/audit.py; backend/app/config.py; backend/alembic/versions/0019_* (new, not generated) |
| Frontend files | src/lib/apiClient.ts (refresh flow 100–134; request retry 216–221); src/lib/auth.tsx (login/adopt/logout 132–187); src/pages/auth/LoginPage.tsx; src/pages/auth/RegisterFarmerPage.tsx; src/pages/auth/RegisterBuyerPage.tsx |
| Database models | RefreshToken (backend/app/database/domain/identity.py:49-68); User; AuditLog (backend/app/database/domain/platform.py) |
| Existing endpoints | POST /api/v1/auth/register/farmer, POST /register/buyer, POST /login, POST /refresh, POST /logout, GET /me, PATCH /me/password |
| Authorization | /login, /refresh and registration are public; /logout and /me/password change use CurrentUser; no refresh-specific ownership check beyond RefreshToken.user_id lookup during rotation |
| Tests | backend/tests/test_auth.py: test_register_farmer_returns_tokens_and_profile, test_login_and_wrong_password, test_refresh_rotates_and_revokes_old_token (conflicts with proposed rule), test_logout_revokes_sessions, test_change_password_invalidates_old_password, test_me_requires_token. No frontend auth tests exist |
| Migration | Required — add a family/session identifier to refresh_tokens (see §10) |
| Dependencies | All authenticated endpoints, frontend token store/refresh, audit logging, migration, CORS settings |
| Risk | Existing test asserts descendant token remains valid after replay; active sessions may be revoked on upgrade if backfill is not designed carefully; concurrent refresh races |
| Proposed fix | Add server-side family ID to each RefreshToken and a matching family claim to refresh JWTs; carry it through rotation and validate the claim against the stored row. On replay of a revoked token, revoke every active token in that family and emit an audit event. Use an atomic conditional update so only one request can rotate a token; issue the replacement pair in the same database transaction. Frontend clears tokens and forces re-login on family-revoked response. |
| Acceptance criteria | Rotation still issues a new access+refresh pair; replay of any rotated token → 401 and all active tokens in that family revoked; user must log in again; security event audited; concurrent refreshes cannot create two valid descendants; existing valid sessions survive upgrade backfill; all pre-migration token rows for each user receive the same legacy family ID, including revoked and expired rows |

Step 4 detailed determinations
1. How generated: _issue_tokens() (auth_service.py:85-109) calls create_access_token() and create_refresh_token(subject=str(user.id)) (security.py:90-121). Refresh JWT carries sub, iss, iat, exp, type="refresh", random jti; TTL from REFRESH_TOKEN_TTL_DAYS (14 days).
2. How hashed and stored: token_hash() (security.py:144-146, SHA-256) stored in RefreshToken.token_fingerprint; raw token is never stored. Row holds user_id, jti, token_fingerprint, issued_at, expires_at, revoked_at, user_agent, ip_address.
3. Rotation: refresh_session() (auth_service.py:286-318) decodes token, looks up row by jti, checks revocation/expiry/fingerprint, verifies user active, sets record.revoked_at = now, commits, then _issue_tokens() creates a new pair.
4. Reuse detection: A replayed token has the same jti; its row is already revoked → 401 refresh_revoked. A mismatch of fingerprint → 401 refresh_mismatch (lines 297–306).
5. What happens on replay: 401 to the caller; no further DB mutation.
6. Descendant tokens: Remain valid — the replay path never touches tokens issued after the revoked one. test_auth.py:194-200 asserts exactly that.
7. Family/session identifier: None. Not in JWT payload, not in RefreshToken, not in migrations.
8. Migration necessary: Yes. Add an indexed family ID (nullable during migration/backfill, non-null for all newly issued tokens) and backfill every existing row per user, including revoked and expired rows; see §10.
9. Concurrent refresh: Backend has no lock or conditional update — two parallel rotations can both pass validation. Use a conditional update (revoked_at IS NULL) and require exactly one affected row; create the replacement token in the same transaction. Handle SQLite write serialization/lock errors as a rejected competing refresh, not as a second successful rotation. Frontend refreshInFlight remains useful within one tab but is not the security control.

## 7. SEC-06 implementation map — Production secret enforcement
| Field | Required information |
|---|---|
| Finding ID | SEC-06 |
| Severity | High (from existing audit) |
| Backend files | backend/app/config.py; backend/app/main.py; backend/app/core/security.py; backend/app/routes/auth.py; backend/app/services/auth_service.py; .env.example |
| Frontend files | None required |
| Database models | None |
| Existing endpoints | All token-issuing/validating endpoints (/auth/*, every authenticated route) |
| Authorization | N/A — configuration-level control |
| Tests | backend/tests/test_api.py uses settings.PROJECT_NAME/`VERSION`/`CORS_ORIGINS`; no test covers SECRET_KEY, DEBUG or the dev fallback. New config tests required |
| Migration | Not required |
| Dependencies | Environment/deployment configuration; JWT signing/validation; developer workflow |
| Risk | Production startup intentionally fails when key missing; dev fallback must remain usable; tests must not read or print secret values |
| Proposed fix | Parse DEBUG as a strict boolean (not Python truthiness on a non-empty string). Fail fast at configuration/startup when DEBUG is false and SECRET_KEY is unset; keep the .dev_secret fallback only when DEBUG is true; add config/startup tests using monkeypatch without exposing values |
| Acceptance criteria | Production-mode startup without SECRET_KEY raises a clear error naming the missing variable (no value shown); development mode still generates/uses the fallback; with SECRET_KEY set, behaviour unchanged; all token tests pass |

Step 5 detailed determinations
- Settings.SECRET_KEY is os.getenv("SECRET_KEY", "") at config.py:67; Settings.DEBUG is os.getenv("DEBUG", "False") at line 62.
- _load_dotenv() (config.py:12-32) reads .env before settings is instantiated (line 90).
- Fallback (config.py:92-105): when SECRET_KEY is empty, read backend/.dev_secret if present, otherwise generate with secrets.token_urlsafe(48) and write that file. The file is git-ignored (.gitignore:23-24).
- Startup (main.py:46-56) only calls init_db() inside a try/except that logs failures; no secret validation. main.py:58-65 enables /docs and /redoc.
- DEBUG is not referenced anywhere else in backend/app (verified by grep), so there is no existing "development mode" gate to reuse; the fix must define that gate explicitly and parse it as a boolean. Values such as "False", "0" or an empty string must not accidentally enable development fallback.
- .env.example:7-9 documents SECRET_KEY and the development fallback; no production guard is documented.

## 8. PERF-06 implementation map — Upload resource protection
| Field | Required information |
|---|---|
| Finding ID | PERF-06 |
| Severity | Medium (from existing audit) |
| Backend files | backend/app/config.py; backend/app/main.py (middleware insertion point); backend/app/routes/vision.py; backend/app/routes/quality.py; backend/app/services/vision_service.py; backend/app/services/quality_service.py |
| Frontend files | src/services/api.ts (vision upload 362–424); src/pages/TomatoQualityAnalyzerPage.tsx (file selection 295–319); src/lib/apiClient.ts (api.upload, line 244) |
| Database models | None |
| Existing endpoints | POST /api/v1/vision/inference; POST /api/v1/quality/analyses |
| Authorization | Vision: none today (see SEC-01). Quality: FarmerUser |
| Tests | backend/tests/test_vision.py::test_validator_rejects_oversized (service-level 15 MB); backend/tests/test_quality_persistence.py::test_invalid_image_type_rejected, ::test_save_and_list_analysis — no endpoint-level oversized test for either route |
| Migration | Not required |
| Dependencies | CORS/middleware stack, upload config, frontend file picker, vision/quality validation |
| Risk | Aligning limits may reject images currently accepted (8 MB config vs 15 MB vision vs 10 MB quality); must choose one documented limit and update tests |
| Proposed fix | Add a small pure-ASGI body-size middleware (no new dependency) that rejects oversized requests with 413 before multipart parsing; use the existing configured 8 MB (MAX_UPLOAD_BYTES) as the single source of truth for both routes/services; keep service-level format/pixel checks; optional frontend pre-flight size check |
| Acceptance criteria | Oversized request rejected with 413 before model inference or file write; configured limit is single source of truth; valid images still accepted; both existing upload endpoints covered by endpoint-level tests |

Step 6 detailed determination
- FastAPI parses multipart form data before invoking the route handler, so a route-level Request dependency cannot prevent buffering. The correct minimal interception point is ASGI middleware registered before CORSMiddleware in main.py.
- A no-dependency middleware can check Content-Length immediately and, for chunked transfer, count bytes while streaming and abort early. This avoids adding packages.
- MAX_UPLOAD_BYTES = 8 MB (config.py:74) is unused. Vision hardcodes 15 MB (vision_service.py:40), quality hardcodes 10 MB (quality_service.py:72). Approved decision: standardise both endpoints and validators on the existing configured 8 MB limit.
- No middleware other than CORS exists (main.py:67-74).

## 9. Exact backend and frontend file inventory
### 9.1 Backend
| Finding | Exact backend paths |
|---|---|
| SEC-01 | backend/app/routes/vision.py, backend/app/services/vision_service.py, backend/app/config.py, backend/app/core/deps.py, backend/app/schemas/vision.py |
| SEC-02 | backend/app/routes/settlements.py, backend/app/services/settlements_service.py, backend/app/schemas/settlements.py, backend/app/core/deps.py, backend/app/core/audit.py, backend/app/database/domain/commerce.py, backend/app/database/domain/enums.py |
| SEC-04 | backend/app/services/auth_service.py, backend/app/routes/auth.py, backend/app/core/security.py, backend/app/schemas/auth.py, backend/app/core/audit.py, backend/app/config.py, backend/app/database/domain/identity.py, backend/alembic/versions/0018_market_ingestion_enhancements.py (head reference) |
| SEC-06 | backend/app/config.py, backend/app/main.py, backend/app/core/security.py, backend/app/routes/auth.py, backend/app/services/auth_service.py, .env.example |
| PERF-06 | backend/app/config.py, backend/app/main.py, backend/app/routes/vision.py, backend/app/routes/quality.py, backend/app/services/vision_service.py, backend/app/services/quality_service.py |

### 9.2 Frontend
| Finding | Exact frontend paths / relevance |
|---|---|
| SEC-01 | src/services/api.ts (vision fetch + base URL), src/pages/TomatoQualityAnalyzerPage.tsx (upload/scan/save), src/lib/apiClient.ts (tokens/refresh/error shape), src/lib/auth.tsx, .env.example (VITE_API_URL) |
| SEC-02 | No settlement API module. UI/routing only: src/app/AppRouter.tsx, src/pages/SettlementSlipPage.tsx, src/app/paths.ts, src/app/navigation.ts, src/pages/FarmerDashboardPage.tsx (navigation to settlement), src/pages/MultiBuyerProcurementPage.tsx |
| SEC-04 | src/lib/apiClient.ts, src/lib/auth.tsx, src/pages/auth/LoginPage.tsx, src/pages/auth/RegisterFarmerPage.tsx, src/pages/auth/RegisterBuyerPage.tsx, src/pages/SettingsPage.tsx (sign-out) |
| SEC-06 | None |
| PERF-06 | src/services/api.ts, src/pages/TomatoQualityAnalyzerPage.tsx, src/lib/apiClient.ts |

### 9.3 Test files
| Finding | Existing test files | New/modified test files (planned) |
|---|---|---|
| SEC-01 | backend/tests/test_vision.py | modify/add in backend/tests/test_vision.py or backend/tests/test_vision_auth.py; new src/test/visionApi.test.ts |
| SEC-02 | backend/tests/test_settlements.py, backend/tests/test_contracts.py, backend/tests/test_deliveries.py | modify test_settlements.py; add buyer payment-recording, farmer receipt-acknowledgement and financial-freeze tests |
| SEC-04 | backend/tests/test_auth.py | modify test_refresh_rotates_and_revokes_old_token; add replay-family tests; optional src/test/authFlow.test.ts |
| SEC-06 | backend/tests/test_api.py (config use only) | new backend/tests/test_config_security.py |
| PERF-06 | backend/tests/test_vision.py, backend/tests/test_quality_persistence.py | add endpoint-level oversized tests in both files |

## 10. Database and migration impact
### 10.1 SEC-02 — no required migration
- Existing models: Settlement (commerce.py:354-397) and Transaction (commerce.py:321-351). Columns needed for the rules already exist: payment_status, payment_reference, payment_date, payment_verified, verified_at, verified_by_user_id, plus transport_charge, processing_charge, other_deductions, net_payable on both records.
- Current migration revision: 0018_market_ingestion_enhancements (head). Settlement schema introduced in 0011_settlements_phase3225, verification fields in 0012_settlement_payment_verification.
- Proposed schema modification: none for the minimum rules. A future immutable financial snapshot/version column would be a new revision and should be treated as a separate decision.
- Existing-record compatibility: rules are enforced in service/route logic; no backfill required.
- Upgrade/downgrade implications: none.
- Active sessions affected: none.
### 10.2 SEC-04 — migration required
| Field | Determination |
|---|---|
| Existing database model | RefreshToken (identity.py:49-68) with columns id, user_id, jti, token_fingerprint, issued_at, expires_at, revoked_at, user_agent, ip_address. No family/session id. Table is created by Base.metadata.create_all() in 0001_baseline.upgrade() (lines 41-46) and at application startup; there is no dedicated Alembic revision for it |
| Current migration revision | 0018_market_ingestion_enhancements (verified head) |
| Proposed schema modification | New revision 0019_* with down_revision = "0018_market_ingestion_enhancements": add nullable indexed family_id (String, ~36–64 chars) to refresh_tokens; optionally add a replay-detection timestamp/status column. Use op.batch_alter_table for SQLite. Do not generate or execute this migration during the read-only planning stage |
| Existing-record compatibility | Add the column as nullable, then assign one generated legacy family ID to every existing refresh-token row for each user, including active, revoked and expired rows. Do not backfill only active rows. No parent/rotation linkage exists, so grouping by user is the conservative way to connect legacy ancestors and descendants. Rows remain readable/writable; no token values are exposed |
| Upgrade implications | Additive column + deterministic per-user grouping backfill; migration must be safe for the project's SQLite schema and must not require secrets. Preserve currently valid sessions. Explicit trade-off: replay of any legacy token can revoke all sessions grouped into that user's legacy family |
| Downgrade implications | A downgrade can drop the index and column; no data needed for business logic is lost, but family traceability for tokens issued after upgrade is lost. Project convention (0001_baseline) treats downgrades as non-destructive/no-op; a documented backup-based rollback is safer |
| Active sessions affected | Currently valid sessions are preserved by assigning family IDs to all existing rows without changing revoked_at or expiry. Replay of a legacy ancestor after upgrade intentionally revokes all active tokens in that user's legacy family |

### 10.3 Other findings
SEC-01, SEC-06 and PERF-06 require no schema changes. SEC-01 uses no database writes; SEC-06 is configuration-only; PERF-06 is request-handling only.

## 11. Test modification/addition plan
### 11.1 Tests that must change (explicit approval required)
| Finding | Test | Why |
|---|---|---|
| SEC-02 | backend/tests/test_settlements.py::test_settlement_payment_bookkeeping (lines 166–173) | Asserts farmer can set payment_status = "paid". Conflicts with the proposed rule. Replace with: farmer attempt to mark paid → 403/400; buyer payment record → 200; farmer receipt acknowledgement after paid → 200; buyer receipt acknowledgement attempt → 403; audit rows present |
| SEC-04 | backend/tests/test_auth.py::test_refresh_rotates_and_revokes_old_token (lines 186–200) | Last assertion expects the descendant token to remain valid after replay. Must be inverted to expect all family tokens revoked and re-login required |

### 11.2 New backend tests
- backend/tests/test_vision.py (or test_vision_auth.py): unauthenticated 401; buyer/admin 403; farmer 200; oversized body rejected before pipeline invocation; invalid content type rejected; assert pipeline call count via monkeypatch for oversized case.
- backend/tests/test_settlements.py: farmer cannot mark paid or update payment status/reference/date; buyer can record payment only for their own settlement; farmer receipt acknowledgement succeeds only after payment is marked paid; buyer cannot acknowledge receipt; farmer financial fields rejected after creation; audit metadata contains field-level changes; create-time deductions still accepted; all read/PDF tests unchanged.
- backend/tests/test_auth.py: replay after rotation revokes all active family tokens; second replay is rejected and audited; two concurrent refreshes yield at most one valid descendant; logout/password change still revoke sessions; migration backfill test proves all existing rows for a user (active, revoked and expired) receive one family ID and valid sessions remain valid immediately after upgrade.
- backend/tests/test_config_security.py: production-mode missing secret fails fast; development fallback allowed; no secret value logged or returned.
- backend/tests/test_vision.py / test_quality_persistence.py: endpoint-level oversized upload → 413; valid boundary-size upload → accepted; configured limit is honoured.
### 11.3 New frontend tests
- src/test/visionApi.test.ts: Authorization header, single refresh retry on 401, abort/timeout, base URL selection, correct ApiError.status.
- src/test/authFlow.test.ts (optional): family-revoked response clears local tokens and redirects to login.
### 11.4 Regression commands (safe, non-destructive)
.venv/Scripts/python.exe -m pytest backend/tests -q --no-header -p no:cacheprovider
.venv/Scripts/python.exe -m pytest backend/tests/test_vision.py backend/tests/test_settlements.py backend/tests/test_auth.py -q
.venv/Scripts/python.exe -m pytest backend/tests/test_provenance.py backend/tests/test_market_ingestion.py backend/tests/test_comparison.py -q
.venv/Scripts/python.exe -m pytest backend/tests/test_crop_knowledge.py backend/tests/test_value_addition.py backend/tests/test_post_harvest.py backend/tests/test_industries.py backend/tests/test_b2c.py -q
.venv/Scripts/python.exe -m pytest backend/tests/test_decision.py backend/tests/test_decision_support.py backend/tests/test_phase4_acceptance_audit.py -q
npm test -- --run
npx tsc --noEmit
npx vite build
cd backend && ..\.venv\Scripts\python.exe -m alembic -c alembic.ini current
git status --porcelain
Do not run alembic upgrade/`downgrade` as part of this mapping; no migration was generated or executed.

## 12. Security risks and dependencies
| Risk / dependency | Affected findings | Detail |
|---|---|---|
| Token invalidation during rollout | SEC-01, SEC-04, SEC-06 | Adding auth to vision requires frontend token header; legacy family backfill must include all historical rows and preserve current validity; family replay intentionally revokes grouped legacy sessions; secret enforcement can block production startup if deployment configuration is incomplete |
| Conflicting accepted tests | SEC-02, SEC-04 | Two existing tests codify the current insecure behaviour; changing them needs explicit approval |
| Cross-component coupling | SEC-01, PERF-06 | Same route and service files; separate work risks conflicting edits and a window where authenticated inference still buffers unbounded bodies |
| Buyer approval dependency | SEC-02 | Buyer payment-recording endpoints must use ApprovedBuyerUser; unapproved buyer must receive 403. Farmer receipt acknowledgement remains farmer-scoped and requires payment status paid |
| Audit completeness | SEC-02, SEC-04 | All new financial/token state changes must call record_audit; audit helper already exists and never raises |
| No frontend settlement client | SEC-02 | Backend rule change has no UI impact today; a buyer payment UI would be new scope |
| Dual base URL configuration | SEC-01 | VITE_API_URL vs VITE_API_BASE_URL can send vision requests to localhost in deployed environments |
| Model integrity | SEC-01, PERF-06 | Weight files, hashes, inference algorithms and disclaimers must remain byte-for-byte unchanged; tests assert model hashes |
| Data provenance | SEC-02 | Settlement records must remain bookkeeping-only ("no money moved"); no fabricated payment evidence may be introduced |

## 13. Recommended implementation sequence
Mandated order: SEC-06 → SEC-02 → SEC-04 → SEC-01 → PERF-06.

Dependency analysis — the order is sound, with two notes:
1. SEC-06 first is independent and safest: it prevents a production deployment from signing with a development key before any other auth work. It does not alter token payloads or database state, so it cannot complicate SEC-04's migration.
2. SEC-02 before SEC-04 is fine: settlement authorization depends only on role deps, ownership checks and audit logging, not on refresh-token structure.
3. SEC-04 before SEC-01 is helpful: SEC-01 requires the frontend to send a bearer token and handle refresh. If refresh-family semantics change first, the frontend auth helper is built once against the final behaviour.
4. SEC-01 and PERF-06 are coupled at source level: both modify routes/vision.py, services/vision_service.py and config usage. The mandated order places PERF-06 immediately after SEC-01, which is acceptable; they should be reviewed as one design even if landed as two commits. No other dependency suggests reordering.

## 14. Acceptance criteria (consolidated)
| Finding | Verifiable expected behaviour |
|---|---|
| SEC-06 | Production-mode start without SECRET_KEY fails with a clear configuration error; development fallback still works; no secret value appears in logs or tests |
| SEC-02 | Farmer can view/download settlements; farmer cannot mark paid or modify deductions/net payable after creation; approved buyer can record payment status/reference/date only on their own settlement; farmer can acknowledge receipt only after buyer records paid; buyer cannot acknowledge receipt on farmer's behalf; every change has an audit row; creation/list/detail/PDF flows unchanged |
| SEC-04 | Refresh rotation continues; replay of a rotated token → 401, entire family revoked, re-login required; audit event recorded; concurrent refresh cannot produce two valid descendants; upgrade preserves active sessions by assigning one legacy family ID to every existing token row per user, including revoked and expired rows |
| SEC-01 | Unauthenticated vision POST → 401; wrong role → 403; farmer → 200 with unchanged response schema; frontend sends bearer token and refreshes once on 401; all 13 existing vision tests pass; model hashes unchanged |
| PERF-06 | Oversized multipart request rejected with 413 before multipart parsing/inference/file write; the configured 8 MB limit is used by both upload endpoints; valid images within the limit are accepted; endpoint-level size tests pass |

Global acceptance: 367 backend tests (plus 22 acceptance), 49 frontend tests, TypeScript clean, production build clean, Alembic single head, git tree contains only intended Phase 5.1 files.

## 15. Phase 1–4 preservation checklist
| Protected area | Verification method / relevant tests |
|---|---|
| Phase 1 provenance framework | backend/tests/test_provenance.py; backend/tests/test_market_ingestion.py (ingestion provenance writes); confirm 11 statuses and FRESHNESS_DAYS unchanged; no edits to provenance_service.py or phase-1 records |
| Phase 2 market ingestion and KPI calculations | backend/tests/test_market_ingestion.py, test_api.py, test_comparison.py, test_phase4_acceptance_audit.py market assertions; do not change market_service.py, market_ingestion_service.py or CROP_COMMODITY_MAP |
| Phase 3 agricultural knowledge base | test_crop_knowledge.py, test_value_addition.py, test_post_harvest.py, test_industries.py, test_b2c.py, test_comparison.py; no changes to reference JSON under data/reference/ |
| Phase 4 decision advisor | test_decision.py, test_decision_support.py, test_phase4_acceptance_audit.py (22 tests); no changes to decision services or weights |
| Tomato detection model | backend/tests/test_vision.py::test_pipeline_singleton_identity, ::test_pipeline_model_hashes, ::test_inference_endpoint_real_tomato, ::test_inference_endpoint_multi_tomato; weight files under backend/app/models/weights/ untouched |
| Freshness classifier | Same hash/pipeline tests; freshness labels and disclaimers unchanged |
| Grade classifier | Same tests plus AGMARK disclaimer assertions (experimental classification, Brix, firmness) |
| Existing commercial workflows | test_listings.py, test_procurement.py, test_offers.py, test_contracts.py, test_deliveries.py, test_settlements.py, test_buyer_approval.py, test_auth.py; preserving create/list/detail/PDF flows |
| Existing frontend design | npm test -- --run, npx tsc --noEmit, npx vite build; no Stitch UI/component/style edits; visual parity must be checked manually before acceptance |

## 16. Final verification results
| Check | Command / method | Result |
|---|---|---|
| Project location | Get-Location | C:\Users\Dell\New project folder |
| Branch | git branch --show-current | phase5-development |
| HEAD | git rev-parse HEAD | e4c602b9c7f926e5c10f6426e0a3281d5ff7f2c3 |
| Protected tag | git rev-list -n 1 phase4-acceptance-checkpoint, git tag -n1 | Annotated tag object 0dc5ef0… → commit e4c602b9…; message intact |
| Pre-audit working tree | git status --short | Only ?? reports/ANVAYA_PHASE5_READ_ONLY_AUDIT.md |
| Existing Phase 5 audit | Get-ChildItem reports | ANVAYA_PHASE5_READ_ONLY_AUDIT.md present; finding severity levels confirmed |
| Migration head | python -m alembic -c backend/alembic.ini current (run from backend/) | 0018_market_ingestion_enhancements (head) |
| Tests / build | Not executed during this mapping | Earlier Phase 5 audit recorded 367 backend / 49 frontend tests passing, TypeScript clean, build successful; those results were not re-run here |
| Files created | Exactly one | reports/ANVAYA_PHASE5_1_IMPLEMENTATION_MAP.md |
| Files modified | None | No source, test, config, migration, dependency or weight file touched |
| Git operations performed | None beyond read-only status / rev-parse / rev-list / tag -n1 | No commit, tag, stage, reset, checkout, clean or history change |
| Post-audit working tree | git status --short | ?? reports/ANVAYA_PHASE5_READ_ONLY_AUDIT.md and ?? reports/ANVAYA_PHASE5_1_IMPLEMENTATION_MAP.md |

No implementation was started. Explicit review and approval of this implementation map are required before any application code is changed.

Final response summary (for the reader)
- Inspection completed: Yes — all five findings mapped end-to-end.
- Report location: reports/ANVAYA_PHASE5_1_IMPLEMENTATION_MAP.md.
- Files inspected: backend route/service/schema/config/deps/audit/model/module files listed in §9; frontend API client, pages, auth and test files listed in §9; Alembic revisions 0001, 0011, 0012, 0018; .env.example; existing Phase 5 audit.
- Important discoveries: no vision auth; whole-body buffering before validation; unused 8 MB config vs 15 MB/10 MB hardcoded limits; farmer self-payment/self-verification and transaction mutation; no refresh-token family and a conflicting existing test; unused DEBUG flag and persistent dev-secret fallback; no frontend settlement client; dual frontend base-URL env vars; reversed ApiError arguments in vision fetch.
- Migrations necessary: SEC-04 requires a new revision (family id on refresh_tokens); SEC-02 minimum rules need none.
- Frontend changes necessary: Yes for SEC-01 (auth header, refresh, base URL, error shape) and PERF-06 (optional pre-flight size check); none strictly required for SEC-02/SEC-04/SEC-06 beyond token-clearing behaviour on family revocation.
- Decisions resolved in revision 1: family-revocation UX is clear local tokens and redirect to login with a session-expired message; preserve currently valid legacy sessions by assigning one family ID to every existing token row per user, including revoked and expired rows; standardise both upload endpoints on the configured 8 MB limit; do not add an immutable settlement snapshot in this minimum fix; modification of the two conflicting tests is approved.
- Confirmation: no application source code, tests, migrations, dependencies or model weights were modified; only the one new report file was created.
- Git status after audit: two untracked report files, no tracked modifications, HEAD and protected tag unchanged.

## 17. Revision 1 — review corrections and decisions
This revision incorporates the implementation-design review dated 2026-11-27. It changes planning only; it does not authorize or perform implementation.

### 17.1 SEC-02 payment responsibility
- Buyer records payment status, reference and date for a settlement they own, through an ApprovedBuyerUser-protected endpoint.
- Farmer cannot set payment status to paid, or alter payment reference/date.
- Farmer may acknowledge receipt only after the buyer has recorded payment_status = paid.
- The farmer acknowledgement is not a buyer verification action. The farmer is recorded as the acknowledging actor.
- Buyer cannot acknowledge receipt on the farmer's behalf.
- Financial deductions and net payable are immutable after settlement creation under the minimum fix. Create-time deductions remain supported.
- Every allowed payment/receipt state change is audited with actor, changed fields and prior/after values.
- An immutable financial snapshot/version column is deferred as separate future scope.

### 17.2 SEC-04 legacy backfill and atomic rotation
- Migration 0019_* adds an indexed family_id to refresh_tokens.
- Backfill every existing row for each user, including active, revoked and expired rows, with the same generated legacy family ID for that user.
- Preserve existing revoked_at and expiry values; do not force currently valid sessions to log in again during migration.
- Explicit legacy trade-off: because historical parent-child relationships are unavailable, replay of any legacy token revokes all active sessions in that user's grouped legacy family.
- New refresh tokens carry the same family ID in their database row and refresh-token JWT claim. Validate that the claim matches the stored row.
- Rotation must be atomic: conditionally mark the presented token revoked only when it is still active; require exactly one row to be updated; issue the replacement pair in the same transaction. Handle SQLite write contention so a competing request cannot also succeed.
- On replay, revoke all active descendants in the family and write a security audit event. Return 401; frontend clears tokens and redirects to login with a session-expired message.

### 17.3 SEC-06 strict debug parsing and secret policy
- Parse DEBUG as a boolean using an explicit accepted-value parser; never use bool("False").
- If DEBUG is false and SECRET_KEY is missing/blank, fail fast with a safe configuration error naming SECRET_KEY but never its value.
- .dev_secret fallback is allowed only when DEBUG is true.
- A configured SECRET_KEY remains valid in either mode.

### 17.4 PERF-06 unified upload limit
- Use the existing MAX_UPLOAD_BYTES = 8 MB setting as the single limit for both vision and quality uploads.
- Enforce the limit in pure-ASGI middleware before multipart parsing, checking Content-Length early and counting streamed body bytes when needed.
- Retain service-level image-format, decode and pixel-dimension validation.
- Frontend file-size checks are only a usability aid; backend enforcement is authoritative.

### 17.5 Test governance and implementation authorization
- Modification of test_settlement_payment_bookkeeping and test_refresh_rotates_and_revokes_old_token is explicitly approved because their current assertions encode the insecure behaviours being corrected.
- Add tests for the buyer-records/farmer-acknowledges payment workflow, all-row legacy token backfill, replay family revocation, concurrent refresh, strict DEBUG parsing, production missing-secret failure, and pre-multipart upload rejection.
- Do not delete tests to obtain a passing result.
- Implementation remains staged. The first authorized implementation stage, once the revised map is accepted, is SEC-06 only. Do not begin SEC-02, SEC-04, SEC-01 or PERF-06 in that stage.
- Phase 1–4 behaviour, model weights/hashes, protected tag and accepted checkpoint remain unchanged.
