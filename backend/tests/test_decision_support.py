"""Phase 4 â€” decision support advisory tests."""
import pytest

CROPS = ["crop_wheat", "crop_rice", "crop_maize", "crop_ragi", "crop_tomato",
         "crop_potato", "crop_onion", "crop_ginger", "crop_mango", "crop_banana", "crop_apple"]
BASE = "/api/v1/decision-support"


def test_storage_advisor_all_crops(client, farmer_account):
    h = farmer_account["headers"]
    for cid in CROPS:
        r = client.get(f"{BASE}/storage/{cid}", headers=h)
        assert r.status_code == 200, (cid, r.text)
        body = r.json()
        assert body["crop_id"] == cid
        assert isinstance(body["pending_fields"], list)


def test_storage_advisor_does_not_flag_verified_temperature_as_pending(client, farmer_account):
    body = client.get(f"{BASE}/storage/crop_tomato", headers=farmer_account["headers"]).json()
    assert body["verification_status"] == "VERIFIED_RESEARCH"
    assert body["temperature_parameters"]
    assert "temperature_c" not in body["pending_fields"]
    assert "relative_humidity_pct" not in body["pending_fields"]
    assert "storage_duration_days" in body["pending_fields"]


def test_harvesting_advisor_pending_for_all(client, farmer_account):
    h = farmer_account["headers"]
    for cid in CROPS:
        body = client.get(f"{BASE}/harvesting/{cid}", headers=h).json()
        assert body["verification_status"] == "PENDING_VERIFICATION"
        assert "maturity_indicators" in body["pending_fields"]


def test_unknown_crop_404(client, farmer_account):
    h = farmer_account["headers"]
    for path in ["/storage/crop_unknown", "/harvesting/crop_unknown", "/value-addition/crop_unknown"]:
        assert client.get(BASE + path, headers=h).status_code == 404


def test_quality_decision_without_analysis(client, farmer_account):
    r = client.get(f"{BASE}/quality/crop_tomato", headers=farmer_account["headers"])
    assert r.status_code == 200
    body = r.json()
    assert body["analysis_id"] is None
    assert "RGB images cannot determine" in body["internal_quality_note"]


def test_quality_decision_rejects_others_analysis(client, db, farmer_account):
    from backend.app.core.security import hash_password
    from backend.app.database.domain.agriculture import QualityAnalysis
    from backend.app.database.domain.enums import AnalysisSource, AnalysisStatus
    from backend.app.database.domain.identity import FarmerProfile, User
    import uuid

    email = f"qual_{uuid.uuid4().hex[:8]}@example.com"
    user = User(email=email, password_hash=hash_password("Pass1234"), role="farmer",
                full_name="Other", is_active=True, is_verified=True)
    db.add(user); db.commit(); db.refresh(user)
    profile = FarmerProfile(user_id=user.id, farmer_code=f"FP-TEST-{uuid.uuid4().hex[:6]}", state="KA", district="Kolar")
    db.add(profile); db.commit(); db.refresh(profile)
    analysis = QualityAnalysis(
        analysis_code="QA-TEST-P4", farmer_id=profile.id, crop_id="crop_tomato",
        source=AnalysisSource.AI_TOMATO, status=AnalysisStatus.COMPLETED,
        detection_count=1, grade_a_count=1,
    )
    db.add(analysis); db.commit(); db.refresh(analysis)
    r = client.get(f"{BASE}/quality/crop_tomato?analysis_id={analysis.id}", headers=farmer_account["headers"])
    assert r.status_code == 404


def test_value_addition_advisor(client, farmer_account):
    h = farmer_account["headers"]
    tomato = client.get(f"{BASE}/value-addition/crop_tomato", headers=h).json()
    assert tomato["products"]
    assert any("conversion_ratio" in f for f in tomato["pending_fields"])
    wheat = client.get(f"{BASE}/value-addition/crop_wheat", headers=h).json()
    assert wheat["verification_status"] == "PENDING_VERIFICATION"
    assert all(p["conversion_ratio"] is None for p in wheat["products"])


def test_industry_advisor_honest_empty(client, farmer_account):
    body = client.get(f"{BASE}/industries/crop_tomato", headers=farmer_account["headers"]).json()
    assert body["verified_industry_count"] == 0
    assert "No verified industries" in body["message"]


def test_profit_comparison_uses_real_market_and_flags_missing(client, farmer_account):
    h = farmer_account["headers"]
    payload = {"quantity_kg": 100, "state": "Karnataka"}
    body = client.post(f"{BASE}/profit-comparison/crop_tomato", json=payload, headers=h).json()
    assert body["raw_sale"]["status"] in ("ESTIMATED", "INSUFFICIENT_DATA")
    if body["raw_sale"]["status"] == "ESTIMATED":
        raw = body["raw_sale"]
        assert raw["gross_revenue"] > 0
        # AGMARKNET publishes INR/quintal; the comparison must convert to INR/kg.
        assert raw["price_per_kg"] == round(raw["market_modal_price_per_quintal"] / 100.0, 2)
        assert raw["gross_revenue"] == round(100 * raw["price_per_kg"], 2)
        assert body["unit"] == "INR"
        assert "INR/quintal" in body["price_basis"]
    else:
        assert "current_verified_mandi_price" in body["missing_information"]
    assert "transport_cost_total" in body["missing_information"]
    assert body["storage"]["status"] == "INSUFFICIENT_DATA"
    assert body["value_addition"]["status"] == "INSUFFICIENT_DATA"
    assert "expected_future_price_per_kg" in body["missing_information"]
    assert "not guaranteed profit" in body["disclaimer"]


def _kpi_model(modal_price: float):
    from backend.app.schemas.market import MarketKpiHighest, MarketKpiPrimary, MarketKpiSummary

    return MarketKpiSummary(
        crop_id="crop_tomato",
        crop_name="Tomato",
        commodity="Tomato",
        observation_date="2026-11-18",
        primary=MarketKpiPrimary(market="Test Market", modal_price=modal_price),
        comparable_market_count=1,
        highest=MarketKpiHighest(
            market="Test Market", modal_price=modal_price,
            difference_vs_primary=0.0, same_observation_date=True,
        ),
        disclaimer="test fixture",
    )


def test_profit_comparison_converts_quintal_to_kg(monkeypatch):
    from backend.app.services import decision_support_service as dss

    monkeypatch.setattr(
        dss.MarketService, "get_kpi_summary",
        staticmethod(lambda db, crop_id, state=None: _kpi_model(2000.0)),
    )
    out = dss.DecisionSupportService.profit_comparison(
        None, "crop_tomato", 100,
        transport_cost_total=50, handling_cost_total=10, packaging_cost_total=10,
    )
    raw = out["raw_sale"]
    assert raw["market_modal_price_per_quintal"] == 2000.0
    assert raw["price_per_kg"] == 20.0
    assert raw["gross_revenue"] == 2000.0
    assert raw["expenses"] == 70.0
    assert raw["estimated_net"] == 1930.0
    assert raw["market_context"]["market"] == "Test Market"
    assert out["unit"] == "INR"


def test_profit_comparison_storage_and_value_addition_arithmetic(monkeypatch):
    from backend.app.services import decision_support_service as dss

    monkeypatch.setattr(
        dss.MarketService, "get_kpi_summary",
        staticmethod(lambda db, crop_id, state=None: _kpi_model(2000.0)),
    )
    out = dss.DecisionSupportService.profit_comparison(
        None, "crop_tomato", 100,
        storage_cost_total=100, handling_cost_total=10, packaging_cost_total=10,
        processing_cost_total=200, expected_future_price_per_kg=25.0,
        conversion_ratio=0.5, value_addition_selling_price_per_kg=80.0,
        transport_cost_total=50,
    )
    assert out["storage"]["gross_revenue"] == 2500.0
    assert out["storage"]["expenses"] == 170.0
    assert out["storage"]["estimated_net"] == 2330.0
    assert out["value_addition"]["finished_quantity_kg"] == 50.0
    assert out["value_addition"]["gross_revenue"] == 4000.0
    assert out["value_addition"]["expenses"] == 270.0
    assert out["value_addition"]["estimated_net"] == 3730.0
    assert out["missing_information"] == []


def test_profit_comparison_validation(client, farmer_account):
    r = client.post(f"{BASE}/profit-comparison/crop_tomato", json={"quantity_kg": -1}, headers=farmer_account["headers"])
    assert r.status_code == 422


def test_unauthenticated_rejected(client):
    for path in ["/storage/crop_tomato", "/harvesting/crop_tomato"]:
        assert client.get(BASE + path).status_code in (401, 403)
