"""Phase B — B2B industry discovery, requirements, matching and verification."""
from __future__ import annotations

import uuid

import pytest


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def _buyer(client, db, approved=True, industry_name="Unit One", state="Karnataka", district="Kolar"):
    email = f"buyer_{uuid.uuid4().hex[:8]}@example.com"
    response = client.post(
        "/api/v1/auth/register/buyer",
        json={
            "email": email,
            "password": "BuyerPass1",
            "full_name": "Test Buyer",
            "phone": None,
            "organization_name": "Org",
            "industry_name": industry_name,
            "category": "food_processing",
            "state": state,
            "district": district,
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    if approved:
        from backend.app.database.domain.enums import VerificationStatus
        from backend.app.database.domain.identity import BuyerProfile

        profile = db.query(BuyerProfile).filter(BuyerProfile.user_id == body["user"]["id"]).first()
        profile.is_approved = True
        profile.verification = VerificationStatus.VERIFIED
        db.commit()
    return {"token": body["access_token"], "user": body["user"], "headers": {"Authorization": f"Bearer {body['access_token']}"}}


def _farmer(client, db):
    email = f"farmer_{uuid.uuid4().hex[:8]}@example.com"
    response = client.post(
        "/api/v1/auth/register/farmer",
        json={
            "email": email,
            "password": "FarmerPass1",
            "full_name": "Test Farmer",
            "phone": None,
            "state": "Karnataka",
            "district": "Kolar",
            "crop_ids": ["crop_tomato", "crop_onion"],
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    return {"token": body["access_token"], "user": body["user"], "headers": {"Authorization": f"Bearer {body['access_token']}"}}


def _admin(client, db):
    from backend.app.core.security import hash_password
    from backend.app.database.domain.enums import UserRole
    from backend.app.database.domain.identity import User

    user = User(
        email=f"admin_{uuid.uuid4().hex[:8]}@example.com",
        password_hash=hash_password("AdminPass1"),
        role=UserRole.ADMIN,
        full_name="Admin",
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    login = client.post("/api/v1/auth/login", json={"email": user.email, "password": "AdminPass1"})
    assert login.status_code == 200, login.text
    return {"headers": {"Authorization": f"Bearer {login.json()['access_token']}"}, "user": user}


def _my_industry(client, buyer):
    response = client.get("/api/v1/industries/mine/list", headers=buyer["headers"])
    assert response.status_code == 200, response.text
    items = response.json()
    assert items, "buyer registration should create an industry record"
    return items[0]


def _verified_industry(client, db, admin, buyer, **overrides):
    industry = _my_industry(client, buyer)
    client.patch(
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
    verify = client.post(
        f"/api/v1/industries/{industry['id']}/verify?approved=true", headers=admin["headers"]
    )
    assert verify.status_code == 200, verify.text
    assert verify.json()["verification"] == "verified"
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
        "preferred_state": "Karnataka",
        "preferred_district": "Kolar",
        "max_distance_km": 150,
        "processing_purpose": "Puree",
        **overrides,
    }
    response = client.post(
        f"/api/v1/industries/{industry_id}/requirements", json=body, headers=buyer["headers"]
    )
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
    """Results are scoped to one industry: the shared test DB holds other tests' rows."""
    response = _match(client, farmer, **overrides)
    assert response.status_code == 200, response.text
    return [item for item in response.json() if item["industry_id"] == industry_id]


# --------------------------------------------------------------------------- #
# Registration, directory and verification
# --------------------------------------------------------------------------- #
def test_buyer_registration_creates_pending_industry(client, db):
    buyer = _buyer(client, db, approved=False)
    response = client.get("/api/v1/industries/mine/list", headers=buyer["headers"])
    assert response.status_code == 403  # unapproved buyers cannot manage industries
    from backend.app.database.domain.identity import BuyerProfile, Industry

    profile = db.query(BuyerProfile).filter(BuyerProfile.user_id == buyer["user"]["id"]).first()
    industry = db.query(Industry).filter(Industry.buyer_id == profile.id).first()
    assert industry is not None
    assert industry.verification.value == "pending"
    assert industry.data_origin.value == "user_registered"
    db.rollback()


def test_industry_directory_lists_active_records(client, db, buyer_account):
    response = client.get("/api/v1/industries")
    assert response.status_code == 200
    body = response.json()
    assert body["page"] == 1
    assert body["total"] >= 1
    names = [item["industry_name"] for item in body["items"]]
    assert any("Test Processing" in name or "Unit" in name for name in names)


def test_directory_pagination_and_search(client, db):
    buyer = _buyer(client, db, industry_name="Unique Napier Dehydrators")
    response = client.get("/api/v1/industries", params={"search": "Napier", "page_size": 5})
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0]["industry_name"] == "Unique Napier Dehydrators"


def test_farmer_cannot_register_industry(client, farmer_account):
    response = client.post(
        "/api/v1/industries",
        json={"industry_name": "Farmer Owned", "category": "food_processing"},
        headers=farmer_account["headers"],
    )
    assert response.status_code == 403


def test_unauthenticated_cannot_register_industry(client):
    response = client.post(
        "/api/v1/industries", json={"industry_name": "Anon", "category": "food_processing"}
    )
    assert response.status_code == 401


def test_invalid_category_rejected(client, db):
    buyer = _buyer(client, db)
    response = client.post(
        "/api/v1/industries",
        json={"industry_name": "Bad Category", "category": "space_station"},
        headers=buyer["headers"],
    )
    assert response.status_code == 400
    assert "category" in response.text.lower()


def test_admin_can_verify_industry_and_audit_is_written(client, db):
    from backend.app.database.domain.platform import AuditLog

    buyer = _buyer(client, db)
    admin = _admin(client, db)
    industry = _my_industry(client, buyer)
    response = client.post(
        f"/api/v1/industries/{industry['id']}/verify?approved=true", headers=admin["headers"]
    )
    assert response.status_code == 200
    assert response.json()["verification"] == "verified"
    logs = db.query(AuditLog).filter(AuditLog.action == "industry_verified").all()
    assert logs
    db.rollback()


def test_admin_can_reject_industry(client, db):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    industry = _my_industry(client, buyer)
    response = client.post(
        f"/api/v1/industries/{industry['id']}/verify?approved=false", headers=admin["headers"]
    )
    assert response.status_code == 200
    assert response.json()["verification"] == "rejected"


def test_buyer_cannot_verify_own_industry(client, db):
    buyer = _buyer(client, db)
    industry = _my_industry(client, buyer)
    response = client.post(
        f"/api/v1/industries/{industry['id']}/verify?approved=true",
        headers=buyer["headers"],
    )
    assert response.status_code == 403


def test_demonstration_record_cannot_be_verified(client, db):
    from backend.app.database.domain.enums import DataOrigin, IndustryCategory, VerificationStatus
    from backend.app.database.domain.identity import BuyerProfile, Industry

    buyer = _buyer(client, db)
    profile = db.query(BuyerProfile).filter(BuyerProfile.user_id == buyer["user"]["id"]).first()
    demo = Industry(
        buyer_id=profile.id,
        industry_name="[DEMO] Test Facility",
        category=IndustryCategory.FOOD_PROCESSING,
        data_origin=DataOrigin.DEMONSTRATION,
        verification=VerificationStatus.PENDING,
        is_active=True,
    )
    db.add(demo)
    db.commit()
    db.refresh(demo)
    admin = _admin(client, db)
    response = client.post(
        f"/api/v1/industries/{demo.id}/verify?approved=true", headers=admin["headers"]
    )
    assert response.status_code == 400
    assert "demonstration" in response.text.lower()


def test_pending_queue_lists_only_pending(client, db):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    response = client.get("/api/v1/industries/admin/pending", headers=admin["headers"])
    assert response.status_code == 200
    assert all(item["verification"] == "pending" for item in response.json())
    assert any(item["industry_name"] == "Unit One" for item in response.json())
    # verification removes it from the queue
    industry = _my_industry(client, buyer)
    client.post(f"/api/v1/industries/{industry['id']}/verify?approved=true", headers=admin["headers"])
    after = client.get("/api/v1/industries/admin/pending", headers=admin["headers"]).json()
    assert all(item["id"] != industry["id"] for item in after)


def test_contact_withheld_until_verified(client, db):
    buyer = _buyer(client, db)
    industry = _my_industry(client, buyer)
    client.patch(
        f"/api/v1/industries/{industry['id']}",
        json={"contact_phone": "+91-9000000001"},
        headers=buyer["headers"],
    )
    pending = client.get(f"/api/v1/industries/{industry['id']}/contact")
    assert pending.status_code == 200
    assert pending.json()["contact_phone"] is None
    assert "withheld" in pending.json()["note"].lower()

    admin = _admin(client, db)
    client.post(f"/api/v1/industries/{industry['id']}/verify?approved=true", headers=admin["headers"])
    verified = client.get(f"/api/v1/industries/{industry['id']}/contact")
    assert verified.json()["contact_phone"] == "+91-9000000001"


# --------------------------------------------------------------------------- #
# Requirements
# --------------------------------------------------------------------------- #
def test_unverified_industry_cannot_publish_requirement(client, db):
    buyer = _buyer(client, db)
    industry = _my_industry(client, buyer)
    response = client.post(
        f"/api/v1/industries/{industry['id']}/requirements",
        json={"crop_id": "crop_tomato", "min_quantity_kg": 10},
        headers=buyer["headers"],
    )
    assert response.status_code == 400
    assert "unapproved" in response.text.lower()


def test_requirement_create_and_update(client, db):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    requirement = _requirement(client, buyer, industry["id"])
    assert requirement["crop_id"] == "crop_tomato"
    assert requirement["offered_price_per_kg"] == 30
    assert requirement["is_currently_valid"] is True

    update = client.patch(
        f"/api/v1/industries/requirements/{requirement['id']}",
        json={"offered_price_per_kg": 34.5, "min_quantity_kg": 200},
        headers=buyer["headers"],
    )
    assert update.status_code == 200
    assert update.json()["offered_price_per_kg"] == 34.5
    assert update.json()["min_quantity_kg"] == 200


def test_requirement_unknown_crop_rejected(client, db):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    response = client.post(
        f"/api/v1/industries/{industry['id']}/requirements",
        json={"crop_id": "crop_unobtainium", "min_quantity_kg": 10},
        headers=buyer["headers"],
    )
    assert response.status_code == 400
    assert "unknown crop" in response.text.lower()


def test_requirement_invalid_quantity_range_rejected(client, db):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    response = client.post(
        f"/api/v1/industries/{industry['id']}/requirements",
        json={"crop_id": "crop_tomato", "min_quantity_kg": 500, "max_quantity_kg": 100},
        headers=buyer["headers"],
    )
    assert response.status_code == 400


def test_requirement_invalid_date_rejected(client, db):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    response = client.post(
        f"/api/v1/industries/{industry['id']}/requirements",
        json={"crop_id": "crop_tomato", "valid_to": "31-12-2026"},
        headers=buyer["headers"],
    )
    assert response.status_code == 400
    assert "iso date" in response.text.lower()


def test_expired_requirement_is_not_current(client, db):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    requirement = _requirement(
        client, buyer, industry["id"], valid_from="2020-01-01", valid_to="2020-12-31"
    )
    assert requirement["is_currently_valid"] is False


def test_deactivated_requirement_leaves_public_listing(client, db):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    requirement = _requirement(client, buyer, industry["id"])
    response = client.post(
        f"/api/v1/industries/requirements/{requirement['id']}/deactivate",
        headers=buyer["headers"],
    )
    assert response.status_code == 200
    assert response.json()["is_active"] is False
    listing = client.get(f"/api/v1/industries/{industry['id']}/requirements")
    assert all(item["id"] != requirement["id"] for item in listing.json())


def test_cross_buyer_requirement_isolation(client, db):
    owner = _buyer(client, db, industry_name="Owner Unit")
    other = _buyer(client, db, industry_name="Other Unit")
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, owner)
    requirement = _requirement(client, owner, industry["id"])

    blocked = client.patch(
        f"/api/v1/industries/requirements/{requirement['id']}",
        json={"offered_price_per_kg": 1},
        headers=other["headers"],
    )
    assert blocked.status_code == 404

    blocked_industry = client.patch(
        f"/api/v1/industries/{industry['id']}",
        json={"description": "hijacked"},
        headers=other["headers"],
    )
    assert blocked_industry.status_code == 404


# --------------------------------------------------------------------------- #
# Matching
# --------------------------------------------------------------------------- #
def test_match_full_compatibility(client, db):
    buyer = _buyer(client, db)
    farmer = _farmer(client, db)
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    _requirement(client, buyer, industry["id"])

    results = _match_for(client, farmer, industry["id"])
    assert len(results) == 1
    result = results[0]
    assert result["match_status"] == "matched"
    assert result["match_score"] == 100.0
    assert result["missing_information"] == []
    assert result["rejection_reasons"] == []
    assert result["disclaimer"]
    assert result["verification"] == "verified"
    assert {c["criterion"] for c in result["matched_criteria"]} >= {
        "crop",
        "variety",
        "grade",
        "freshness",
        "quantity",
        "location",
        "distance",
        "price",
        "pickup",
    }


def test_match_wrong_crop_returns_nothing(client, db):
    buyer = _buyer(client, db)
    farmer = _farmer(client, db)
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    _requirement(client, buyer, industry["id"])
    assert _match_for(client, farmer, industry["id"], crop_id="crop_onion") == []


def test_match_grade_incompatible(client, db):
    buyer = _buyer(client, db)
    farmer = _farmer(client, db)
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    _requirement(client, buyer, industry["id"], required_grades="A")
    result = _match_for(client, farmer, industry["id"], grade="C")[0]
    assert result["match_status"] == "not_matched"
    assert any(c["criterion"] == "grade" for c in result["unmatched_criteria"])
    assert any("grade" in reason for reason in result["rejection_reasons"])


def test_match_freshness_incompatible(client, db):
    buyer = _buyer(client, db)
    farmer = _farmer(client, db)
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    _requirement(client, buyer, industry["id"], min_freshness_pct=90)
    result = _match_for(client, farmer, industry["id"], freshness_score=55)[0]
    assert result["match_status"] == "not_matched"
    assert any(c["criterion"] == "freshness" for c in result["unmatched_criteria"])


def test_match_quantity_out_of_range(client, db):
    buyer = _buyer(client, db)
    farmer = _farmer(client, db)
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    _requirement(client, buyer, industry["id"], min_quantity_kg=1000, max_quantity_kg=2000)
    result = _match_for(client, farmer, industry["id"], quantity_kg=50)[0]
    assert result["match_status"] == "not_matched"
    assert any("quantity" in reason for reason in result["rejection_reasons"])


def test_match_missing_grade_is_partial_not_success(client, db):
    buyer = _buyer(client, db)
    farmer = _farmer(client, db)
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    _requirement(client, buyer, industry["id"])
    response = _match(
        client,
        farmer,
        variety=None,
        grade=None,
        freshness_score=None,
        defects_pct=None,
        asking_price_per_kg=None,
        quantity_kg=500,
    )
    assert response.status_code == 200, response.text
    result = [item for item in response.json() if item["industry_id"] == industry["id"]][0]
    assert result["match_status"] == "partial"
    assert "grade" in result["missing_information"]
    assert "farmer_price" in result["missing_information"]
    assert any(c["criterion"] == "grade" and not c["matched"] for c in result["unmatched_criteria"])


def test_match_missing_coordinates_reported(client, db):
    buyer = _buyer(client, db)
    farmer = _farmer(client, db)
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    _requirement(client, buyer, industry["id"])
    result = _match_for(client, farmer, industry["id"], latitude=None, longitude=None)[0]
    assert "farmer_coordinates" in result["missing_information"]
    assert result["match_status"] == "partial"


def test_match_distance_limit_enforced(client, db):
    buyer = _buyer(client, db)
    farmer = _farmer(client, db)
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    # Kolar approx 13.1357/78.1325; a far point in Gujarat is > 1000 km away
    _requirement(client, buyer, industry["id"], max_distance_km=100)
    result = _match_for(client, farmer, industry["id"], latitude=23.0225, longitude=72.5714)[0]
    assert result["match_status"] == "not_matched"
    assert any("distance" in reason for reason in result["rejection_reasons"])


def test_match_price_incompatible(client, db):
    buyer = _buyer(client, db)
    farmer = _farmer(client, db)
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    _requirement(client, buyer, industry["id"], offered_price_per_kg=20)
    result = _match_for(client, farmer, industry["id"], asking_price_per_kg=45)[0]
    assert result["match_status"] == "not_matched"
    assert any(c["criterion"] == "price" for c in result["unmatched_criteria"])


def test_match_location_mismatch(client, db):
    buyer = _buyer(client, db)
    farmer = _farmer(client, db)
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    _requirement(client, buyer, industry["id"], preferred_state="Karnataka", preferred_district="Kolar")
    result = _match_for(client, farmer, industry["id"], district="Belgaum")[0]
    assert any(c["criterion"] == "location" for c in result["unmatched_criteria"])


def test_unverified_industries_are_not_matched(client, db):
    buyer = _buyer(client, db)
    farmer = _farmer(client, db)
    industry = _my_industry(client, buyer)
    # requirement cannot even be created while pending, so no match can exist
    response = client.post(
        f"/api/v1/industries/{industry['id']}/requirements",
        json={"crop_id": "crop_tomato", "min_quantity_kg": 1},
        headers=buyer["headers"],
    )
    assert response.status_code == 400
    assert _match_for(client, farmer, industry["id"]) == []


def test_match_requires_farmer_role(client, db, buyer_account):
    response = client.post(
        "/api/v1/industries/match", json={"crop_id": "crop_tomato"}, headers=buyer_account["headers"]
    )
    assert response.status_code == 403


def test_match_from_saved_listing(client, db):
    buyer = _buyer(client, db)
    farmer = _farmer(client, db)
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    _requirement(client, buyer, industry["id"], variety=None)

    listing = client.post(
        "/api/v1/listings",
        json={
            "crop_id": "crop_tomato",
            "quantity": 800,
            "unit": "kg",
            "grade": "A",
            "freshness": "Fresh",
            "expected_price": 24,
            "state": "Karnataka",
            "district": "Kolar",
        },
        headers=farmer["headers"],
    )
    assert listing.status_code == 201, listing.text
    code = listing.json()["listing_code"]

    response = client.post(
        f"/api/v1/industries/match/listing/{code}", headers=farmer["headers"]
    )
    assert response.status_code == 200, response.text
    results = [item for item in response.json() if item["industry_id"] == industry["id"]]
    assert len(results) == 1
    assert results[0]["match_status"] in ("matched", "partial")
    assert any(c["criterion"] == "quantity" and c["matched"] for c in results[0]["matched_criteria"])


def test_match_listing_of_another_farmer_is_blocked(client, db):
    farmer_one = _farmer(client, db)
    farmer_two = _farmer(client, db)
    listing = client.post(
        "/api/v1/listings",
        json={"crop_id": "crop_tomato", "quantity": 10, "unit": "kg", "grade": "A"},
        headers=farmer_one["headers"],
    )
    code = listing.json()["listing_code"]
    response = client.post(
        f"/api/v1/industries/match/listing/{code}", headers=farmer_two["headers"]
    )
    assert response.status_code == 404


def test_match_requires_crop_or_listing(client, db, farmer_account):
    response = client.post("/api/v1/industries/match", json={}, headers=farmer_account["headers"])
    assert response.status_code == 400


# --------------------------------------------------------------------------- #
# Filters and directory behaviour
# --------------------------------------------------------------------------- #
def test_directory_crop_filter(client, db):
    buyer = _buyer(client, db, industry_name="Crop Filter Unit")
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    _requirement(client, buyer, industry["id"], crop_id="crop_onion")

    onion = client.get("/api/v1/industries", params={"crop_id": "crop_onion"}).json()
    assert any(item["id"] == industry["id"] for item in onion["items"])
    tomato = client.get("/api/v1/industries", params={"crop_id": "crop_tomato"}).json()
    assert all(item["id"] != industry["id"] for item in tomato["items"])


def test_directory_state_and_category_filter(client, db):
    buyer = _buyer(client, db, industry_name="Kerala Spice Unit", state="Kerala", district="Idukki")
    response = client.get(
        "/api/v1/industries", params={"state": "Kerala", "category": "food_processing"}
    )
    assert response.status_code == 200
    names = [item["industry_name"] for item in response.json()["items"]]
    assert "Kerala Spice Unit" in names


def test_verified_only_filter(client, db):
    pending_buyer = _buyer(client, db, industry_name="Pending Only Unit")
    response = client.get("/api/v1/industries", params={"verified_only": True})
    names = [item["industry_name"] for item in response.json()["items"]]
    assert "Pending Only Unit" not in names


def test_deactivated_industry_hidden_from_directory(client, db):
    buyer = _buyer(client, db, industry_name="Soon Inactive Unit")
    industry = _my_industry(client, buyer)
    client.post(f"/api/v1/industries/{industry['id']}/deactivate", headers=buyer["headers"])
    names = [item["industry_name"] for item in client.get("/api/v1/industries").json()["items"]]
    assert "Soon Inactive Unit" not in names


def test_profile_endpoint_returns_requirements(client, db):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    _requirement(client, buyer, industry["id"])
    profile = client.get(f"/api/v1/industries/{industry['id']}")
    assert profile.status_code == 200
    assert len(profile.json()["requirements"]) == 1


def test_missing_industry_returns_404(client):
    assert client.get("/api/v1/industries/99999").status_code == 404


# --------------------------------------------------------------------------- #
# Procurement integration and persistence
# --------------------------------------------------------------------------- #
def test_procurement_still_works_for_matched_crop(client, db):
    buyer = _buyer(client, db)
    farmer = _farmer(client, db)
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    _requirement(client, buyer, industry["id"])

    listing = client.post(
        "/api/v1/listings",
        json={"crop_id": "crop_tomato", "quantity": 200, "unit": "kg", "grade": "A", "expected_price": 25},
        headers=farmer["headers"],
    ).json()

    from datetime import date

    request = client.post(
        "/api/v1/procurement/requests",
        json={
            "listing_id": listing["id"],
            "quantity_kg": 100,
            "delivery_date": date.today().isoformat(),
            "notes": "Reached via industry match",
        },
        headers=buyer["headers"],
    )
    assert request.status_code == 201, request.text


def test_industry_persists_in_database(client, db):
    from backend.app.database.domain.identity import Industry

    buyer = _buyer(client, db, industry_name="Persistent Unit")
    db.expire_all()
    row = db.query(Industry).filter(Industry.industry_name == "Persistent Unit").first()
    assert row is not None
    assert row.is_active is True
    db.rollback()
