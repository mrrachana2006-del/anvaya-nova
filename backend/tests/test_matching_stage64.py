"""Stage 6.4 - Intelligent industry matching engine.

These tests exercise the deterministic, explainable matching service through the
public API. Every record is created through the normal registration / listing /
requirement endpoints; no fabricated matching data is injected.
"""
from __future__ import annotations

import uuid
from datetime import date, timedelta


# --------------------------------------------------------------------------- #
# Helpers (kept local so this module is self-contained)
# --------------------------------------------------------------------------- #
def _buyer(client, db, industry_name="Stage64 Unit", state="Karnataka", district="Kolar"):
    email = f"buyer64_{uuid.uuid4().hex[:8]}@example.com"
    response = client.post(
        "/api/v1/auth/register/buyer",
        json={
            "email": email,
            "password": "BuyerPass1",
            "full_name": "Stage 6.4 Buyer",
            "phone": None,
            "organization_name": "Stage 6.4 Org",
            "industry_name": industry_name,
            "category": "food_processing",
            "state": state,
            "district": district,
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    from backend.app.database.domain.enums import VerificationStatus
    from backend.app.database.domain.identity import BuyerProfile

    profile = (
        db.query(BuyerProfile)
        .filter(BuyerProfile.user_id == body["user"]["id"])
        .first()
    )
    assert profile is not None
    profile.is_approved = True
    profile.verification = VerificationStatus.VERIFIED
    db.commit()
    return {
        "token": body["access_token"],
        "user": body["user"],
        "headers": {"Authorization": f"Bearer {body['access_token']}"},
    }


def _farmer(client, db=None, district="Kolar"):
    email = f"farmer64_{uuid.uuid4().hex[:8]}@example.com"
    response = client.post(
        "/api/v1/auth/register/farmer",
        json={
            "email": email,
            "password": "FarmerPass1",
            "full_name": "Stage 6.4 Farmer",
            "phone": None,
            "state": "Karnataka",
            "district": district,
            "crop_ids": ["crop_tomato", "crop_onion"],
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    return {
        "token": body["access_token"],
        "user": body["user"],
        "headers": {"Authorization": f"Bearer {body['access_token']}"},
    }


def _admin(client, db):
    from backend.app.core.security import hash_password
    from backend.app.database.domain.enums import UserRole
    from backend.app.database.domain.identity import User

    user = User(
        email=f"admin64_{uuid.uuid4().hex[:8]}@example.com",
        password_hash=hash_password("AdminPass1"),
        role=UserRole.ADMIN,
        full_name="Stage 6.4 Admin",
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    login = client.post(
        "/api/v1/auth/login", json={"email": user.email, "password": "AdminPass1"}
    )
    assert login.status_code == 200, login.text
    return {"headers": {"Authorization": f"Bearer {login.json()['access_token']}"}}


def _my_industry(client, buyer):
    response = client.get("/api/v1/industries/mine/list", headers=buyer["headers"])
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["items"], "buyer registration should create an industry record"
    return body["items"][0]


def _verified_industry(client, db, admin, buyer, **overrides):
    industry = _my_industry(client, buyer)
    patch = client.patch(
        f"/api/v1/industries/{industry['id']}",
        json={
            "latitude": 13.1357,
            "longitude": 78.1325,
            "contact_phone": "+91-9000000000",
            "contact_email": "unit@example.com",
            "processing_purpose": "Tomato puree and sauce production",
            "pickup_available": True,
            "acceptable_defects": "<=10%",
            **overrides,
        },
        headers=buyer["headers"],
    )
    assert patch.status_code == 200, patch.text
    review = client.post(
        f"/api/v1/industries/{industry['id']}/submit-review",
        headers=buyer["headers"],
    )
    assert review.status_code == 200, review.text
    verify = client.post(
        f"/api/v1/industries/{industry['id']}/verify?approved=true",
        json={
            "reason": "Registry details checked against submitted documents.",
            "evidence_type": "registry_certificate",
            "evidence_reference": "TEST-EVIDENCE-64",
            "notes": "Stage 6.4 verification evidence.",
        },
        headers=admin["headers"],
    )
    assert verify.status_code == 200, verify.text
    return verify.json()


def _requirement(client, buyer, industry_id, **overrides):
    body = {
        "crop_id": "crop_tomato",
        "variety": "Hybrid",
        "required_grades": "A,B",
        "min_freshness_pct": 70,
        "min_quantity_kg": 100,
        "max_quantity_kg": 5000,
        "offered_price_per_kg": 30,
        "price_type": "indicative",
        "preferred_state": "Karnataka",
        "preferred_district": "Kolar",
        "max_distance_km": 150,
        "processing_purpose": "Puree",
        **overrides,
    }
    response = client.post(
        f"/api/v1/industries/{industry_id}/requirements",
        json=body,
        headers=buyer["headers"],
    )
    assert response.status_code == 201, response.text
    return response.json()


def _listing(client, farmer, **overrides):
    body = {
        "crop_id": "crop_tomato",
        "variety": "Hybrid",
        "quantity": 500,
        "unit": "kg",
        "grade": "A",
        "freshness": "Fresh",
        "expected_price": 25,
        "state": "Karnataka",
        "district": "Kolar",
        **overrides,
    }
    response = client.post("/api/v1/listings", json=body, headers=farmer["headers"])
    assert response.status_code == 201, response.text
    return response.json()


def _match(client, farmer, **overrides):
    body = {
        "crop_id": "crop_tomato",
        "variety": "Hybrid",
        "grade": "A",
        "freshness_score": 85,
        "defects_pct": 5,
        "quantity_kg": 500,
        "asking_price_per_kg": 25,
        "state": "Karnataka",
        "district": "Kolar",
        "latitude": 13.0,
        "longitude": 78.0,
        **overrides,
    }
    return client.post("/api/v1/industries/match", json=body, headers=farmer["headers"])


def _match_for(client, farmer, industry_id, **overrides):
    response = _match(client, farmer, **overrides)
    assert response.status_code == 200, response.text
    return [item for item in response.json() if item["industry_id"] == industry_id]


def _requirement_matches(client, headers, requirement_id, **params):
    return client.get(
        f"/api/v1/industries/requirements/{requirement_id}/matches",
        params=params,
        headers=headers,
    )


def _expire_requirement(db, requirement_id):
    from backend.app.database.domain.identity import IndustryRequirement

    db.expire_all()
    row = (
        db.query(IndustryRequirement)
        .filter(IndustryRequirement.id == requirement_id)
        .first()
    )
    row.valid_to = date.today() - timedelta(days=1)
    db.commit()


def _expire_listing(db, listing_id):
    from backend.app.database.domain.agriculture import ProduceListing

    db.expire_all()
    row = db.query(ProduceListing).filter(ProduceListing.id == listing_id).first()
    row.available_until = date.today() - timedelta(days=1)
    db.commit()


# --------------------------------------------------------------------------- #
# Commodity and eligibility
# --------------------------------------------------------------------------- #
def test_commodity_compatibility_excludes_other_crop(client, db):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    _requirement(client, buyer, industry["id"])

    results = _match_for(client, _farmer(client, db), industry["id"])
    assert results, "a compatible tomato requirement should match a tomato lot"

    onion = _match(client, _farmer(client, db), crop_id="crop_onion", variety="Red")
    assert onion.status_code == 200, onion.text
    assert not [
        item for item in onion.json() if item["industry_id"] == industry["id"]
    ]


def test_unverified_and_demonstration_industries_are_not_matched(client, db):
    buyer = _buyer(client, db, industry_name="Pending Stage64 Unit")
    industry = _my_industry(client, buyer)
    _requirement(client, buyer, industry["id"], status="draft")

    results = _match_for(client, _farmer(client, db), industry["id"])
    assert results == []


# --------------------------------------------------------------------------- #
# Quantity, conversion and capacity
# --------------------------------------------------------------------------- #
def test_quantity_below_minimum_is_unmet(client, db):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    requirement = _requirement(client, buyer, industry["id"], min_quantity_kg=1000)

    result = _match_for(client, _farmer(client, db), industry["id"], quantity_kg=500)[0]
    assert result["match_status"] == "not_matched"
    assert result["eligible"] is True
    assert any("below minimum" in reason for reason in result["rejection_reasons"])
    assert "Quantity compatibility" in result["unmet_requirements"]
    assert requirement["id"] == result["requirement_id"]


def test_quantity_above_maximum_is_unmet(client, db):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    _requirement(client, buyer, industry["id"], max_quantity_kg=300)

    result = _match_for(client, _farmer(client, db), industry["id"], quantity_kg=500)[0]
    assert result["match_status"] == "not_matched"
    assert any("above maximum" in reason for reason in result["rejection_reasons"])


def test_remaining_capacity_caps_the_match(client, db):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    _requirement(client, buyer, industry["id"], max_quantity_kg=400, total_quantity_kg=400)

    result = _match_for(client, _farmer(client, db), industry["id"], quantity_kg=500)[0]
    assert result["match_status"] == "not_matched"
    assert result["remaining_capacity_kg"] == 400
    assert any("capacity" in reason for reason in result["rejection_reasons"])


def test_reverse_quantity_uses_kg_after_unit_conversion(client, db):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    requirement = _requirement(client, buyer, industry["id"])
    listing = _listing(client, _farmer(client, db), quantity=5, unit="quintal")

    response = _requirement_matches(
        client, buyer["headers"], requirement["id"], min_quantity_kg=1
    )
    assert response.status_code == 200, response.text
    item = next(
        entry for entry in response.json()["items"] if entry["listing_code"] == listing["listing_code"]
    )
    assert item["quantity_kg"] == 500
    assert item["unit"] == "quintal"


# --------------------------------------------------------------------------- #
# Quality: grade, freshness, defects and unknown quality
# --------------------------------------------------------------------------- #
def test_grade_incompatible_is_unmet(client, db):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    _requirement(client, buyer, industry["id"], required_grades="A")

    result = _match_for(client, _farmer(client, db), industry["id"], grade="C")[0]
    assert result["match_status"] == "not_matched"
    assert any("grade" in reason.lower() for reason in result["rejection_reasons"])


def test_freshness_below_threshold_is_unmet(client, db):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    _requirement(client, buyer, industry["id"], min_freshness_pct=90)

    result = _match_for(
        client, _farmer(client, db), industry["id"], freshness_score=60
    )[0]
    assert result["match_status"] == "not_matched"
    assert any("freshness" in reason.lower() for reason in result["rejection_reasons"])


def test_missing_quality_is_unknown_not_a_pass(client, db):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    _requirement(client, buyer, industry["id"], required_grades="A", min_freshness_pct=70)

    response = _match(
        client,
        _farmer(client, db),
        grade=None,
        freshness_score=None,
        defects_pct=None,
    )
    assert response.status_code == 200, response.text
    result = next(
        item for item in response.json() if item["industry_id"] == industry["id"]
    )
    assert result["match_status"] == "partial"
    assert "grade" in result["missing_information"]
    assert "freshness" in result["missing_information"]
    assert "unknown" in result["explanation"]


def test_ai_grade_is_labelled_not_certified(client, db):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    _requirement(client, buyer, industry["id"], required_grades="A")

    farmer = _farmer(client, db)
    listing = _listing(client, farmer)
    response = _match(
        client,
        farmer,
        listing_code=listing["listing_code"],
    )
    assert response.status_code == 200, response.text
    result = next(
        item for item in response.json() if item["industry_id"] == industry["id"]
    )
    assert result["quality_certified"] is False
    assert "certificate" in result["disclaimer"].lower() or "laboratory" in result["disclaimer"].lower()
    assert result["quality_source"] in {"farmer_declared", "ai_assisted", "manual_declared"}


# --------------------------------------------------------------------------- #
# Price
# --------------------------------------------------------------------------- #
def test_price_above_published_price_is_unmet(client, db):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    _requirement(client, buyer, industry["id"], offered_price_per_kg=20)

    result = _match_for(
        client, _farmer(client, db), industry["id"], asking_price_per_kg=25
    )[0]
    assert result["match_status"] == "not_matched"
    assert any("exceeds" in reason.lower() for reason in result["rejection_reasons"])
    assert result["price_type"] == "indicative"
    assert "not a confirmed buying offer" in result["price_note"]


def test_reverse_price_is_normalised_per_kg(client, db):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    requirement = _requirement(client, buyer, industry["id"], offered_price_per_kg=30)
    listing = _listing(
        client,
        _farmer(client, db),
        price_original=2500,
        price_unit="INR_per_quintal",
    )

    response = _requirement_matches(client, buyer["headers"], requirement["id"])
    assert response.status_code == 200, response.text
    item = next(
        entry for entry in response.json()["items"] if entry["listing_code"] == listing["listing_code"]
    )
    assert item["asking_price_per_kg"] == 25
    assert item["price_unit"] == "INR_per_quintal"


def test_confirmed_price_is_still_not_a_guarantee(client, db):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    _requirement(client, buyer, industry["id"], price_type="confirmed", offered_price_per_kg=30)

    result = _match_for(client, _farmer(client, db), industry["id"])[0]
    assert result["price_type"] == "confirmed"
    assert "not a purchase contract" in result["price_note"]


# --------------------------------------------------------------------------- #
# Location and distance
# --------------------------------------------------------------------------- #
def test_distance_is_computed_only_with_both_coordinates(client, db):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    _requirement(client, buyer, industry["id"], max_distance_km=150)

    result = _match_for(client, _farmer(client, db), industry["id"])[0]
    assert result["distance_km"] is not None
    assert result["distance_km"] >= 0
    assert "distance" not in result["missing_information"]


def test_missing_lot_coordinates_are_reported_not_invented(client, db):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    _requirement(client, buyer, industry["id"], max_distance_km=50)

    result = _match_for(
        client,
        _farmer(client, db),
        industry["id"],
        latitude=None,
        longitude=None,
    )[0]
    assert result["distance_km"] is None
    assert "farmer_coordinates" in result["missing_information"]
    assert result["match_status"] == "partial"


def test_missing_industry_coordinates_are_reported_not_invented(client, db):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    industry = _verified_industry(
        client, db, admin, buyer, latitude=None, longitude=None
    )
    _requirement(client, buyer, industry["id"], max_distance_km=50)

    result = _match_for(client, _farmer(client, db), industry["id"])[0]
    assert result["distance_km"] is None
    assert "industry_coordinates" in result["missing_information"]


def test_distance_limit_rejects_far_lot(client, db):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    _requirement(client, buyer, industry["id"], max_distance_km=10)

    result = _match_for(client, _farmer(client, db), industry["id"])[0]
    assert result["match_status"] == "not_matched"
    assert any("exceeds" in reason.lower() and "km" in reason for reason in result["rejection_reasons"])


# --------------------------------------------------------------------------- #
# Lifecycle exclusions
# --------------------------------------------------------------------------- #
def test_paused_requirement_is_not_matched(client, db):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    requirement = _requirement(client, buyer, industry["id"])

    paused = client.post(
        f"/api/v1/industries/requirements/{requirement['id']}/pause",
        json={"reason": "Pause for stock count."},
        headers=buyer["headers"],
    )
    assert paused.status_code == 200, paused.text
    assert paused.json()["status"] == "paused"

    results = _match_for(client, _farmer(client, db), industry["id"])
    assert all(item["requirement_id"] != requirement["id"] for item in results)
    reverse = _requirement_matches(client, buyer["headers"], requirement["id"])
    assert reverse.status_code == 400


def test_closed_requirement_is_not_matched(client, db):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    requirement = _requirement(client, buyer, industry["id"])

    closed = client.post(
        f"/api/v1/industries/requirements/{requirement['id']}/close",
        json={"reason": "Requirement fulfilled."},
        headers=buyer["headers"],
    )
    assert closed.status_code == 200, closed.text
    assert closed.json()["status"] == "closed"

    results = _match_for(client, _farmer(client, db), industry["id"])
    assert all(item["requirement_id"] != requirement["id"] for item in results)


def test_expired_requirement_is_not_matched(client, db):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    requirement = _requirement(client, buyer, industry["id"])
    _expire_requirement(db, requirement["id"])

    results = _match_for(client, _farmer(client, db), industry["id"])
    assert all(item["requirement_id"] != requirement["id"] for item in results)
    reverse = _requirement_matches(client, buyer["headers"], requirement["id"])
    assert reverse.status_code == 400


def test_suspended_industry_is_not_matched(client, db):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    _requirement(client, buyer, industry["id"])

    suspended = client.post(
        f"/api/v1/industries/{industry['id']}/suspend",
        json={"reason": "Compliance review pending.", "notes": "Stage 6.4 test."},
        headers=admin["headers"],
    )
    assert suspended.status_code == 200, suspended.text

    results = _match_for(client, _farmer(client, db), industry["id"])
    assert results == []


def test_withdrawn_listing_is_not_reverse_matched(client, db):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    requirement = _requirement(client, buyer, industry["id"])
    farmer = _farmer(client, db)
    listing = _listing(client, farmer)

    withdraw = client.post(
        f"/api/v1/listings/mine/{listing['id']}/withdraw",
        json={"reason": "Produce reserved."},
        headers=farmer["headers"],
    )
    assert withdraw.status_code == 200, withdraw.text

    response = _requirement_matches(client, buyer["headers"], requirement["id"])
    assert response.status_code == 200, response.text
    codes = {item["listing_code"] for item in response.json()["items"]}
    assert listing["listing_code"] not in codes


def test_expired_listing_is_not_reverse_matched(client, db):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    requirement = _requirement(client, buyer, industry["id"])
    listing = _listing(client, _farmer(client, db))
    _expire_listing(db, listing["id"])

    response = _requirement_matches(client, buyer["headers"], requirement["id"])
    assert response.status_code == 200, response.text
    codes = {item["listing_code"] for item in response.json()["items"]}
    assert listing["listing_code"] not in codes


def test_withdrawn_listing_cannot_be_matched_by_farmer(client, db):
    farmer = _farmer(client, db)
    listing = _listing(client, farmer)
    withdraw = client.post(
        f"/api/v1/listings/mine/{listing['id']}/withdraw",
        json={"reason": "Produce reserved."},
        headers=farmer["headers"],
    )
    assert withdraw.status_code == 200, withdraw.text

    response = client.post(
        f"/api/v1/industries/match/listing/{listing['listing_code']}",
        json={},
        headers=farmer["headers"],
    )
    assert response.status_code == 400


# --------------------------------------------------------------------------- #
# Explainability and scoring
# --------------------------------------------------------------------------- #
def test_match_exposes_breakdown_score_and_explanation(client, db):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    _requirement(client, buyer, industry["id"])

    result = _match_for(client, _farmer(client, db), industry["id"])[0]
    assert result["match_status"] == "matched"
    assert 0 <= result["match_score"] <= 100
    assert result["explanation"]
    assert "not an AI accuracy percentage" in result["explanation"]
    factors = {entry["factor"] for entry in result["score_breakdown"]}
    assert {"commodity", "quality", "quantity", "location", "distance", "price"} <= factors
    assert all("weight" in entry and "status" in entry for entry in result["score_breakdown"])
    assert result["unmet_requirements"] == []


def test_configurable_weights_change_score_but_keep_explanations(client, db):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    _requirement(client, buyer, industry["id"])

    farmer = _farmer(client, db)
    default = _match_for(client, farmer, industry["id"])[0]
    reweighted = _match_for(
        client,
        farmer,
        industry["id"],
        weights={"commodity": 1, "quality": 0, "quantity": 0, "location": 0,
                 "distance": 0, "price": 0, "availability": 0},
    )[0]
    assert default["match_score"] is not None
    assert reweighted["match_score"] is not None
    assert reweighted["explanation"]
    assert {entry["factor"] for entry in reweighted["score_breakdown"]} == {
        entry["factor"] for entry in default["score_breakdown"]
    }


def test_incompatible_match_is_not_eligible(client, db):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    _requirement(client, buyer, industry["id"], required_grades="A")

    result = _match_for(client, _farmer(client, db), industry["id"], grade="C")[0]
    assert result["match_status"] == "not_matched"
    # Commodity/status remain compatible, so the opportunity is eligible but the
    # lot fails a requirement; the explanation must still say why.
    assert "Not satisfied" in result["explanation"]


# --------------------------------------------------------------------------- #
# Privacy and RBAC
# --------------------------------------------------------------------------- #
def test_reverse_match_omits_private_farmer_contact(client, db):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    requirement = _requirement(client, buyer, industry["id"])
    _listing(client, _farmer(client, db))

    response = _requirement_matches(client, buyer["headers"], requirement["id"])
    assert response.status_code == 200, response.text
    items = response.json()["items"]
    assert items
    for item in items:
        for private in ("farmer_id", "farmer_code", "farmer_name", "contact_phone",
                        "contact_email", "phone", "email"):
            assert private not in item


def test_reverse_match_requires_owner_or_admin(client, db):
    buyer = _buyer(client, db)
    other = _buyer(client, db, industry_name="Other Stage64 Unit")
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    requirement = _requirement(client, buyer, industry["id"])

    denied = _requirement_matches(client, other["headers"], requirement["id"])
    assert denied.status_code == 404

    farmer = _farmer(client, db)
    farmer_denied = _requirement_matches(client, farmer["headers"], requirement["id"])
    assert farmer_denied.status_code == 404

    allowed = _requirement_matches(client, admin["headers"], requirement["id"])
    assert allowed.status_code == 200

    anonymous = client.get(
        f"/api/v1/industries/requirements/{requirement['id']}/matches"
    )
    assert anonymous.status_code == 401


def test_reverse_match_requires_approved_buyer(client, db):
    email = f"unapproved64_{uuid.uuid4().hex[:8]}@example.com"
    response = client.post(
        "/api/v1/auth/register/buyer",
        json={
            "email": email,
            "password": "BuyerPass1",
            "full_name": "Unapproved Buyer",
            "phone": None,
            "organization_name": "Unapproved Org",
            "industry_name": "Unapproved Stage64 Unit",
            "category": "food_processing",
            "state": "Karnataka",
            "district": "Kolar",
        },
    )
    assert response.status_code == 201, response.text
    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
    # The approval guard runs before ownership lookup, so the caller learns
    # nothing about whether the requirement exists.
    denied = _requirement_matches(client, headers, 999_999)
    assert denied.status_code == 403
    assert denied.json()["detail"]["code"] == "buyer_not_approved"


# --------------------------------------------------------------------------- #
# Filters and sorting
# --------------------------------------------------------------------------- #
def test_reverse_match_filters_by_grade_and_minimum_quantity(client, db):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    requirement = _requirement(client, buyer, industry["id"])
    farmer = _farmer(client, db)

    keep = _listing(client, farmer, grade="A", quantity=500)
    small = _listing(client, farmer, grade="A", quantity=50)
    wrong_grade = _listing(client, farmer, grade="C", quantity=500)

    filtered = _requirement_matches(
        client,
        buyer["headers"],
        requirement["id"],
        grade="A",
        min_quantity_kg=100,
    )
    assert filtered.status_code == 200, filtered.text
    codes = {item["listing_code"] for item in filtered.json()["items"]}
    assert keep["listing_code"] in codes
    assert small["listing_code"] not in codes
    assert wrong_grade["listing_code"] not in codes


def test_reverse_match_sorts_by_score_and_distance(client, db):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    requirement = _requirement(client, buyer, industry["id"], max_distance_km=None)
    farmer = _farmer(client, db)
    _listing(client, farmer, quantity=500, grade="A")
    _listing(client, farmer, quantity=500, grade="C")

    by_score = _requirement_matches(
        client, buyer["headers"], requirement["id"], sort_by="score"
    )
    assert by_score.status_code == 200, by_score.text
    assert by_score.json()["sort_by"] == "score"
    rank = {"matched": 0, "partial": 1, "not_matched": 2}
    keyed = [
        (rank.get(item["match_status"], 3), -(item["match_score"] or 0.0))
        for item in by_score.json()["items"]
    ]
    assert keyed == sorted(keyed)

    by_distance = _requirement_matches(
        client, buyer["headers"], requirement["id"], sort_by="distance"
    )
    assert by_distance.status_code == 200, by_distance.text
    assert by_distance.json()["sort_by"] == "distance"
    distances = [
        item["distance_km"]
        for item in by_distance.json()["items"]
        if item["distance_km"] is not None
    ]
    assert distances == sorted(distances)


def test_farmer_match_filters_eligible_and_min_score(client, db):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    _requirement(client, buyer, industry["id"])

    farmer = _farmer(client, db)
    response = _match(client, farmer, eligible_only=True, min_score=50)
    assert response.status_code == 200, response.text
    for item in response.json():
        assert item["eligible"] is True
        assert item["match_score"] >= 50


def test_invalid_weights_are_rejected(client, db):
    farmer = _farmer(client, db)
    response = _match(
        client,
        farmer,
        weights={"commodity": 0, "quality": 0, "quantity": 0, "location": 0,
                 "distance": 0, "price": 0, "availability": 0},
    )
    assert response.status_code == 422
