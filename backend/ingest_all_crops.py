import sys
sys.path.insert(0, ".")
from backend.app.database.init_db import init_db
from backend.app.database.session import SessionLocal
from backend.app.services.market_ingestion_service import MarketIngestionService, CROP_COMMODITY_MAP

init_db()
db = SessionLocal()
for crop in CROP_COMMODITY_MAP:
    try:
        run = MarketIngestionService.ingest(
            db, trigger="cli", crop_id=crop, page_size=500, max_pages=10
        )
        print(f"{crop:16s} fetched={run.records_fetched:5d} inserted={run.records_inserted:5d} "
              f"dup={run.duplicate_records:5d} rejected={run.rejected_records:4d} "
              f"latest={run.latest_observation_date} status={run.status}")
    except Exception as exc:
        print(f"{crop:16s} ERROR {exc}")
db.close()
