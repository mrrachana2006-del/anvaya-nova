"""Phase 2 â€” official market ingestion and analysis."""
from __future__ import annotations

from datetime import date, timedelta

import pytest


def test_validate_good_record():
    from backend.app.services.market_ingestion_service import validate_record
    record = {
        "state": "Karnataka", "district": "Kolar", "market": "Kolar APMC",
        "commodity": "Tomato", "variety": "Hybrid", "arrival_date": "17/11/2026",
        "min_price": "2000", "max_price": "2500", "modal_price": "2300", "arrivals_qtl": "100",
    }
    item, flags = validate_record(record, "crop_tomato")
    assert item is not None
    assert item["arrival_date"] == "2026-11-17"
    assert item["modal_price"] == 2300
    assert flags == []


@pytest.mark.parametrize("mutation", [
    {"modal_price": "-5"},
    {"modal_price": ""},
    {"arrival_date": ""},
    {"arrival_date": "not-a-date"},
    {"state": ""},
])
def test_validate_rejects_bad_records(mutation):
    from backend.app.services.market_ingestion_service import validate_record
    record = {
        "state": "Karnataka", "district": "Kolar", "market": "Kolar APMC",
        "commodity": "Tomato", "variety": "Hybrid", "arrival_date": "17/11/2026",
        "min_price": "2000", "max_price": "2500", "modal_price": "2300",
    }
    record.update(mutation)
    item, _ = validate_record(record, "crop_tomato")
    assert item is None


def test_crop_commodity_mapping():
    from backend.app.services.market_ingestion_service import commodity_matches, normalise_crop
    assert commodity_matches("Wheat", "crop_wheat")
    assert not commodity_matches("Tomato", "crop_wheat")
    assert normalise_crop("crop_unknown") == []


def test_quality_flags_not_silently_changed():
    from backend.app.services.market_ingestion_service import validate_record
    record = {
        "state": "Karnataka", "district": "Kolar", "market": "Kolar APMC",
        "commodity": "Tomato", "variety": "Hybrid", "arrival_date": "17/11/2026",
        "min_price": "3000", "max_price": "1000", "modal_price": "2300",
    }
    item, flags = validate_record(record, "crop_tomato")
    assert item is not None
    assert item["min_price"] == 3000
    assert "min_above_modal" in flags
    assert "max_below_modal" in flags


def test_duplicate_prevention_and_run_tracking(db, monkeypatch):
    from backend.app.services import market_ingestion_service as mis
    from backend.app.database.models import MarketRecordModel

    sample = [{
        "state": "Karnataka", "district": "Kolar", "market": "Kolar APMC",
        "commodity": "Tomato", "variety": "Hybrid", "arrival_date": "17/11/2026",
        "min_price": "2000", "max_price": "2500", "modal_price": "2300", "arrivals_qtl": "100",
    }]
    monkeypatch.setattr(mis, "fetch_page", lambda *a, **k: sample)
    monkeypatch.setattr(mis.settings, "OGD_API_KEY", "test-key")

    run1 = mis.MarketIngestionService.ingest(db, trigger="manual", crop_id="crop_tomato")
    assert run1.status.value == "success"
    assert run1.records_inserted == 1
    assert db.query(MarketRecordModel).count() >= 1

    run2 = mis.MarketIngestionService.ingest(db, trigger="manual", crop_id="crop_tomato")
    assert run2.duplicate_records == 1
    assert run2.records_inserted == 0


def test_missing_api_key(db, monkeypatch):
    from backend.app.services import market_ingestion_service as mis
    monkeypatch.setattr(mis.settings, "OGD_API_KEY", "")
    with pytest.raises(ValueError, match="OGD_API_KEY"):
        mis.MarketIngestionService.ingest(db)


def test_overlap_prevention(db, monkeypatch):
    from backend.app.services import market_ingestion_service as mis
    monkeypatch.setattr(mis.settings, "OGD_API_KEY", "test-key")
    from backend.app.database.domain.market import MarketIngestionRun
    from backend.app.database.domain.enums import IngestionStatus
    from datetime import datetime, timezone
    db.add(MarketIngestionRun(started_at=datetime.now(timezone.utc), status=IngestionStatus.RUNNING))
    db.commit()
    with pytest.raises(RuntimeError, match="already in progress"):
        mis.MarketIngestionService.ingest(db)


def test_comparison_and_trend(client, db):
    from backend.app.database.models import MarketRecordModel
    today = date.today()
    for i in range(2):
        db.add(MarketRecordModel(
            state="Karnataka", district="Kolar", market=f"Mandi{i}", commodity="Tomato",
            variety="Hybrid", arrival_date=(today - timedelta(days=i)).isoformat(),
            min_price=100, max_price=300, modal_price=200 + i, arrivals_qtl=1,
            source_name="Agmarknet", source_url="https://api.data.gov.in",
            collected_at="2026-11-18", provenance_type="REAL_DATA", verification_status="VERIFIED_OFFICIAL",
        ))
    db.commit()
    comparison = client.get("/api/v1/market/comparison?commodity=Tomato")
    assert comparison.status_code == 200
    assert comparison.json()["market_count"] >= 2
    trend = client.get("/api/v1/market/trend-window?commodity=Tomato&days=7")
    assert trend.status_code == 200
    assert len(trend.json()["points"]) >= 2


def test_invalid_trend_window(client):
    response = client.get("/api/v1/market/trend-window?commodity=Tomato&days=5")
    assert response.status_code == 422


def test_admin_only_ingestion(client, farmer_account):
    response = client.post("/api/v1/market/ingest", json={}, headers=farmer_account["headers"])
    assert response.status_code == 403


def test_kpi_summary_uses_shared_mapping_and_date(client, db):
    from backend.app.database.models import MarketRecordModel
    from datetime import date
    today = date.today().isoformat()
    db.add(MarketRecordModel(
        state="Karnataka", district="Kolar", market="Kolar APMC", commodity="Tomato",
        variety="Hybrid", arrival_date=today, min_price=100, max_price=300, modal_price=200,
        arrivals_qtl=0, source_name="Agmarknet", source_url="https://api.data.gov.in",
        collected_at="2026-11-19", provenance_type="REAL_DATA", verification_status="VERIFIED_OFFICIAL",
    ))
    db.add(MarketRecordModel(
        state="Karnataka", district="Kolar", market="Kolar APMC", commodity="Tomato",
        variety="Hybrid", arrival_date="01/01/2020", min_price=1, max_price=2, modal_price=1,
        arrivals_qtl=0, source_name="Agmarknet", source_url="https://api.data.gov.in",
        collected_at="2026-11-19", provenance_type="REAL_DATA", verification_status="VERIFIED_OFFICIAL",
    ))
    db.add(MarketRecordModel(
        state="Karnataka", district="Kolar", market="Kolar APMC", commodity="Tomato",
        variety="Hybrid", arrival_date=today, min_price=0, max_price=0, modal_price=0,
        arrivals_qtl=0, source_name="Agmarknet", source_url="https://api.data.gov.in",
        collected_at="2026-11-19", provenance_type="REAL_DATA", verification_status="VERIFIED_OFFICIAL",
    ))
    db.commit()
    resp = client.get("/api/v1/market/kpi-summary?crop_id=crop_tomato&state=Karnataka&district=Kolar")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["observation_date"] == today
    assert body["primary"]["modal_price"] == 200
    assert body["band_min_price"] == 100
    assert body["band_max_price"] == 300
    assert body["highest"]["same_observation_date"] is True
    assert "not guaranteed farmer revenue" in body["disclaimer"]
