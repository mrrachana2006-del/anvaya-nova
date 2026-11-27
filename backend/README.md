# ANVAYA NOVA — FastAPI Agricultural Backend

FastAPI backend application powering the **Bio-Quality Agricultural Intelligence & Post-Harvest Decision Core**.

---

## 1. Architecture & Capabilities

The backend provides authenticated, schema-validated REST APIs connecting the frontend React dashboard with:
- Multi-crop botanical and commercial reference standards.
- Statutory AGMARK grading definitions, research maturity metrics, and experimental heuristics.
- Agmarknet / OGD India mandi market wholesale price telemetry.
- Local SQLite persistence maintaining strict data provenance.

---

## 2. Installation & Setup

### Prerequisites
- Python 3.10+ (Verified on Python 3.13)
- `pip` package manager

### Environment Setup

From the project root:

```bash
# Navigate to backend directory
cd backend

# Create a virtual environment
python -m venv venv

# Activate virtual environment
# On Windows PowerShell:
.\venv\Scripts\Activate.ps1
# On macOS / Linux:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

---

## 3. Starting the Server

Run Uvicorn development server from the repository root:

```bash
uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload
```

The interactive OpenAPI documentation will be accessible at:
- **Swagger UI:** `http://localhost:8000/docs`
- **ReDoc:** `http://localhost:8000/redoc`

---

## 4. API Endpoints

All core API endpoints are namespaced under `/api/v1`:

| Method | Endpoint | Description | Status Code |
|---|---|---|---|
| `GET` | `/` | Service root and navigation index | 200 OK |
| `GET` | `/api/v1/health` | Backend status, version, and database connection | 200 OK |
| `GET` | `/api/v1/crops` | List all 9 registered crops across Cereals, Fruits, and Vegetables | 200 OK |
| `GET` | `/api/v1/crops/{crop_id}` | Detailed botanical, sensory, and assessment specifications for a crop | 200 OK / 404 |
| `GET` | `/api/v1/grading/{crop_id}` | Available grading standards (AGMARK Statutory, Research, Experimental) | 200 OK / 404 |
| `GET` | `/api/v1/market/status` | Agmarknet/OGD ingestion telemetry, resource ID, and local record count | 200 OK |
| `GET` | `/api/v1/market/prices` | Verified APMC wholesale prices (returns empty result if no live records) | 200 OK |

---

## 5. Database Architecture

- **Engine:** SQLite (`backend/anvaya_nova.db`) via SQLAlchemy ORM.
- **Tables:**
  - `crops`: Master horticultural and agronomic classifications.
  - `grading_standards`: Statutory AGMARK schedules and research thresholds.
  - `market_records`: APMC auction arrivals and price quotes (populated strictly via authenticated ingestion).
  - `data_source_metadata`: Registry of official OGD India data assets.

---

## 6. Security & Epistemological Guardrails

1. **Zero Price Fabrication:** `/api/v1/market/prices` strictly queries authenticated records. When no live ingestion has been run, it returns an empty data array with a clear explanatory notice rather than generating synthetic quotes.
2. **No Embedded Credentials:** External API keys (e.g. `OGD_API_KEY`) must be passed via environment variables and are never serialized or logged.
3. **CORS:** Configured for local development from `http://localhost:3000` and `http://localhost:5173`.

