"""Tests for Phase 3.2.1 farmer produce listings."""
from __future__ import annotations

import uuid

import pytest


def _farmer(client, db):
    email = f"farmer_{uuid.uuid4().hex[:8]}@example.com"
    r = client.post("/api/v1/auth/register/farmer", json={
        "email": email, "password": "FarmerPass1", "full_name": "TF",
        "phone": None,
        "state": "Karnataka", "district": "Kolar", "crop_ids": ["crop_tomato"],
    })
    assert r.status_code == 201
    return r.json()["access_token"], r.json()["user"]


def _buyer(client, db, approved=False):
    email = f"buyer_{uuid.uuid4().hex[:8]}@example.com"
    r = client.post("/api/v1/auth/register/buyer", json={
        "email": email, "password": "BuyerPass1", "full_name": "TB",
        "phone": None,
        "organization_name": "Org", "industry_name": "Ind", "category": "food_processing",
        "state": "Karnataka", "district": "Kolar",
    })
    assert r.status_code == 201
    token = r.json()["access_token"]
    uid = r.json()["user"]["id"]
    if approved:
        from backend.app.database.domain.identity import BuyerProfile
        bp = db.query(BuyerProfile).filter(BuyerProfile.user_id == uid).first()
        bp.is_approved = True
        from backend.app.database.domain.enums import VerificationStatus
        bp.verification = VerificationStatus.VERIFIED
        db.commit()
    return token, r.json()["user"]


def _admin(db, client):
    from backend.app.core.security import hash_password
    from backend.app.database.domain.enums import UserRole
    from backend.app.database.domain.identity import User
    u = User(email=f"admin_{uuid.uuid4().hex[:8]}@example.com", password_hash=hash_password("AdminPass1"),
             role=UserRole.ADMIN, full_name="Admin", is_active=True, is_verified=True)
    db.add(u); db.commit(); db.refresh(u)
    r = client.post("/api/v1/auth/login", json={"email": u.email, "password": "AdminPass1"})
    return r.json()["access_token"], u


def test_create_listing_validation(client, db):
    token, _ = _farmer(client, db)
    h = {"Authorization": f"Bearer {token}"}
    # invalid quantity
    r = client.post("/api/v1/listings", json={"crop_id": "crop_tomato", "quantity": 0, "unit": "kg"}, headers=h)
    assert r.status_code == 422
    # future harvest date
    from datetime import date, timedelta
    r = client.post("/api/v1/listings", json={"crop_id": "crop_tomato", "quantity": 10, "unit": "kg",
        "harvest_date": (date.today() + timedelta(days=5)).isoformat()}, headers=h)
    assert r.status_code == 400
    # invalid unit
    r = client.post("/api/v1/listings", json={"crop_id": "crop_tomato", "quantity": 10, "unit": "bushel"}, headers=h)
    assert r.status_code == 400
    # invalid crop id is rejected against the real crop registry
    r = client.post("/api/v1/listings", json={"crop_id": "crop_not_a_real_crop", "quantity": 10, "unit": "kg"}, headers=h)
    assert r.status_code == 400


def test_create_and_list_mine(client, db):
    token, _ = _farmer(client, db)
    h = {"Authorization": f"Bearer {token}"}
    r = client.post("/api/v1/listings", json={"crop_id": "crop_tomato", "quantity": 5, "unit": "quintal",
        "grade": "A", "freshness": "Fresh", "expected_price": 24.5, "description": "test"}, headers=h)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["quantity_kg"] == 500.0
    assert body["grade"] == "A"
    assert body["freshness_label"] == "Fresh"
    assert body["status"] == "published"

    r2 = client.get("/api/v1/listings/mine", headers=h)
    assert r2.status_code == 200
    assert r2.json()["total"] >= 1


def test_ownership_enforced(client, db):
    t1, _ = _farmer(client, db)
    t2, _ = _farmer(client, db)
    h1 = {"Authorization": f"Bearer {t1}"}
    h2 = {"Authorization": f"Bearer {t2}"}
    r = client.post("/api/v1/listings", json={"crop_id": "crop_tomato", "quantity": 10, "unit": "kg"}, headers=h1)
    assert r.status_code == 201
    lid = r.json()["id"]
    # farmer2 cannot view/edit/deactivate
    assert client.get(f"/api/v1/listings/mine/{lid}", headers=h2).status_code == 404
    assert client.patch(f"/api/v1/listings/mine/{lid}", json={"quantity": 5}, headers=h2).status_code == 404
    assert client.post(f"/api/v1/listings/mine/{lid}/deactivate", headers=h2).status_code == 404


def test_status_transitions(client, db):
    token, _ = _farmer(client, db)
    h = {"Authorization": f"Bearer {token}"}
    r = client.post("/api/v1/listings", json={"crop_id": "crop_tomato", "quantity": 10, "unit": "kg"}, headers=h)
    lid = r.json()["id"]
    # deactivate
    r = client.post(f"/api/v1/listings/mine/{lid}/deactivate", headers=h)
    assert r.status_code == 200
    assert r.json()["status"] == "inactive"
    # reactivate
    r = client.post(f"/api/v1/listings/mine/{lid}/activate", headers=h)
    assert r.status_code == 200
    assert r.json()["status"] == "active"
    # mark sold
    r = client.post(f"/api/v1/listings/mine/{lid}/mark-sold", headers=h)
    assert r.status_code == 200
    assert r.json()["status"] == "sold"
    # cannot reactivate sold
    r = client.post(f"/api/v1/listings/mine/{lid}/activate", headers=h)
    assert r.status_code == 400


def test_buyer_discovery_filters(client, db):
    # unapproved buyer blocked
    btoken, _ = _buyer(client, db, approved=False)
    bh = {"Authorization": f"Bearer {btoken}"}
    r = client.get("/api/v1/listings", headers=bh)
    assert r.status_code == 403

    # approved buyer
    atoken, _ = _buyer(client, db, approved=True)
    ah = {"Authorization": f"Bearer {atoken}"}
    # create a listing as farmer
    ftoken, _ = _farmer(client, db)
    fh = {"Authorization": f"Bearer {ftoken}"}
    client.post("/api/v1/listings", json={"crop_id": "crop_tomato", "quantity": 10, "unit": "kg", "grade": "A"}, headers=fh)
    r = client.get("/api/v1/listings", headers=ah)
    assert r.status_code == 200
    assert r.json()["total"] >= 1
    # filter by grade
    r2 = client.get("/api/v1/listings?grade=A", headers=ah)
    assert r2.status_code == 200
    # unauthenticated
    assert client.get("/api/v1/listings").status_code == 401
    # farmer cannot access buyer discovery
    assert client.get("/api/v1/listings", headers=fh).status_code == 403


def test_approved_vs_unapproved_buyer_access(client, db):
    ftoken, _ = _farmer(client, db)
    fh = {"Authorization": f"Bearer {ftoken}"}
    r = client.post("/api/v1/listings", json={"crop_id": "crop_tomato", "quantity": 10, "unit": "kg"}, headers=fh)
    assert r.status_code == 201

    # unapproved
    utoken, _ = _buyer(client, db, approved=False)
    uh = {"Authorization": f"Bearer {utoken}"}
    assert client.get("/api/v1/listings", headers=uh).status_code == 403

    # approved
    atoken, _ = _buyer(client, db, approved=True)
    ah = {"Authorization": f"Bearer {atoken}"}
    assert client.get("/api/v1/listings", headers=ah).status_code == 200


def test_invalid_status_transitions(client, db):
    ftoken, _ = _farmer(client, db)
    fh = {"Authorization": f"Bearer {ftoken}"}
    r = client.post("/api/v1/listings", json={"crop_id": "crop_tomato", "quantity": 10, "unit": "kg"}, headers=fh)
    lid = r.json()["id"]
    # sold -> activate should fail
    client.post(f"/api/v1/listings/mine/{lid}/mark-sold", headers=fh)
    r = client.post(f"/api/v1/listings/mine/{lid}/activate", headers=fh)
    assert r.status_code == 400
    # sold -> deactivate should fail
    r = client.post(f"/api/v1/listings/mine/{lid}/deactivate", headers=fh)
    assert r.status_code == 400


def test_zero_quantity_activation(client, db):
    ftoken, _ = _farmer(client, db)
    fh = {"Authorization": f"Bearer {ftoken}"}
    r = client.post("/api/v1/listings", json={"crop_id": "crop_tomato", "quantity": 10, "unit": "kg"}, headers=fh)
    lid = r.json()["id"]
    # reduce quantity to 0 via update is not allowed (gt=0), so deactivate/activate zero not possible via update.
    # Directly test activate guard by forcing quantity 0 at DB level
    from backend.app.database.domain.agriculture import ProduceListing
    listing = db.query(ProduceListing).filter(ProduceListing.id == lid).first()
    listing.quantity_kg = 0
    listing.status = "inactive"
    db.commit()
    r = client.post(f"/api/v1/listings/mine/{lid}/activate", headers=fh)
    assert r.status_code == 400


def test_sold_listing_visibility(client, db):
    ftoken, _ = _farmer(client, db)
    fh = {"Authorization": f"Bearer {ftoken}"}
    atoken, _ = _buyer(client, db, approved=True)
    ah = {"Authorization": f"Bearer {atoken}"}
    r = client.post("/api/v1/listings", json={"crop_id": "crop_tomato", "quantity": 10, "unit": "kg"}, headers=fh)
    lid = r.json()["id"]
    client.post(f"/api/v1/listings/mine/{lid}/mark-sold", headers=fh)
    r2 = client.get("/api/v1/listings", headers=ah)
    ids = [x["id"] for x in r2.json()["items"]]
    assert lid not in ids
    # detail returns 404
    assert client.get(f"/api/v1/listings/{lid}", headers=ah).status_code == 404


def test_farmer_id_spoofing(client, db):
    # Even if payload included farmer_id, backend ignores it (not in schema)
    t1, _ = _farmer(client, db)
    t2, _ = _farmer(client, db)
    h1 = {"Authorization": f"Bearer {t1}"}
    # attempt to inject farmer_id via extra field
    r = client.post("/api/v1/listings", json={"crop_id": "crop_tomato", "quantity": 10, "unit": "kg",
        "farmer_id": 9999}, headers=h1)
    assert r.status_code in (201, 422)
    if r.status_code == 201:
        # verify ownership is t1's farmer, not 9999
        from backend.app.database.domain.identity import FarmerProfile
        # just ensure listing belongs to a real farmer (not 9999)
        assert r.json()["farmer_id"] != 9999


def test_audit_log_contents(client, db):
    from backend.app.database.domain.platform import AuditLog
    ftoken, _ = _farmer(client, db)
    fh = {"Authorization": f"Bearer {ftoken}"}
    r = client.post("/api/v1/listings", json={"crop_id": "crop_tomato", "quantity": 10, "unit": "kg"}, headers=fh)
    lid = r.json()["id"]
    client.post(f"/api/v1/listings/mine/{lid}/deactivate", headers=fh)
    logs = db.query(AuditLog).filter(AuditLog.entity_type == "produce_listing", AuditLog.entity_id == str(lid)).all()
    actions = [l.action for l in logs]
    assert "listing_created" in actions
    assert "listing_deactivated" in actions