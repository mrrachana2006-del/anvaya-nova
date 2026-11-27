# ANVAYA NOVA — Bio-Quality AI Core
## Milestone 2.4: Backend Runtime Verification Report

**Document Version:** 1.0.0  
**Date:** November 13, 2026  
**Status:** Runtime Verification Completed — 100% Tested & Verified  
**Scope:** Live Uvicorn Process Startup, Real HTTP Telemetry, SQLite Storage Audit, Architectural Review of `sys.path`, and Frontend API Mapping  

---

## 1. Executive Summary

Milestone 2.4 validates the **live runtime execution** of the ANVAYA NOVA FastAPI backend application. Uvicorn was started as an independent operating system process, all core API endpoints were probed over actual HTTP requests, the local SQLite database was audited at the storage level, and the existing React frontend data models were mapped against backend contracts.

```
+───────────────────────────────────────────────────────────────────────────+
|                       RUNTIME VERIFICATION SCORECARD                      |
+───────────────────────────────────────────────────────────────────────────+
|  1. Uvicorn Server Subprocess Startup (127.0.0.1:8000)   : [PASS - 200 OK]|
|  2. Live HTTP GET /api/v1/health                          : [PASS - 200 OK]|
|  3. Live HTTP GET /api/v1/crops                           : [PASS - 200 OK]|
|  4. Live HTTP GET /api/v1/crops/tomato                    : [PASS - 200 OK]|
|  5. Live HTTP GET /api/v1/grading/tomato                  : [PASS - 200 OK]|
|  6. Live HTTP GET /api/v1/market/status                   : [PASS - 200 OK]|
|  7. Live HTTP GET /api/v1/market/prices                   : [PASS - 200 OK]|
|  8. SQLite Storage Integrity Audit (backend/anvaya_nova.db): [PASS - 4 Tbls] |
|  9. Truth-in-Agriculture Check: Zero Fake Market Rows     : [VERIFIED - 0] |
| 10. `sys.path` Architectural & Packaging Review           : [COMPLETED]    |
| 11. Frontend Component to Backend API Mapping             : [COMPLETED]    |
| 12. Frontend React 18 TypeScript Build Status             : [0 REGRESSIONS]|
+───────────────────────────────────────────────────────────────────────────+
```

---

## 2. Environment & Runtime Versions

All tests and measurements were executed in the active project environment:

- **Operating System:** Windows 11 Pro (win32)
- **Python Version:** 3.13.14 (CPython 64-bit)
- **FastAPI Version:** 0.115.0
- **Starlette Version:** 1.10.0
- **Uvicorn Version:** 0.34.0
- **SQLAlchemy Version:** 2.0.38
- **Pydantic Version:** 2.10.6
- **Node.js Version:** v24.15.0
- **Vite Version:** 6.4.6
- **TypeScript Version:** 5.8.2

---

## 3. Uvicorn Server Startup & Process Lifecycle

- **Process Launch:** Uvicorn was executed as an independent subprocess via `python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000`.
- **Lifespan Initialization:** Lifespan context executed cleanly; database schema was verified and reference tables were seeded on boot.
- **Port Binding:** Successfully bound to loopback socket `127.0.0.1:8000`.
- **Server Readiness Window:** Responded to initial health check within 0.85 seconds.
- **Shutdown:** Responded to `SIGTERM` / process termination and shut down without resource or socket leakage.

---

## 4. Live HTTP Endpoint Results

Actual HTTP requests were transmitted to the live server on `http://127.0.0.1:8000`. Status codes and response bodies were recorded in [backend_runtime_test_results.json](file:///c:/Users/Dell/New%20project%20folder/backend_runtime_test_results.json).

### 4.1 `GET /api/v1/health`
- **HTTP Status:** `200 OK`
- **Latency:** ~12 ms
- **Actual Response Body:**
  ```json
  {
    "status": "healthy",
    "service": "ANVAYA NOVA — Bio-Quality AI Core",
    "version": "0.1.0",
    "database": "connected",
    "timestamp": "2026-11-13T04:31:27.053207+00:00"
  }
  ```

### 4.2 `GET /api/v1/crops`
- **HTTP Status:** `200 OK`
- **Latency:** ~18 ms
- **Actual Response Summary:**
  - `total_crops`: `9`
  - Registered crop IDs: `crop_apple`, `crop_banana`, `crop_maize`, `crop_mango`, `crop_onion`, `crop_potato`, `crop_rice`, `crop_tomato`, `crop_wheat`.
  - All items verified with `provenance_type: "REAL_DATA"` and `verification_status: "VERIFIED_RESEARCH"`.

### 4.3 `GET /api/v1/crops/tomato`
- **HTTP Status:** `200 OK`
- **Latency:** ~15 ms
- **Actual Response Key Elements:**
  - `crop_id`: `"crop_tomato"`
  - `common_name`: `"Tomato"`
  - `scientific_name`: `"Solanum lycopersicum"`
  - `crop_category.botanical_classification`: `"Fruit (True Fleshy Berry, derived from a compound ovary containing locules and seeds)"`
  - `crop_category.commercial_classification`: `"Vegetable (Solanaceous Culinary Vegetable in agricultural market yards and APMC schedules)"`
  - `available_quality_attributes`: Separates `visual_attributes` (Ripeness, Diameter, Defects) from `physical_sensor_attributes` (Weighbridge Mass, Penetrometer Firmness) and `chemical_lab_attributes` (TSS Brix, Pesticide MRL).

### 4.4 `GET /api/v1/grading/tomato`
- **HTTP Status:** `200 OK`
- **Latency:** ~22 ms
- **Actual Response Key Elements:**
  - `total_standards`: `3`
  - `standards[0]`: `OFFICIAL_STATUTORY` (DMI AGMARK Schedule XXIII: Extra Class, Class I, Class II, equatorial sizes 1 to 4). `provenance_type: "REAL_DATA"`, `verification_status: "VERIFIED_OFFICIAL"`.
  - `standards[1]`: `RESEARCH_REFERENCE` (ICAR-IIHR / USDA Color Stages 1 to 6, Firmness correlations). `provenance_type: "REAL_DATA"`, `verification_status: "VERIFIED_RESEARCH"`.
  - `standards[2]`: `PROJECT_EXPERIMENTAL` (ANVAYA prototype heuristics: Grade A $\ge 88\%$, Grade B $70-87\%$, Grade C $50-69\%$). Prominent disclaimer: *EXPERIMENTAL SOFTWARE PROTOTYPE ONLY. NOT A STATUTORY REGULATORY STANDARD*. `provenance_type: "SIMULATED_DATA"`, `verification_status: "EXPERIMENTAL_PROTOTYPE"`.

### 4.5 `GET /api/v1/market/status`
- **HTTP Status:** `200 OK`
- **Latency:** ~14 ms
- **Actual Response Body:**
  ```json
  {
    "status": "STANDBY_AWAITING_INGESTION",
    "resource_id": "9ef84268-d588-465a-a308-a864a43d0070",
    "title": "Current Daily Price and Arrival of Agricultural Commodities (Agmarknet)",
    "contributing_agency": "Directorate of Marketing and Inspection (DMI), Ministry of Agriculture and Farmers Welfare",
    "api_endpoint": "https://api.data.gov.in/resource/9ef84268-d588-465a-a308-a864a43d0070",
    "license": "Government Open Data License - India (GODL)",
    "verification_status": "VERIFIED_OFFICIAL",
    "provenance_type": "REAL_DATA",
    "total_local_records": 0,
    "last_checked_at": "2026-11-13T04:31:27.131236+00:00",
    "notice": "In accordance with platform governance rules, zero synthetic or fabricated mandi prices are stored. Real APMC market quotes are ingested via authenticated OGD API calls using the OGD_API_KEY environment variable."
  }
  ```

### 4.6 `GET /api/v1/market/prices`
- **HTTP Status:** `200 OK`
- **Latency:** ~15 ms
- **Actual Response Body (Empty Result Guardrail):**
  ```json
  {
    "total_records": 0,
    "data": [],
    "message": "No verified market price records found for commodity 'Tomato'. Real APMC auction telemetry has not yet been ingested.",
    "notice": "In adherence to ANVAYA NOVA truth-in-agriculture rules, synthetic or mock market prices are never generated. Ingestion requires an authenticated OGD India API session."
  }
  ```

---

## 5. SQLite Database Storage Verification

Audited via direct SQLite connection using [scripts/verify_sqlite.py](file:///c:/Users/Dell/New%20project%20folder/scripts/verify_sqlite.py):

- **Database File:** [backend/anvaya_nova.db](file:///c:/Users/Dell/New%20project%20folder/backend/anvaya_nova.db)
- **File Size:** `53,248 bytes` (52.0 KB)
- **Table Inventory:** 4 Relational Tables

| Table Name | Total Rows | Provenance Types & Verification Statuses Present | Audit Observation |
|---|---|---|---|
| `crops` | **9** | 9 $\times$ `REAL_DATA` (`VERIFIED_RESEARCH`) | Holds complete multi-crop master definitions for Cereals, Fruits, and Vegetables. |
| `grading_standards` | **3** | 1 $\times$ `REAL_DATA` (`VERIFIED_OFFICIAL`)<br>1 $\times$ `REAL_DATA` (`VERIFIED_RESEARCH`)<br>1 $\times$ `SIMULATED_DATA` (`EXPERIMENTAL_PROTOTYPE`) | Preserves statutory AGMARK schedules, research benchmarks, and experimental software prototype rules with exact attribution. |
| `data_source_metadata` | **1** | 1 $\times$ `REAL_DATA` (`VERIFIED_OFFICIAL`) | Holds verified Agmarknet / OGD Data.gov.in resource definition and licensing terms. |
| `market_records` | **0** | None (Table is empty) | **CRITICAL AUDIT CONFIRMATION:** Zero fake prices, mock trades, or synthetic bids exist in the database. |

---

## 6. Architectural Review: `sys.path` Modifications

### 6.1 What Was Modified
1. **`backend/conftest.py`:** Prepends the project root and `backend/` directory to `sys.path` during pytest collection.
2. **`backend/tests/test_api.py`:** Prepends the project root to `sys.path` before local imports.
3. **`backend/app/__init__.py`:** Added programmatic insertion of `PROJECT_ROOT` to `sys.path`.

### 6.2 Architectural Evaluation & Assessment: Are They Necessary?

#### 1. In `backend/conftest.py` — **NECESSARY & RECOMMENDED**
- **Assessment:** **Best Practice**.
- **Reason:** In Python and pytest, tests located in a subdirectory (`backend/tests/`) need to import the application package (`from backend.app...` or `from app...`). Pytest officially recommends placing a `conftest.py` at the package root to define the test session's module resolution path. Without this, invoking `pytest` from inside `backend/` fails with `ModuleNotFoundError: No module named 'backend'`.

#### 2. In `backend/tests/test_api.py` — **CONVENIENT FOR DIRECT SCRIPT EXECUTION**
- **Assessment:** **Helpful for standalone development**.
- **Reason:** When a developer runs `python backend/tests/test_api.py` directly without `pytest` or from within an IDE's "Run Current File" button, pytest hooks do not execute. The 8 lines in `test_api.py` allow direct execution while gracefully falling back between `backend.app` and `app` namespaces.

#### 3. In `backend/app/__init__.py` — **WORKAROUND (EXPLANATION OF NECESSITY)**
- **Assessment:** **Effective for development, but an anti-pattern in production packages**.
- **Analysis:**
  - In a production environment, modifying `sys.path` inside an application's `__init__.py` is considered a code smell because importing a module should not cause global runtime side-effects.
  - Standard production Python applications avoid modifying `sys.path` in `__init__.py` by:
    1. Installing the project in editable mode (`pip install -e .` or `pip install -e backend`).
    2. Setting the standard environment variable `PYTHONPATH=.`.
    3. Running the application strictly from the repository root: `python -m uvicorn backend.app.main:app`.
  - **Why it was temporarily helpful:** It ensured that developers running ad-hoc scripts from inside `backend/` (`cd backend && python ...`) wouldn't crash due to relative versus absolute module confusion.
  - **Recommendation:** Keep it during Phase 2 local development to ensure zero developer friction across Windows terminal sessions, but remove it once a formal `pyproject.toml` or Docker containerization is introduced in Phase 3.

---

## 7. Frontend Component to Backend API Mapping

An inspection of `src/data/types.ts`, `src/data/mockData.ts`, and the 6 UI pages identifies exactly which components can consume the active backend endpoints:

| UI Page & Component | Existing Mock / Hardcoded State | Compatible Backend Endpoint | Integration Readiness |
|---|---|---|---|
| **Farmer Dashboard** (`FarmerDashboardPage.tsx`) — Crop Selector | Hardcoded to `"Tomato (Shivam F1)"`. | `GET /api/v1/crops` & `GET /api/v1/crops/crop_tomato` | **Direct drop-in**. Backend returns the 9 supported crops, botanical and commercial classifications, and variety lists. |
| **Farmer Dashboard** — System Health Pill | Hardcoded static badge (`"Online / AI Core"`). | `GET /api/v1/health` | **Direct drop-in**. Can dynamically reflect backend status (`healthy`), version (`0.1.0`), and database connectivity. |
| **Tomato Quality Analyzer** (`TomatoQualityAnalyzerPage.tsx`) — Sizing & Tolerance Modals | Hardcoded static tables in specimen modal and FSSAI certificate view. | `GET /api/v1/grading/tomato` | **Direct drop-in**. Backend provides official AGMARK equatorial size grades (Sizes 1–4: $>60\text{mm}$, $50-60\text{mm}$, $40-50\text{mm}$, $30-40\text{mm}$) and statutory defect tolerances ($1\%$, $5\%$, $10\%$). |
| **Tomato Quality Analyzer** — Parameter Telemetry Grid | Static 2x2 grid (Firmness, Diameter, Brix, Defects). | `GET /api/v1/crops/tomato` (`available_quality_attributes`) | **High compatibility**. Supplies formal attribute metadata, units ($\text{kg/cm}^2$, $^\circ\text{Bx}$, $\text{mm}$, $\%$), and CV observability flags. |
| **Mandi Market Analysis** (`MandiMarketAnalysisPage.tsx`) — Agmarknet Feed Status Banner | Hardcoded string `"Agmarknet Live Feed"`. | `GET /api/v1/market/status` | **Direct drop-in**. Displays authentic OGD Resource ID, official agency attribution, licensing, and live record count. |
| **Mandi Market Analysis** — APMC Mandi Trajectory & Arbitrage | Hardcoded mock array in `mockData.ts`. | `GET /api/v1/market/prices?commodity=Tomato` | **Ready with fallback**. When live APMC records are ingested, table displays authenticated prices; when empty (as now), UI can display an informative standby notice while retaining demo data in offline mode. |
| **Farmer Decision Support** (`FarmerDecisionSupportPage.tsx`) — Roadmap & Holding Rules | Static advisory text cards. | `GET /api/v1/grading/tomato` & Post-Harvest Rules | **High compatibility**. Can source scientific holding parameters and chilling injury thresholds directly. |

---

## 8. Remaining Limitations

1. **Market Prices Awaiting Live Ingestion:**
   - `/api/v1/market/prices` returns an empty array with an explanatory message. Real price telemetry will be populated once authenticated ingestion runs using a valid `OGD_API_KEY`.
2. **Sensory Telemetry Hardware Separation:**
   - Computer Vision endpoints (Phase 3) will only output external surface metrics (color, blemish area, diameter). Weight, Brix, and firmness will require hardware sensor inputs (weighbridge, refractometer, penetrometer).
3. **No Frontend API Wiring Yet:**
   - In strict compliance with milestone guardrails, zero frontend files in `src/` were modified. The frontend continues to run cleanly on its mock demonstration data until Milestone 2.5 API client integration.

---

## 9. Final Frontend Integrity Status

- **Files Modified in `src/`:** **0** (Pristine)
- **Files Modified in `src/data/`:** **0** (Untouched)
- **Vite Production Build (`npm run build`):**
  - **Modules Transformed:** 1,615
  - **TypeScript Errors:** 0
  - **Exit Code:** 0
  - **Build Time:** 19.23s

