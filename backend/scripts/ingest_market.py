"""Agmarknet/OGD mandi price ingestion CLI (Phase 2).

Usage (from project root):
    python -m backend.scripts.ingest_market --dry-run
    OGD_API_KEY=... python -m backend.scripts.ingest_market --crop-id crop_tomato --state Karnataka --limit 500
    OGD_API_KEY=... python -m backend.scripts.ingest_market --state Karnataka --district Kolar --limit 1000

All ingestion goes through MarketIngestionService so CLI and admin API share one implementation.
"""
from __future__ import annotations

import argparse
import json
import sys

from backend.app.database.init_db import init_db
from backend.app.database.session import SessionLocal
from backend.app.services.market_ingestion_service import MarketIngestionService


def main() -> int:
    parser = argparse.ArgumentParser(description="Ingest real Agmarknet/OGD mandi prices.")
    parser.add_argument("--crop-id", default=None)
    parser.add_argument("--state", default=None)
    parser.add_argument("--district", default=None)
    parser.add_argument("--commodity", default=None)
    parser.add_argument("--limit", type=int, default=500)
    parser.add_argument("--pages", type=int, default=4)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    init_db()
    db = SessionLocal()
    try:
        try:
            run = MarketIngestionService.ingest(
                db,
                trigger="cli",
                crop_id=args.crop_id,
                state=args.state,
                district=args.district,
                commodity=args.commodity,
                page_size=args.limit,
                max_pages=args.pages,
                dry_run=args.dry_run,
            )
        except (ValueError, RuntimeError) as exc:
            print(f"ERROR: {exc}")
            return 2
        print(json.dumps({
            "run_id": run.id,
            "status": str(run.status),
            "fetched": run.records_fetched,
            "inserted": run.records_inserted,
            "duplicates": run.duplicate_records,
            "rejected": run.rejected_records,
            "failed_requests": run.failed_requests,
            "latest_observation": run.latest_observation_date,
            "message": run.message,
            "error": run.error_message,
        }, indent=2))
        return 0 if run.status.value == "success" else 3
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
