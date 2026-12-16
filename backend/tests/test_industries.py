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
    body = response.json()
    assert body["items"], "buyer registration should create an industry record"
    return body["items"][0]


def _submit_review(client, industry_id, headers):
    response = client.post(
        f"/api/v1/industries/{industry_id}/submit-review", headers=headers
    )
    assert response.status_code == 200, response.text
    assert response.json()["workflow_state"] == "under_review"
    return response.json()


def _verify(client, industry_id, admin, approved=True, **decision):
    body = {
        "reason": "Registry details checked against submitted documents.",
        "evidence_type": "registry_certificate",
        "evidence_reference": "TEST-EVIDENCE-001",
        "notes": "Test verification evidence.",
        **decision,
    }
    return client.post(
        f"/api/v1/industries/{industry_id}/verify?approved={'true' if approved else 'false'}",
        json=body,
        headers=admin["headers"],
    )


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
    _submit_review(client, industry["id"], buyer["headers"])
    verify = _verify(client, industry["id"], admin, approved=True)
    assert verify.status_code == 200, verify.text
    assert verify.json()["verification"] == "verified"
    assert verify.json()["workflow_state"] == "verified"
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
    _submit_review(client, industry["id"], buyer["headers"])
    response = _verify(client, industry["id"], admin, approved=True)
    assert response.status_code == 200
    assert response.json()["verification"] == "verified"
    logs = db.query(AuditLog).filter(AuditLog.action == "industry_verified").all()
    assert logs
    db.rollback()


def test_admin_can_reject_industry(client, db):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    industry = _my_industry(client, buyer)
    _submit_review(client, industry["id"], buyer["headers"])
    response = _verify(
        client,
        industry["id"],
        admin,
        approved=False,
        reason="Registration number could not be confirmed.",
        evidence_reference=None,
    )
    assert response.status_code == 200
    assert response.json()["verification"] == "rejected"
    assert response.json()["workflow_state"] == "rejected"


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


def _all_pending(client, admin):
    """Walk every page so the assertion does not depend on the default page size."""
    items = []
    page = 1
    while True:
        response = client.get(
            f"/api/v1/industries/admin/pending?page={page}&page_size=100",
            headers=admin["headers"],
        )
        assert response.status_code == 200, response.text
        body = response.json()
        items.extend(body["items"])
        if not body["items"] or len(items) >= body["total"]:
            return items
        page += 1


def test_pending_queue_lists_only_pending(client, db):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    pending = _all_pending(client, admin)
    assert all(item["verification"] == "pending" for item in pending)
    assert any(item["industry_name"] == "Unit One" for item in pending)
    # verification removes it from the queue
    industry = _my_industry(client, buyer)
    _submit_review(client, industry["id"], buyer["headers"])
    verification = _verify(client, industry["id"], admin, approved=True)
    assert verification.status_code == 200, verification.text
    after = _all_pending(client, admin)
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
    _submit_review(client, industry["id"], buyer["headers"])
    verification = _verify(client, industry["id"], admin, approved=True)
    assert verification.status_code == 200, verification.text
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
# Stage 6.1 — registry fields and verification workflow
# --------------------------------------------------------------------------- #
def test_registry_fields_round_trip_and_ids_are_owner_only(client, db):
    buyer = _buyer(client, db, industry_name="Registry Fields Unit")
    industry = _my_industry(client, buyer)
    response = client.patch(
        f"/api/v1/industries/{industry['id']}",
        json={
            "business_registration_number": "U12345KA2026PTC000001",
            "business_registration_type": "private_limited",
            "gstin": "29ABCDE1234F1Z5",
            "supported_commodities": ["crop_tomato", "crop_onion", "crop_tomato"],
            "processing_capacity_note": "40 tonnes of fresh produce per day",
        },
        headers=buyer["headers"],
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["business_registration_number"] == "U12345KA2026PTC000001"
    assert body["gstin"] == "29ABCDE1234F1Z5"
    assert body["supported_commodities"] == ["crop_tomato", "crop_onion"]
    assert body["processing_capacity_note"] == "40 tonnes of fresh produce per day"
    assert body["workflow_state"] == "registered"

    public = client.get(f"/api/v1/industries/{industry['id']}")
    assert public.status_code == 200
    public_body = public.json()
    assert public_body["business_registration_number"] is None
    assert public_body["gstin"] is None
    assert public_body["supported_commodities"] == ["crop_tomato", "crop_onion"]


def test_invalid_gstin_and_unknown_commodity_are_rejected(client, db):
    buyer = _buyer(client, db)
    industry = _my_industry(client, buyer)
    invalid_gstin = client.patch(
        f"/api/v1/industries/{industry['id']}",
        json={"gstin": "not-a-gstin"},
        headers=buyer["headers"],
    )
    assert invalid_gstin.status_code == 422

    unknown_crop = client.patch(
        f"/api/v1/industries/{industry['id']}",
        json={"supported_commodities": ["crop_unobtainium"]},
        headers=buyer["headers"],
    )
    assert unknown_crop.status_code == 400
    assert "unknown supported commodity" in unknown_crop.text.lower()


def test_verification_requires_review_state_and_evidence(client, db):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    industry = _my_industry(client, buyer)

    early = _verify(client, industry["id"], admin, approved=True)
    assert early.status_code == 400
    assert "under review" in early.text.lower()

    _submit_review(client, industry["id"], buyer["headers"])
    no_evidence = _verify(
        client, industry["id"], admin, approved=True, evidence_reference=None
    )
    assert no_evidence.status_code == 400
    assert "evidence" in no_evidence.text.lower()

    approved = _verify(client, industry["id"], admin, approved=True)
    assert approved.status_code == 200, approved.text
    assert approved.json()["verification"] == "verified"
    assert approved.json()["reviewed_by"] is not None
    assert approved.json()["reviewed_at"] is not None

    repeated = _verify(client, industry["id"], admin, approved=True)
    assert repeated.status_code == 400
    assert "under review" in repeated.text.lower()


def test_rejection_requires_a_reason_and_history_is_recorded(client, db):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    industry = _my_industry(client, buyer)
    _submit_review(client, industry["id"], buyer["headers"])

    no_reason = _verify(
        client,
        industry["id"],
        admin,
        approved=False,
        reason=None,
        evidence_reference=None,
    )
    assert no_reason.status_code == 400
    assert "reason" in no_reason.text.lower()

    rejected = _verify(
        client,
        industry["id"],
        admin,
        approved=False,
        reason="Registration number does not match the submitted certificate.",
        evidence_reference=None,
    )
    assert rejected.status_code == 200, rejected.text
    assert rejected.json()["verification"] == "rejected"
    assert rejected.json()["workflow_state"] == "rejected"
    assert "does not match" in rejected.json()["verification_note"]

    history = client.get(
        f"/api/v1/industries/{industry['id']}/verification-history",
        headers=admin["headers"],
    )
    assert history.status_code == 200, history.text
    actions = [item["action"] for item in history.json()["items"]]
    assert actions == ["submitted_for_review", "rejected"]
    rejected_event = history.json()["items"][-1]
    assert rejected_event["actor_role"] == "admin"
    assert "does not match" in rejected_event["reason"]


def test_submit_review_is_idempotent(client, db):
    buyer = _buyer(client, db)
    industry = _my_industry(client, buyer)
    _submit_review(client, industry["id"], buyer["headers"])
    second = _submit_review(client, industry["id"], buyer["headers"])
    assert second["workflow_state"] == "under_review"

    history = client.get(
        f"/api/v1/industries/{industry['id']}/verification-history",
        headers=buyer["headers"],
    )
    assert history.status_code == 200, history.text
    submitted = [
        item for item in history.json()["items"] if item["action"] == "submitted_for_review"
    ]
    assert len(submitted) == 1


def test_cross_buyer_cannot_submit_review(client, db):
    owner = _buyer(client, db, industry_name="Review Owner Unit")
    other = _buyer(client, db, industry_name="Review Other Unit")
    industry = _my_industry(client, owner)
    response = client.post(
        f"/api/v1/industries/{industry['id']}/submit-review",
        headers=other["headers"],
    )
    assert response.status_code == 404


def test_verification_history_access_is_scoped(client, db):
    owner = _buyer(client, db, industry_name="History Owner Unit")
    other = _buyer(client, db, industry_name="History Other Unit")
    farmer = _farmer(client, db)
    admin = _admin(client, db)
    industry = _my_industry(client, owner)
    _submit_review(client, industry["id"], owner["headers"])

    own = client.get(
        f"/api/v1/industries/{industry['id']}/verification-history",
        headers=owner["headers"],
    )
    assert own.status_code == 200
    assert own.json()["items"][0]["action"] == "submitted_for_review"

    admin_view = client.get(
        f"/api/v1/industries/{industry['id']}/verification-history",
        headers=admin["headers"],
    )
    assert admin_view.status_code == 200

    assert (
        client.get(
            f"/api/v1/industries/{industry['id']}/verification-history",
            headers=other["headers"],
        ).status_code
        == 404
    )
    assert (
        client.get(
            f"/api/v1/industries/{industry['id']}/verification-history",
            headers=farmer["headers"],
        ).status_code
        == 404
    )
    assert (
        client.get(f"/api/v1/industries/{industry['id']}/verification-history").status_code
        == 401
    )

    admin_history = client.get(
        f"/api/v1/industries/admin/history?industry_id={industry['id']}",
        headers=admin["headers"],
    )
    assert admin_history.status_code == 200, admin_history.text
    assert admin_history.json()["total"] >= 1
    assert all(
        item["industry_id"] == industry["id"] for item in admin_history.json()["items"]
    )


def test_suspension_blocks_requirements_and_reinstatement_requires_review(client, db):
    buyer = _buyer(client, db, industry_name="Suspension Unit")
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    _requirement(client, buyer, industry["id"])

    suspended = client.post(
        f"/api/v1/industries/{industry['id']}/suspend",
        json={"reason": "GSTIN suspension reported by the registry."},
        headers=admin["headers"],
    )
    assert suspended.status_code == 200, suspended.text
    assert suspended.json()["verification"] == "suspended"
    assert suspended.json()["workflow_state"] == "suspended"
    assert suspended.json()["is_active"] is True

    blocked = client.post(
        f"/api/v1/industries/{industry['id']}/requirements",
        json={"crop_id": "crop_tomato", "min_quantity_kg": 10},
        headers=buyer["headers"],
    )
    assert blocked.status_code == 400
    assert "suspended" in blocked.text.lower()

    reinstated = client.post(
        f"/api/v1/industries/{industry['id']}/reinstate",
        json={"reason": "Registry suspension lifted; re-verification requested."},
        headers=admin["headers"],
    )
    assert reinstated.status_code == 200, reinstated.text
    assert reinstated.json()["verification"] == "pending"
    assert reinstated.json()["workflow_state"] == "under_review"
    assert reinstated.json()["suspended_at"] is None

    still_blocked = client.post(
        f"/api/v1/industries/{industry['id']}/requirements",
        json={"crop_id": "crop_tomato", "min_quantity_kg": 10},
        headers=buyer["headers"],
    )
    assert still_blocked.status_code == 400

    reverified = _verify(client, industry["id"], admin, approved=True)
    assert reverified.status_code == 200, reverified.text
    assert reverified.json()["verification"] == "verified"
    _requirement(client, buyer, industry["id"])


def test_suspend_requires_admin_and_a_reason(client, db):
    buyer = _buyer(client, db, industry_name="Suspend Permissions Unit")
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)

    forbidden = client.post(
        f"/api/v1/industries/{industry['id']}/suspend",
        json={"reason": "Trying to suspend without permission."},
        headers=buyer["headers"],
    )
    assert forbidden.status_code == 403

    missing_reason = client.post(
        f"/api/v1/industries/{industry['id']}/suspend",
        json={"notes": "No reason supplied."},
        headers=admin["headers"],
    )
    assert missing_reason.status_code == 422


def test_demonstration_record_cannot_be_submitted_for_review(client, db):
    from backend.app.database.domain.enums import (
        DataOrigin,
        IndustryCategory,
        VerificationStatus,
    )
    from backend.app.database.domain.identity import BuyerProfile, Industry

    buyer = _buyer(client, db)
    profile = db.query(BuyerProfile).filter(BuyerProfile.user_id == buyer["user"]["id"]).first()
    demo = Industry(
        buyer_id=profile.id,
        industry_name="[DEMO] Review Blocked",
        category=IndustryCategory.FOOD_PROCESSING,
        data_origin=DataOrigin.DEMONSTRATION,
        verification=VerificationStatus.PENDING,
        is_active=True,
    )
    db.add(demo)
    db.commit()
    db.refresh(demo)
    response = client.post(
        f"/api/v1/industries/{demo.id}/submit-review", headers=buyer["headers"]
    )
    assert response.status_code == 400
    assert "demonstration" in response.text.lower()


def test_duplicate_industry_name_is_rejected(client, db):
    buyer = _buyer(client, db, industry_name="Duplicate Name Unit")
    same_name = client.post(
        "/api/v1/industries",
        json={"industry_name": "Duplicate Name Unit", "category": "food_processing"},
        headers=buyer["headers"],
    )
    assert same_name.status_code == 400
    assert "already exists" in same_name.text.lower()

    second = client.post(
        "/api/v1/industries",
        json={"industry_name": "Second Name Unit", "category": "food_processing"},
        headers=buyer["headers"],
    )
    assert second.status_code == 201, second.text
    rename = client.patch(
        f"/api/v1/industries/{second.json()['id']}",
        json={"industry_name": "Duplicate Name Unit"},
        headers=buyer["headers"],
    )
    assert rename.status_code == 400
    assert "already exists" in rename.text.lower()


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


# --------------------------------------------------------------------------- #
# Stage 6.2 — procurement requirement lifecycle
# --------------------------------------------------------------------------- #
def _full_requirement_body(**overrides):
    from datetime import date, timedelta

    body = {
        "crop_id": "crop_tomato",
        "title": "Tomato procurement requirement",
        "status": "published",
        "min_quantity_kg": 100,
        "max_quantity_kg": 1000,
        "total_quantity_kg": 5000,
        "offered_price_per_kg": 25,
        "price_type": "indicative",
        "valid_from": date.today().isoformat(),
        "valid_to": (date.today() + timedelta(days=30)).isoformat(),
        "collection_location": "Kolar APMC",
        "quality_requirements": "Firm, uniform, no visible decay",
        "moisture_max_pct": 12,
    }
    body.update(overrides)
    return body


def _create_full_requirement(client, buyer, industry_id, **overrides):
    response = client.post(
        f"/api/v1/industries/{industry_id}/requirements",
        json=_full_requirement_body(**overrides),
        headers=buyer["headers"],
    )
    assert response.status_code == 201, response.text
    return response.json()


def _requirement_row(db, requirement_id):
    from backend.app.database.domain.identity import IndustryRequirement

    db.expire_all()
    return (
        db.query(IndustryRequirement)
        .filter(IndustryRequirement.id == requirement_id)
        .first()
    )


def test_requirement_draft_is_private_and_editable(client, db):
    buyer = _buyer(client, db, industry_name="Draft Unit")
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)

    draft = _create_full_requirement(client, buyer, industry["id"], status="draft")
    assert draft["status"] == "draft"
    assert draft["is_active"] is False
    assert draft["published_at"] is None

    # A draft is not publicly readable, listed, or discoverable.
    single = client.get(f"/api/v1/industries/requirements/{draft['id']}")
    assert single.status_code == 404
    public_list = client.get(f"/api/v1/industries/{industry['id']}/requirements")
    assert draft["id"] not in {item["id"] for item in public_list.json()}
    public_directory = client.get(f"/api/v1/industries?crop_id={draft['crop_id']}")
    assert draft["id"] not in {
        requirement["id"]
        for entry in public_directory.json()["items"]
        for requirement in entry["requirements"]
    }

    mine = client.get("/api/v1/industries/requirements/mine", headers=buyer["headers"])
    assert mine.status_code == 200
    assert draft["id"] in {item["id"] for item in mine.json()["items"]}

    edited = client.patch(
        f"/api/v1/industries/requirements/{draft['id']}",
        json={"title": "Revised tomato requirement", "expected_version": draft["version"]},
        headers=buyer["headers"],
    )
    assert edited.status_code == 200, edited.text
    assert edited.json()["title"] == "Revised tomato requirement"
    assert edited.json()["version"] == draft["version"] + 1


def test_unverified_industry_can_draft_but_not_publish(client, db):
    buyer = _buyer(client, db, industry_name="Unverified Unit")
    industry = _my_industry(client, buyer)

    draft = _create_full_requirement(client, buyer, industry["id"], status="draft")
    assert draft["status"] == "draft"

    published = client.post(
        f"/api/v1/industries/{industry['id']}/requirements",
        json=_full_requirement_body(status="published"),
        headers=buyer["headers"],
    )
    assert published.status_code == 400
    assert "unapproved" in published.text.lower()

    transition = client.post(
        f"/api/v1/industries/requirements/{draft['id']}/publish",
        headers=buyer["headers"],
    )
    assert transition.status_code == 400
    assert "unapproved" in transition.text.lower()


def test_suspension_pauses_requirements_and_blocks_resume(client, db):
    buyer = _buyer(client, db, industry_name="Suspended Unit")
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    requirement = _create_full_requirement(client, buyer, industry["id"])

    suspended = client.post(
        f"/api/v1/industries/{industry['id']}/suspend",
        json={"reason": "Compliance review pending"},
        headers=admin["headers"],
    )
    assert suspended.status_code == 200, suspended.text
    assert suspended.json()["verification"] == "suspended"

    mine = client.get("/api/v1/industries/requirements/mine", headers=buyer["headers"])
    stored = next(
        item for item in mine.json()["items"] if item["id"] == requirement["id"]
    )
    assert stored["status"] == "paused"
    assert stored["is_active"] is False

    public_list = client.get(f"/api/v1/industries/{industry['id']}/requirements")
    assert requirement["id"] not in {item["id"] for item in public_list.json()}

    blocked_resume = client.post(
        f"/api/v1/industries/requirements/{requirement['id']}/resume",
        headers=buyer["headers"],
    )
    assert blocked_resume.status_code == 400
    assert "suspended" in blocked_resume.text.lower()

    blocked_create = client.post(
        f"/api/v1/industries/{industry['id']}/requirements",
        json=_full_requirement_body(status="published"),
        headers=buyer["headers"],
    )
    assert blocked_create.status_code == 400
    assert "suspended" in blocked_create.text.lower()

    reinstated = client.post(
        f"/api/v1/industries/{industry['id']}/reinstate",
        json={"reason": "Evidence received"},
        headers=admin["headers"],
    )
    assert reinstated.status_code == 200, reinstated.text
    assert reinstated.json()["verification"] == "pending"

    # Reinstatement must not silently republish the paused requirement.
    mine = client.get("/api/v1/industries/requirements/mine", headers=buyer["headers"])
    stored = next(
        item for item in mine.json()["items"] if item["id"] == requirement["id"]
    )
    assert stored["status"] == "paused"

    blocked_until_verified = client.post(
        f"/api/v1/industries/requirements/{requirement['id']}/resume",
        headers=buyer["headers"],
    )
    assert blocked_until_verified.status_code == 400

    verified = _verify(client, industry["id"], admin, approved=True)
    assert verified.status_code == 200, verified.text
    resumed = client.post(
        f"/api/v1/industries/requirements/{requirement['id']}/resume",
        headers=buyer["headers"],
    )
    assert resumed.status_code == 200, resumed.text
    assert resumed.json()["status"] == "published"
    assert resumed.json()["is_active"] is True


def test_quantity_price_and_unit_integrity(client, db):
    buyer = _buyer(client, db, industry_name="Integrity Unit")
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    url = f"/api/v1/industries/{industry['id']}/requirements"

    invalid_payloads = [
        ({"min_quantity_kg": 0}, "minimum acceptable quantity"),
        ({"min_quantity_kg": 500, "max_quantity_kg": 100}, "maximum"),
        ({"max_quantity_kg": 6000, "total_quantity_kg": 5000}, "maximum"),
        ({"min_quantity_kg": 6000, "total_quantity_kg": 5000}, "minimum"),
        ({"min_price_per_kg": 50, "max_price_per_kg": 40}, "maximum price"),
        ({"quantity_unit": "tonne"}, "kilograms"),
        ({"price_unit": "USD_per_kg"}, "inr_per_kg"),
        ({"currency": "USD"}, "inr"),
        ({"valid_from": "2026-06-01", "valid_to": "2026-05-01"}, "valid_to"),
    ]
    for override, expected in invalid_payloads:
        response = client.post(
            url,
            json=_full_requirement_body(**override),
            headers=buyer["headers"],
        )
        assert response.status_code == 400, (override, response.text)
        assert expected in response.text.lower(), (override, response.text)

    negative_price = client.post(
        url,
        json=_full_requirement_body(offered_price_per_kg=-5),
        headers=buyer["headers"],
    )
    assert negative_price.status_code == 422

    # A draft may omit commercial quantities; publishing later revalidates them.
    bare_draft = client.post(
        url,
        json={"crop_id": "crop_tomato", "status": "draft", "title": "Bare draft"},
        headers=buyer["headers"],
    )
    assert bare_draft.status_code == 201, bare_draft.text
    assert bare_draft.json()["status"] == "draft"
    publish_bare = client.post(
        f"/api/v1/industries/requirements/{bare_draft.json()['id']}/publish",
        headers=buyer["headers"],
    )
    assert publish_bare.status_code == 400


def test_price_metadata_and_default_deadline_on_publish(client, db):
    buyer = _buyer(client, db, industry_name="Price Unit")
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)

    requirement = _create_full_requirement(
        client,
        buyer,
        industry["id"],
        status="draft",
        price_type="confirmed",
        min_price_per_kg=20,
        max_price_per_kg=30,
        valid_from=None,
        valid_to=None,
    )
    assert requirement["price_type"] == "confirmed"
    assert requirement["currency"] == "INR"
    assert requirement["price_unit"] == "INR_per_kg"
    assert requirement["price_updated_at"] is not None

    published = client.post(
        f"/api/v1/industries/requirements/{requirement['id']}/publish",
        headers=buyer["headers"],
    )
    assert published.status_code == 200, published.text
    body = published.json()
    assert body["status"] == "published"
    assert body["published_at"] is not None

    from datetime import date, timedelta

    assert body["valid_to"] == (date.today() + timedelta(days=90)).isoformat()

    updated = client.patch(
        f"/api/v1/industries/requirements/{requirement['id']}",
        json={"offered_price_per_kg": 28, "max_price_per_kg": 35},
        headers=buyer["headers"],
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["price_updated_at"] is not None


def test_deadline_expiry_is_evaluated_server_side(client, db):
    from datetime import date, timedelta

    buyer = _buyer(client, db, industry_name="Expiry Unit")
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    requirement = _create_full_requirement(client, buyer, industry["id"])

    row = _requirement_row(db, requirement["id"])
    row.valid_to = date.today() - timedelta(days=1)
    db.commit()

    # A read is enough to persist the transition; no manual status change is used.
    mine = client.get("/api/v1/industries/requirements/mine", headers=buyer["headers"])
    stored = next(
        item for item in mine.json()["items"] if item["id"] == requirement["id"]
    )
    assert stored["status"] == "expired"
    assert stored["is_active"] is False
    assert stored["is_currently_valid"] is False

    public = client.get(f"/api/v1/industries/requirements/{requirement['id']}")
    assert public.status_code == 404

    history = client.get(
        f"/api/v1/industries/requirements/{requirement['id']}/history",
        headers=buyer["headers"],
    )
    assert history.status_code == 200
    assert any(event["action"] == "expired" for event in history.json()["items"])


def test_expired_requirement_cannot_be_resumed(client, db):
    from datetime import date, timedelta

    buyer = _buyer(client, db, industry_name="Deadline Unit")
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    requirement = _create_full_requirement(client, buyer, industry["id"])

    paused = client.post(
        f"/api/v1/industries/requirements/{requirement['id']}/pause",
        headers=buyer["headers"],
    )
    assert paused.status_code == 200, paused.text

    row = _requirement_row(db, requirement["id"])
    row.valid_to = date.today() - timedelta(days=1)
    db.commit()

    resumed = client.post(
        f"/api/v1/industries/requirements/{requirement['id']}/resume",
        headers=buyer["headers"],
    )
    assert resumed.status_code == 400
    assert "expired" in resumed.text.lower()

    mine = client.get("/api/v1/industries/requirements/mine", headers=buyer["headers"])
    stored = next(
        item for item in mine.json()["items"] if item["id"] == requirement["id"]
    )
    assert stored["status"] == "expired"


def test_transitions_are_validated_and_history_is_append_only(client, db):
    buyer = _buyer(client, db, industry_name="Transition Unit")
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    requirement = _create_full_requirement(
        client, buyer, industry["id"], status="draft"
    )

    published = client.post(
        f"/api/v1/industries/requirements/{requirement['id']}/publish",
        json={"reason": "Ready for suppliers"},
        headers=buyer["headers"],
    )
    assert published.status_code == 200, published.text
    assert published.json()["status"] == "published"

    paused = client.post(
        f"/api/v1/industries/requirements/{requirement['id']}/pause",
        json={"reason": "Seasonal gap"},
        headers=buyer["headers"],
    )
    assert paused.status_code == 200, paused.text
    assert paused.json()["status"] == "paused"

    resumed = client.post(
        f"/api/v1/industries/requirements/{requirement['id']}/resume",
        headers=buyer["headers"],
    )
    assert resumed.status_code == 200, resumed.text
    assert resumed.json()["status"] == "published"

    closed = client.post(
        f"/api/v1/industries/requirements/{requirement['id']}/close",
        json={"reason": "Target quantity sourced"},
        headers=buyer["headers"],
    )
    assert closed.status_code == 200, closed.text
    assert closed.json()["status"] == "closed"
    assert closed.json()["closed_at"] is not None
    assert closed.json()["is_active"] is False

    for action in ("publish", "pause", "resume"):
        response = client.post(
            f"/api/v1/industries/requirements/{requirement['id']}/{action}",
            headers=buyer["headers"],
        )
        assert response.status_code == 400, (action, response.text)

    edit = client.patch(
        f"/api/v1/industries/requirements/{requirement['id']}",
        json={"title": "Should not change"},
        headers=buyer["headers"],
    )
    assert edit.status_code == 400

    history = client.get(
        f"/api/v1/industries/requirements/{requirement['id']}/history",
        headers=buyer["headers"],
    )
    assert history.status_code == 200
    events = history.json()["items"]
    assert [event["action"] for event in events] == [
        "created",
        "published",
        "paused",
        "resumed",
        "closed",
    ]
    assert events[0]["actor_role"] == "buyer"
    assert events[1]["from_status"] == "draft"
    assert events[1]["to_status"] == "published"
    assert events[-1]["reason"] == "Target quantity sourced"


def test_optimistic_concurrency_blocks_stale_updates(client, db):
    buyer = _buyer(client, db, industry_name="Concurrent Unit")
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    requirement = _create_full_requirement(client, buyer, industry["id"])
    version = requirement["version"]

    first = client.patch(
        f"/api/v1/industries/requirements/{requirement['id']}",
        json={"title": "First writer", "expected_version": version},
        headers=buyer["headers"],
    )
    assert first.status_code == 200, first.text
    assert first.json()["version"] == version + 1

    stale = client.patch(
        f"/api/v1/industries/requirements/{requirement['id']}",
        json={"title": "Stale writer", "expected_version": version},
        headers=buyer["headers"],
    )
    assert stale.status_code == 409
    assert "changed by another request" in stale.text.lower()


def test_cross_organisation_access_and_admin_monitoring(client, db):
    owner = _buyer(client, db, industry_name="Private Owner Unit")
    other = _buyer(client, db, industry_name="Private Other Unit")
    admin = _admin(client, db)
    farmer = _farmer(client, db)
    industry = _verified_industry(client, db, admin, owner)

    draft = _create_full_requirement(client, owner, industry["id"], status="draft")
    published = _create_full_requirement(client, owner, industry["id"])

    # Private draft: no cross-organisation read, edit, or history disclosure.
    assert (
        client.get(
            f"/api/v1/industries/requirements/{draft['id']}",
            headers=other["headers"],
        ).status_code
        == 404
    )
    assert (
        client.patch(
            f"/api/v1/industries/requirements/{draft['id']}",
            json={"title": "Hijack"},
            headers=other["headers"],
        ).status_code
        == 404
    )
    assert (
        client.get(
            f"/api/v1/industries/requirements/{draft['id']}/history",
            headers=other["headers"],
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/v1/industries/requirements/{draft['id']}/publish",
            headers=other["headers"],
        ).status_code
        == 404
    )

    # Published requirements are publicly discoverable without private details.
    anonymous = client.get(f"/api/v1/industries/requirements/{published['id']}")
    assert anonymous.status_code == 200
    assert "contact_phone" not in anonymous.text
    assert "contact_email" not in anonymous.text
    assert (
        client.get(
            f"/api/v1/industries/requirements/{published['id']}",
            headers=farmer["headers"],
        ).status_code
        == 200
    )

    # Farmers cannot use buyer-only management endpoints.
    assert (
        client.get(
            "/api/v1/industries/requirements/mine", headers=farmer["headers"]
        ).status_code
        == 403
    )

    monitoring = client.get(
        "/api/v1/industries/requirements/admin/all",
        headers=admin["headers"],
    )
    assert monitoring.status_code == 200
    monitored_ids = {item["id"] for item in monitoring.json()["items"]}
    assert {draft["id"], published["id"]} <= monitored_ids

    filtered = client.get(
        "/api/v1/industries/requirements/admin/all?status=draft",
        headers=admin["headers"],
    )
    assert filtered.status_code == 200
    assert all(item["status"] == "draft" for item in filtered.json()["items"])
