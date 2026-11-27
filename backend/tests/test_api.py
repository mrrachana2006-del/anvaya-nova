"""
Automated Test Suite for ANVAYA NOVA FastAPI Backend
Tests all endpoints, services, database models, and error handling.
"""
import sys
from pathlib import Path

# Ensure project root is in sys.path regardless of execution working directory
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pytest  # type: ignore
from fastapi import HTTPException  # type: ignore
from backend.app.config import settings
from backend.app.database.session import SessionLocal
from backend.app.database.init_db import init_db
from backend.app.database.models import ( 
    CropModel,
    GradingStandardModel,
    MarketRecordModel,
    DataSourceMetadataModel
)
from backend.app.main import root, app
from backend.app.routes.health import get_health
from backend.app.routes.crops import list_crops, get_crop_details
from backend.app.routes.grading import get_grading_standards
from backend.app.routes.market import get_market_status, get_market_prices

@pytest.fixture(scope="session")
def db_session():
    """Initializes SQLite database tables, seeds reference catalogs, and yields session."""
    init_db()
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def test_root_endpoint():
    """Verifies service root navigation."""
    res = root()
    assert res["service"] == settings.PROJECT_NAME
    assert res["status"] == "operational"
    assert res["version"] == settings.VERSION

def test_health_endpoint(db_session):
    """Verifies health diagnostics and database connectivity."""
    res = get_health(db=db_session)
    assert res["status"] == "healthy"
    assert res["version"] == settings.VERSION
    assert res["database"] == "connected"
    assert "timestamp" in res

def test_crops_listing():
    """Verifies multi-crop catalog listing all 11 registered crops (9 original + ragi + ginger)."""
    res = list_crops()
    assert res.total_crops == 11
    
    crop_ids = [c.crop_id for c in res.crops]
    assert "crop_tomato" in crop_ids
    assert "crop_rice" in crop_ids
    assert "crop_wheat" in crop_ids
    assert "crop_maize" in crop_ids
    assert "crop_apple" in crop_ids
    assert "crop_banana" in crop_ids
    assert "crop_mango" in crop_ids
    assert "crop_potato" in crop_ids
    assert "crop_onion" in crop_ids

def test_crop_details_tomato():
    """Verifies detailed specifications for Tomato with dual classification."""
    crop = get_crop_details("crop_tomato")
    assert crop.crop_id == "crop_tomato"
    assert crop.common_name == "Tomato"
    assert crop.scientific_name == "Solanum lycopersicum"
    assert "Fruit" in crop.crop_category.botanical_classification
    assert "Vegetable" in crop.crop_category.commercial_classification
    assert crop.provenance_type == "REAL_DATA"
    assert crop.verification_status == "VERIFIED_RESEARCH"
    assert "visual_attributes" in crop.available_quality_attributes
    assert "physical_sensor_attributes" in crop.available_quality_attributes
    assert "chemical_lab_attributes" in crop.available_quality_attributes

def test_crop_details_without_prefix():
    """Verifies crop lookup works when crop_ prefix is omitted."""
    crop = get_crop_details("tomato")
    assert crop.crop_id == "crop_tomato"

def test_crop_details_not_found():
    """Verifies 404 response with clear message for unknown crop ID."""
    with pytest.raises(HTTPException) as exc_info:
        get_crop_details("crop_dragonfruit_invalid")
    assert exc_info.value.status_code == 404
    assert "not found" in exc_info.value.detail.lower()

def test_grading_standards_tomato():
    """Verifies retrieval of grading standards for tomato."""
    grading = get_grading_standards("crop_tomato")
    assert grading.crop_id == "crop_tomato"
    assert grading.total_standards >= 3
    
    types = [s.standard_type for s in grading.standards]
    assert "OFFICIAL_STATUTORY" in types
    assert "RESEARCH_REFERENCE" in types
    assert "PROJECT_EXPERIMENTAL" in types
    
    # Check statutory AGMARK standard attributes
    statutory = next(s for s in grading.standards if s.standard_type == "OFFICIAL_STATUTORY")
    assert "DMI" in statutory.governing_body or "Directorate of Marketing" in statutory.governing_body
    assert statutory.provenance_type == "REAL_DATA"
    assert statutory.verification_status == "VERIFIED_OFFICIAL"

def test_grading_standards_invalid_crop():
    """Verifies 404 for grading lookup of non-existent crop."""
    with pytest.raises(HTTPException) as exc_info:
        get_grading_standards("invalid_crop_xyz")
    assert exc_info.value.status_code == 404

def test_market_status(db_session):
    """Verifies Agmarknet/OGD market status endpoint."""
    status_resp = get_market_status(db=db_session)
    assert status_resp.resource_id == "9ef84268-d588-465a-a308-a864a43d0070"
    assert status_resp.verification_status == "VERIFIED_OFFICIAL"
    assert status_resp.provenance_type == "REAL_DATA"
    assert "zero synthetic or fabricated" in status_resp.notice.lower()

def test_market_prices_empty_guardrail(db_session):
    """Verifies that market prices endpoint returns an empty result when no live records exist, never fabricating data."""
    prices_resp = get_market_prices(commodity="NonExistentCommodityXYZ", db=db_session)
    assert prices_resp.total_records == 0
    assert prices_resp.data == []
    assert "no verified market price records" in prices_resp.message.lower()
    assert "synthetic or mock market prices are never generated" in prices_resp.notice.lower()

def test_cors_configuration():
    """Verifies CORS origins include local frontend ports."""
    assert "http://localhost:3000" in settings.CORS_ORIGINS
    assert "http://localhost:5173" in settings.CORS_ORIGINS

def test_database_persistence(db_session):
    """Verifies SQLite tables are seeded with reference data and zero fake market records."""
    crop_count = db_session.query(CropModel).count()
    assert crop_count == 11
    
    standard_count = db_session.query(GradingStandardModel).count()
    assert standard_count >= 3
    
    meta_count = db_session.query(DataSourceMetadataModel).count()
    assert meta_count >= 1
    
    # Market records are only ever created via authenticated Agmarknet/OGD ingestion
    # or an explicit admin CSV import — never seeded as fabricated data.
    # Distinguish genuine imported records from fabricated ones via source metadata.
    market_count = db_session.query(MarketRecordModel).count()
    if market_count > 0:
        fabricated = db_session.query(MarketRecordModel).filter(
            (MarketRecordModel.source_name.is_(None)) |
            (MarketRecordModel.source_name == "") |
            (MarketRecordModel.provenance_type != "REAL_DATA")
        ).count()
        assert fabricated == 0, "Fabricated market records detected"

if __name__ == "__main__":
    sys.exit(pytest.main(["-v", __file__]))

