"""Phase 4 final acceptance audit — six-module Decision Advisor.

These tests verify the acceptance criteria rather than re-implementing the modules.
They are additive and run against the isolated test database created by conftest.py.
"""
from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone

import pytest

CROPS = [
    "crop_wheat", "crop_rice", "crop_maize", "crop_ragi", "crop_tomato",
    "crop_potato", "crop_onion", "crop_ginger", "crop_mango", "crop_banana", "crop_apple",
]
OTHER_CROPS = [c for c in CROPS if c != "crop_tomato"]
BASE = "/api/v1/decision-support"


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def _profile_id(db, user_id: int) -> int:
    from backend.app.database.domain.identity import FarmerProfile

    profile = db.query(FarmerProfile).filter(FarmerProfile.user_id == user_id).first()
    assert profile is not None
    return profile.id


def _analysis(db, farmer_id: int, *, crop_id="crop_tomato", code=None, a=1, b=2, c=3, r=4,
              source=None, created_at=None):
    from backend.app.database.domain.agriculture import QualityAnalysis
    from backend.app.database.domain.enums import AnalysisSource, AnalysisStatus

    analysis = QualityAnalysis(
        analysis_code=code or f"QA-AUDIT-{uuid.uuid4().hex[:12]}",
        farmer_id=farmer_id,
        crop_id=crop_id,
        source=source or AnalysisSource.AI_TOMATO,
        status=AnalysisStatus.COMPLETED,
        detection_count=a + b + c + r,
        grade_a_count=a,
        grade_b_count=b,
        grade_c_count=c,
        reject_count=r,
    )
    if created_at is not None:
        analysis.created_at = created_at
    db.add(analysis)
    db.commit()
    db.refresh(analysis)
    return analysis


def _admin_headers(client, db):
    from backend.app.core.security import hash_password
    from backend.app.database.domain.enums import UserRole
    from backend.app.database.domain.identity import User

    email = f"audit_admin_{uuid.uuid4().hex[:8]}@example.com"
    user = User(
        email=email,
        password_hash=hash_password("AdminPass1"),
        role=UserRole.ADMIN,
        full_name="Audit Admin",
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.commit()
    login = client.post("/api/v1/auth/login", json={"email": email, "password": "AdminPass1"})
    assert login.status_code == 200, login.text
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def _make_industry(db, *, name, verification, data_origin, active=True):
    from backend.app.core.security import hash_password
    from backend.app.database.domain.enums import (
        IndustryCategory, UserRole, VerificationStatus,
    )
    from backend.app.database.domain.identity import BuyerProfile, Industry, User

    suffix = uuid.uuid4().hex[:10]
    user = User(
        email=f"audit_buyer_{suffix}@example.com",
        password_hash=hash_password("BuyerPass1"),
        role=UserRole.BUYER,
        full_name="Audit Buyer",
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    profile = BuyerProfile(
        user_id=user.id,
        buyer_code=f"BUY-AUD-{suffix}",
        organization_name=f"Audit Org {suffix}",
        is_approved=True,
    )
    db.add(profile)
    db.commit()
    db.refresh(profile)
    industry = Industry(
        buyer_id=profile.id,
        industry_name=name,
        category=IndustryCategory.FOOD_PROCESSING,
        state="Karnataka",
        district="Kolar",
        processing_purpose="Tomato puree",
        pickup_available=True,
        data_origin=data_origin,
        verification=verification,
        is_active=active,
    )
    db.add(industry)
    db.commit()
    db.refresh(industry)
    return industry


def _make_requirement(db, industry, *, crop_id="crop_tomato", valid_to=None, active=True):
    from backend.app.database.domain.enums import RequirementStatus
    from backend.app.database.domain.identity import IndustryRequirement

    req = IndustryRequirement(
        industry_id=industry.id,
        crop_id=crop_id,
        required_grades="A,B",
        min_quantity_kg=100,
        max_quantity_kg=5000,
        offered_price_per_kg=30,
        preferred_state="Karnataka",
        preferred_district="Kolar",
        processing_purpose="Puree",
        valid_to=valid_to,
        is_active=active,
        status=RequirementStatus.PUBLISHED if active else RequirementStatus.CLOSED,
    )
    db.add(req)
    db.commit()
    db.refresh(req)
    return req


def _kpi_model(modal_price: float):
    from backend.app.schemas.market import MarketKpiHighest, MarketKpiPrimary, MarketKpiSummary

    return MarketKpiSummary(
        crop_id="crop_tomato",
        crop_name="Tomato",
        commodity="Tomato",
        observation_date="2026-11-18",
        primary=MarketKpiPrimary(
            market="Ramanagara APMC",
            district="Bengaluru South",
            state="Karnataka",
            source_name="Agmarknet (OGD India)",
            modal_price=modal_price,
        ),
        comparable_market_count=1,
        highest=MarketKpiHighest(
            market="Ramanagara APMC",
            modal_price=modal_price,
            difference_vs_primary=0.0,
            same_observation_date=True,
        ),
        disclaimer="test fixture",
    )


# --------------------------------------------------------------------------- #
# 1. Storage Advisor
# --------------------------------------------------------------------------- #
def test_storage_tomato_verified_values_and_missing_duration(client, farmer_account):
    body = client.get(f"{BASE}/storage/crop_tomato", headers=farmer_account["headers"]).json()

    assert body["crop_id"] == "crop_tomato"
    assert body["crop_name"]
    assert body["verification_status"] == "VERIFIED_RESEARCH"

    temperatures = [
        p["value"] for p in body["temperature_parameters"]
        if str(p.get("parameter", "")).lower() == "temperature"
    ]
    assert temperatures == [13.0, 12.5, 11.0, 21.0]
    assert body["relative_humidity_percent"] == 90.0
    assert body["storage_duration_days"] is None

    pending = set(body["pending_fields"])
    assert "temperature_c" not in pending
    assert "relative_humidity_pct" not in pending
    assert "storage_duration_days" in pending
    assert "ventilation" in pending
    assert "packaging" in pending
    assert body["sources"], "verified tomato storage must carry sources"
    assert body["risks"], "verified tomato storage must carry risks"
    assert body["farmer_records"] == [] or isinstance(body["farmer_records"], list)


def test_storage_other_crops_pending_without_numeric_recommendations(client, farmer_account):
    h = farmer_account["headers"]
    for cid in OTHER_CROPS:
        body = client.get(f"{BASE}/storage/{cid}", headers=h).json()
        assert body["crop_id"] == cid
        assert body["crop_name"]
        assert body["verification_status"] == "PENDING_VERIFICATION"
        assert body["temperature_parameters"] == []
        assert body["relative_humidity_percent"] is None
        assert body["storage_duration_days"] is None
        assert body["sources"] == []
        pending = set(body["pending_fields"])
        assert {
            "temperature_c", "relative_humidity_pct", "storage_duration_days",
            "ventilation", "packaging",
        } <= pending


# --------------------------------------------------------------------------- #
# 2. Harvesting Advisor
# --------------------------------------------------------------------------- #
def test_harvesting_all_crops_pending_without_fabricated_guidance(client, farmer_account):
    h = farmer_account["headers"]
    for cid in CROPS:
        body = client.get(f"{BASE}/harvesting/{cid}", headers=h).json()
        assert body["crop_id"] == cid
        assert body["crop_name"]
        assert body["verification_status"] == "PENDING_VERIFICATION"
        assert body["maturity_indicators"] == []
        assert body["methods"] == []
        assert body["precautions"] == []
        assert body["initial_handling"] == []
        assert body["sources"] == []
        assert {
            "maturity_indicators", "methods", "precautions", "initial_handling",
        } <= set(body["pending_fields"])


# --------------------------------------------------------------------------- #
# 3. Quality Decision
# --------------------------------------------------------------------------- #
def test_quality_no_analysis_honest_empty_state(client, farmer_account):
    body = client.get(f"{BASE}/quality/crop_tomato", headers=farmer_account["headers"]).json()
    assert body["analysis_id"] is None
    assert body["analysis_code"] is None
    assert body["grade_counts"] == {}
    assert body["grade_source_label"] == "No grade available"
    assert "RGB images cannot determine" in body["internal_quality_note"]
    assert "Experimental" not in body["grade_source_label"]


def test_quality_returns_own_analysis_with_counts(client, db, farmer_account):
    farmer_id = _profile_id(db, farmer_account["user"]["id"])
    analysis = _analysis(db, farmer_id, a=2, b=3, c=4, r=5)

    body = client.get(
        f"{BASE}/quality/crop_tomato?analysis_id={analysis.id}",
        headers=farmer_account["headers"],
    ).json()

    assert body["analysis_id"] == analysis.id
    assert body["analysis_code"] == analysis.analysis_code
    assert body["grade_counts"] == {"A": 2, "B": 3, "C": 4, "reject": 5}
    assert body["source"] == "ai_tomato"
    assert "Experimental AI grade" in body["grade_source_label"]
    assert "not AGMARK certification" in " ".join(body["advice"])
    assert body["provenance"] == "ESTIMATE"


def test_quality_latest_analysis_is_auto_linked(client, db, farmer_account):
    farmer_id = _profile_id(db, farmer_account["user"]["id"])
    now = datetime.now(timezone.utc)
    older = _analysis(db, farmer_id, code=f"QA-OLD-{uuid.uuid4().hex[:8]}", a=9, b=0, c=0, r=0,
                      created_at=now - timedelta(hours=2))
    newer = _analysis(db, farmer_id, code=f"QA-NEW-{uuid.uuid4().hex[:8]}", a=0, b=0, c=7, r=1,
                      created_at=now)

    body = client.get(f"{BASE}/quality/crop_tomato", headers=farmer_account["headers"]).json()
    assert body["analysis_id"] == newer.id
    assert body["analysis_code"] == newer.analysis_code
    assert body["grade_counts"] == {"A": 0, "B": 0, "C": 7, "reject": 1}
    assert body["analysis_id"] != older.id


def test_quality_rejects_other_farmers_analysis_and_does_not_leak(client, db, farmer_account):
    # A second farmer with their own tomato analysis.
    email = f"audit_other_{uuid.uuid4().hex[:8]}@example.com"
    reg = client.post("/api/v1/auth/register/farmer", json={
        "email": email,
        "password": "FarmerPass1",
        "full_name": "Other Farmer",
        "phone": None,
        "state": "Karnataka",
        "district": "Kolar",
        "crop_ids": ["crop_tomato"],
    })
    assert reg.status_code == 201, reg.text
    other_user_id = reg.json()["user"]["id"]
    other_farmer_id = _profile_id(db, other_user_id)
    other = _analysis(db, other_farmer_id, a=11, b=12, c=13, r=14)

    # Explicit id from another farmer is rejected.
    r = client.get(
        f"{BASE}/quality/crop_tomato?analysis_id={other.id}",
        headers=farmer_account["headers"],
    )
    assert r.status_code == 404

    # Latest auto-link must not leak the other farmer's analysis.
    body = client.get(f"{BASE}/quality/crop_tomato", headers=farmer_account["headers"]).json()
    assert body["analysis_id"] is None
    assert body["grade_counts"] == {}


def test_quality_rejects_analysis_from_a_different_crop(client, db, farmer_account):
    farmer_id = _profile_id(db, farmer_account["user"]["id"])
    tomato = _analysis(db, farmer_id, crop_id="crop_tomato", a=1, b=0, c=0, r=0)

    r = client.get(
        f"{BASE}/quality/crop_wheat?analysis_id={tomato.id}",
        headers=farmer_account["headers"],
    )
    assert r.status_code == 404


def test_quality_buyer_admin_and_anonymous_are_forbidden(client, db, farmer_account, buyer_account):
    admin = _admin_headers(client, db)
    for headers in (buyer_account["headers"], admin):
        r = client.get(f"{BASE}/quality/crop_tomato", headers=headers)
        assert r.status_code == 403

    r = client.get(f"{BASE}/quality/crop_tomato")
    assert r.status_code in (401, 403)


# --------------------------------------------------------------------------- #
# 4. Value Addition
# --------------------------------------------------------------------------- #
def test_value_addition_tomato_verified_products_keep_ratios_unavailable(client, farmer_account):
    body = client.get(f"{BASE}/value-addition/crop_tomato", headers=farmer_account["headers"]).json()

    assert body["crop_id"] == "crop_tomato"
    assert body["crop_name"]
    assert body["verification_status"] == "VERIFIED_OFFICIAL"
    assert len(body["products"]) == 5
    assert {p["product_name"] for p in body["products"]} == {
        "Puree", "Paste", "Ketchup", "Powder", "Dehydrated tomato",
    }
    for product in body["products"]:
        assert product["verification_status"] == "VERIFIED_OFFICIAL"
        assert product["conversion_ratio"] is None
        assert product["processing_cost"] is None
    assert {"conversion_ratio", "processing_cost", "processing_steps", "equipment"} <= set(
        body["pending_fields"]
    )
    assert body["calculator_available"] is True
    assert "invented" in body["disclaimer"]


def test_value_addition_other_crops_do_not_claim_verification(client, farmer_account):
    h = farmer_account["headers"]
    for cid in OTHER_CROPS:
        body = client.get(f"{BASE}/value-addition/{cid}", headers=h).json()
        assert body["crop_id"] == cid
        assert body["crop_name"]
        assert body["verification_status"] == "PENDING_VERIFICATION"
        assert body["products"], f"{cid} should still list research-target products"
        for product in body["products"]:
            assert product["verification_status"] == "PENDING_VERIFICATION"
            assert product["conversion_ratio"] is None
            assert product["processing_cost"] is None
        assert "conversion_ratio" in body["pending_fields"]
        assert "processing_cost" in body["pending_fields"]


# --------------------------------------------------------------------------- #
# 5. Industry Matching
# --------------------------------------------------------------------------- #
def test_industry_matching_only_uses_verified_active_non_demo_requirements(client, db, farmer_account):
    from backend.app.database.domain.enums import DataOrigin, VerificationStatus

    suffix = uuid.uuid4().hex[:8]
    verified_name = f"Audit Verified {suffix}"
    demo_name = f"[DEMO] Audit Demo {suffix}"
    pending_name = f"Audit Pending {suffix}"
    inactive_name = f"Audit Inactive {suffix}"

    verified = _make_industry(
        db, name=verified_name, verification=VerificationStatus.VERIFIED,
        data_origin=DataOrigin.USER_REGISTERED, active=True,
    )
    _make_requirement(db, verified, crop_id="crop_tomato")
    _make_requirement(db, verified, crop_id="crop_tomato",
                      valid_to=date.today() - timedelta(days=1))

    # Deliberately mark the demo row as verified to prove the advisor still excludes it.
    demo = _make_industry(
        db, name=demo_name, verification=VerificationStatus.VERIFIED,
        data_origin=DataOrigin.DEMONSTRATION, active=True,
    )
    _make_requirement(db, demo, crop_id="crop_tomato")

    pending = _make_industry(
        db, name=pending_name, verification=VerificationStatus.PENDING,
        data_origin=DataOrigin.USER_REGISTERED, active=True,
    )
    _make_requirement(db, pending, crop_id="crop_tomato")

    inactive = _make_industry(
        db, name=inactive_name, verification=VerificationStatus.VERIFIED,
        data_origin=DataOrigin.USER_REGISTERED, active=False,
    )
    _make_requirement(db, inactive, crop_id="crop_tomato")

    body = client.get(f"{BASE}/industries/crop_tomato", headers=farmer_account["headers"]).json()
    names = {m["industry_name"] for m in body["matches"]}

    assert body["verified_industry_count"] >= 1
    assert body["demonstration_industry_count"] >= 1
    assert body["active_requirements_count"] >= 1
    assert verified_name in names
    assert demo_name not in names
    assert pending_name not in names
    assert inactive_name not in names
    for match in body["matches"]:
        assert match["verification"] == "verified"
        assert match["data_origin"] != "demonstration"
        assert match["match_status"] in ("matched", "partial")
    assert "verified industry requirement match" in body["message"]

    # A requirement for a different crop must not inflate this crop's active count.
    before = body["active_requirements_count"]
    _make_requirement(db, verified, crop_id="crop_onion")
    after = client.get(
        f"{BASE}/industries/crop_tomato", headers=farmer_account["headers"]
    ).json()["active_requirements_count"]
    assert after == before

    # A crop with no verified requirement gets an explicit explanation, not invented matches.
    ginger = client.get(
        f"{BASE}/industries/crop_ginger", headers=farmer_account["headers"]
    ).json()
    assert ginger["matches"] == []
    assert ginger["active_requirements_count"] == 0
    assert (
        "no active procurement requirements for this crop" in ginger["message"]
        or "none match" in ginger["message"]
    )


def test_industry_advisor_live_empty_state_is_explicit(client, farmer_account):
    body = client.get(f"{BASE}/industries/crop_tomato", headers=farmer_account["headers"]).json()
    # This test may run after other tests that create verified industries, so accept the
    # two honest empty states and always require an explicit message.
    assert body["matches"] == [] or all(
        m["verification"] == "verified" for m in body["matches"]
    )
    assert body["message"]
    assert "not a purchase" in body["disclaimer"]


# --------------------------------------------------------------------------- #
# 6. Profit Comparison
# --------------------------------------------------------------------------- #
def test_profit_comparison_documented_100kg_tomato_example(client, farmer_account, monkeypatch):
    from backend.app.services import decision_support_service as dss

    monkeypatch.setattr(
        dss.MarketService, "get_kpi_summary",
        staticmethod(lambda db, crop_id, state=None: _kpi_model(3500.0)),
    )
    payload = {
        "quantity_kg": 100,
        "state": "Karnataka",
        "storage_cost_total": 300,
        "transport_cost_total": 200,
        "expected_future_price_per_kg": 40,
    }
    r = client.post(
        f"{BASE}/profit-comparison/crop_tomato", json=payload,
        headers=farmer_account["headers"],
    )
    assert r.status_code == 200, r.text
    body = r.json()

    assert body["unit"] == "INR"
    assert "INR/quintal" in body["price_basis"]
    assert body["observation_date"] == "2026-11-18"

    raw = body["raw_sale"]
    assert raw["status"] == "ESTIMATED"
    assert raw["market_modal_price_per_quintal"] == 3500.0
    assert raw["price_per_kg"] == 35.0
    assert raw["gross_revenue"] == 3500.0
    assert raw["expenses"] == 200.0
    assert raw["estimated_net"] == 3300.0
    assert raw["market_context"]["market"] == "Ramanagara APMC"

    storage = body["storage"]
    assert storage["status"] == "ESTIMATED"
    assert storage["gross_revenue"] == 4000.0
    assert storage["expenses"] == 500.0
    assert storage["estimated_net"] == 3500.0


def test_profit_comparison_missing_future_price(client, farmer_account, monkeypatch):
    from backend.app.services import decision_support_service as dss

    monkeypatch.setattr(
        dss.MarketService, "get_kpi_summary",
        staticmethod(lambda db, crop_id, state=None: _kpi_model(3500.0)),
    )
    body = client.post(
        f"{BASE}/profit-comparison/crop_tomato",
        json={"quantity_kg": 100, "storage_cost_total": 300, "transport_cost_total": 200},
        headers=farmer_account["headers"],
    ).json()

    assert body["storage"]["status"] == "INSUFFICIENT_DATA"
    assert "expected_future_price_per_kg" in body["missing_information"]
    assert body["raw_sale"]["status"] == "ESTIMATED"


def test_profit_comparison_missing_storage_cost_is_not_assumed_zero(client, farmer_account, monkeypatch):
    from backend.app.services import decision_support_service as dss

    monkeypatch.setattr(
        dss.MarketService, "get_kpi_summary",
        staticmethod(lambda db, crop_id, state=None: _kpi_model(3500.0)),
    )
    body = client.post(
        f"{BASE}/profit-comparison/crop_tomato",
        json={"quantity_kg": 100, "transport_cost_total": 200, "expected_future_price_per_kg": 40},
        headers=farmer_account["headers"],
    ).json()

    assert body["storage"]["status"] == "INSUFFICIENT_DATA"
    assert "storage_cost_total" in body["missing_information"]


def test_profit_comparison_missing_processing_cost_is_not_assumed_zero(client, farmer_account, monkeypatch):
    from backend.app.services import decision_support_service as dss

    monkeypatch.setattr(
        dss.MarketService, "get_kpi_summary",
        staticmethod(lambda db, crop_id, state=None: _kpi_model(3500.0)),
    )
    body = client.post(
        f"{BASE}/profit-comparison/crop_tomato",
        json={
            "quantity_kg": 100,
            "transport_cost_total": 200,
            "conversion_ratio": 0.5,
            "value_addition_selling_price_per_kg": 80,
        },
        headers=farmer_account["headers"],
    ).json()

    assert body["value_addition"]["status"] == "INSUFFICIENT_DATA"
    assert "processing_cost_total" in body["missing_information"]


def test_profit_comparison_zero_and_negative_quantity_rejected(client, farmer_account):
    h = farmer_account["headers"]
    for qty in (0, -1, -100.5):
        r = client.post(
            f"{BASE}/profit-comparison/crop_tomato",
            json={"quantity_kg": qty}, headers=h,
        )
        assert r.status_code == 422, (qty, r.text)


def test_profit_comparison_negative_costs_and_invalid_ratio_rejected(client, farmer_account):
    h = farmer_account["headers"]
    invalid_payloads = [
        {"quantity_kg": 100, "storage_cost_total": -1},
        {"quantity_kg": 100, "transport_cost_total": -1},
        {"quantity_kg": 100, "processing_cost_total": -1},
        {"quantity_kg": 100, "expected_future_price_per_kg": -5},
        {"quantity_kg": 100, "conversion_ratio": -0.5},
        {"quantity_kg": 100, "conversion_ratio": 0},
        {"quantity_kg": 100, "conversion_ratio": 11},
        {"quantity_kg": 100, "value_addition_selling_price_per_kg": -1},
    ]
    for payload in invalid_payloads:
        r = client.post(f"{BASE}/profit-comparison/crop_tomato", json=payload, headers=h)
        assert r.status_code == 422, (payload, r.text)


def test_profit_comparison_unknown_crop_404(client, farmer_account):
    r = client.post(
        f"{BASE}/profit-comparison/crop_unknown",
        json={"quantity_kg": 100}, headers=farmer_account["headers"],
    )
    assert r.status_code == 404


def test_profit_comparison_missing_market_data_is_reported(client, farmer_account, monkeypatch):
    from backend.app.services import decision_support_service as dss

    def _raise(db, crop_id, state=None):
        raise LookupError("no observations")

    monkeypatch.setattr(dss.MarketService, "get_kpi_summary", staticmethod(_raise))
    body = client.post(
        f"{BASE}/profit-comparison/crop_tomato",
        json={
            "quantity_kg": 100,
            "storage_cost_total": 300,
            "transport_cost_total": 200,
            "expected_future_price_per_kg": 40,
        },
        headers=farmer_account["headers"],
    ).json()

    assert body["raw_sale"]["status"] == "INSUFFICIENT_DATA"
    assert "current_verified_mandi_price" in body["missing_information"]
    assert body["storage"]["status"] == "ESTIMATED"


def test_profit_comparison_buyer_admin_and_anonymous_are_forbidden(client, db, buyer_account):
    admin = _admin_headers(client, db)
    payload = {"quantity_kg": 100}
    for headers in (buyer_account["headers"], admin):
        r = client.post(
            f"{BASE}/profit-comparison/crop_tomato", json=payload, headers=headers
        )
        assert r.status_code == 403
    r = client.post(f"{BASE}/profit-comparison/crop_tomato", json=payload)
    assert r.status_code in (401, 403)
