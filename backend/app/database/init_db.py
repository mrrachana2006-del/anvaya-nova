"""
Database Table Creation & Reference Seeding

The full platform schema is registered through ``backend.app.database.domain`` before
``Base.metadata.create_all`` runs. The seeder is idempotent, so restarting the API never
duplicates or overwrites reference data.
"""
import logging

from sqlalchemy.orm import Session

import backend.app.database.domain  # noqa: F401  (import registers every table on Base.metadata)
from backend.app.database.models import (  # noqa: F401  (explicit for clarity / linters)
    CropModel,
    DataSourceMetadataModel,
    GradingStandardModel,
)
from backend.app.database.seed.reference import seed_reference_data
from backend.app.database.session import Base, SessionLocal, engine

logger = logging.getLogger("anvaya_nova_db")


def init_db() -> None:
    """Create any missing tables and load reference data if not already present."""
    Base.metadata.create_all(bind=engine)

    db: Session = SessionLocal()
    try:
        summary = seed_reference_data(db)
        logger.info("Reference seeding summary: %s", summary)
    finally:
        db.close()
