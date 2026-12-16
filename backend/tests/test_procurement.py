"""Tests for Phase 3.2.2.1 buyer procurement requests."""
from __future__ import annotations

import uuid
from datetime import date, timedelta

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
        from backend.app.database.domain.enums import VerificationStatus
        bp = db.query(BuyerProfile).filter(BuyerProfile.user_id == uid).first()
        bp.is_approved = True
        bp.verification = VerificationStatus.VERIFIED
        db.commit()
    return token, r.json()["user"]


def _create_listing(client, farmer_token):
    r = client.post("/api/v1/listings", json={"crop_id": "crop_tomato", "quantity": 10, "unit": "kg",
                                            "grade": "A", "expected_price": 25}, headers={"Authorization": f"Bearer {farmer_token}"})
    assert r.status_code == 201, r.text
    return r.json()


def test_buyer_unauthenticated_cannot_request(client, db):
    r = client.post("/api/v1/procurement/requests", json={"listing_id": 1, "quantity_kg": 2, "delivery_date": date.today().isoformat()})
    assert r.status_code == 401


def test_unapproved_buyer_cannot_request(client, db):
    btoken, _ = _buyer(client, db, approved=False)
    bh = {"Authorization": f"Bearer {btoken}"}
    lid = _create_listing(client, _farmer(client, db)[0])["id"]
    r = client.post(f"/api/v1/procurement/requests", json={"listing_id": lid, "quantity_kg": 2, "delivery_date": date.today().isoformat()}, headers=bh)
    assert r.status_code == 403


def test_approved_buyer_can_create_request(client, db):
    ftoken, _ = _farmer(client, db)
    fh = {"Authorization": f"Bearer {ftoken}"}
    listing = _create_listing(client, ftoken)
    lid = listing["id"]
    btoken, _ = _buyer(client, db, approved=True)
    bh = {"Authorization": f"Bearer {btoken}"}
    r = client.post("/api/v1/procurement/requests", json={"listing_id": lid, "quantity_kg": 3, "delivery_date": date.today().isoformat()}, headers=bh)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["status"] == "pending"
    assert body["quantity_kg"] == 3.0
    assert body["listing_id"] == lid


def test_farmer_cannot_create_procurement_request(client, db):
    ftoken, _ = _farmer(client, db)
    fh = {"Authorization": f"Bearer {ftoken}"}
    r = client.post("/api/v1/procurement/requests", json={"listing_id": 1, "quantity_kg": 2, "delivery_date": date.today().isoformat()}, headers=fh)
    assert r.status_code == 403


def test_request_against_invalid_listing(client, db):
    btoken, _ = _buyer(client, db, approved=True)
    bh = {"Authorization": f"Bearer {btoken}"}
    r = client.post("/api/v1/procurement/requests", json={"listing_id": 999999, "quantity_kg": 2, "delivery_date": date.today().isoformat()}, headers=bh)
    assert r.status_code == 404


def test_request_validation_errors(client, db):
    ftoken, _ = _farmer(client, db)
    fh = {"Authorization": f"Bearer {ftoken}"}
    listing = _create_listing(client, ftoken)
    lid = listing["id"]
    btoken, _ = _buyer(client, db, approved=True)
    bh = {"Authorization": f"Bearer {btoken}"}

    # quantity must be positive
    r = client.post("/api/v1/procurement/requests", json={"listing_id": lid, "quantity_kg": 0, "delivery_date": date.today().isoformat()}, headers=bh)
    assert r.status_code == 422
    r = client.post("/api/v1/procurement/requests", json={"listing_id": lid, "quantity_kg": -5, "delivery_date": date.today().isoformat()}, headers=bh)
    assert r.status_code == 422
    # delivery date is required
    r = client.post("/api/v1/procurement/requests", json={"listing_id": lid, "quantity_kg": 2}, headers=bh)
    assert r.status_code == 422
    # delivery date cannot be in the past
    r = client.post("/api/v1/procurement/requests", json={"listing_id": lid, "quantity_kg": 2, "delivery_date": (date.today() - timedelta(days=3)).isoformat()}, headers=bh)
    assert r.status_code == 400
    # requested quantity cannot exceed availability
    r = client.post("/api/v1/procurement/requests", json={"listing_id": lid, "quantity_kg": 20, "delivery_date": date.today().isoformat()}, headers=bh)
    assert r.status_code == 400


def test_request_against_unavailable_listing_rejected(client, db):
    ftoken, _ = _farmer(client, db)
    fh = {"Authorization": f"Bearer {ftoken}"}
    listing = _create_listing(client, ftoken)
    lid = listing["id"]
    client.post(f"/api/v1/listings/mine/{lid}/deactivate", headers=fh)
    btoken, _ = _buyer(client, db, approved=True)
    bh = {"Authorization": f"Bearer {btoken}"}
    r = client.post("/api/v1/procurement/requests", json={"listing_id": lid, "quantity_kg": 2, "delivery_date": date.today().isoformat()}, headers=bh)
    assert r.status_code == 400

    client.post(f"/api/v1/listings/mine/{lid}/mark-sold", headers=fh)
    r = client.post("/api/v1/procurement/requests", json={"listing_id": lid, "quantity_kg": 2, "delivery_date": date.today().isoformat()}, headers=bh)
    assert r.status_code == 400


def test_request_does_not_change_listing_or_create_commerce_records(client, db):
    from backend.app.database.domain.commerce import Contract, Transaction
    ftoken, _ = _farmer(client, db)
    fh = {"Authorization": f"Bearer {ftoken}"}
    listing = _create_listing(client, ftoken)
    lid = listing["id"]
    btoken, _ = _buyer(client, db, approved=True)
    bh = {"Authorization": f"Bearer {btoken}"}
    contracts_before = db.query(Contract).count()
    transactions_before = db.query(Transaction).count()
    r = client.post("/api/v1/procurement/requests", json={"listing_id": lid, "quantity_kg": 4, "delivery_date": date.today().isoformat()}, headers=bh)
    assert r.status_code == 201
    # listing quantity is untouched
    mine = client.get("/api/v1/listings/mine", headers=fh).json()
    assert any(l["id"] == lid for l in mine["items"])
    assert next(l for l in mine["items"] if l["id"] == lid)["quantity_kg"] == 10.0
    assert next(l for l in mine["items"] if l["id"] == lid)["status"] == "published"
    # this request created no contract / transaction rows
    assert db.query(Contract).count() == contracts_before
    assert db.query(Transaction).count() == transactions_before


def test_buyer_lifecycle_withdraw_and_farmer_decline(client, db):
    ftoken, _ = _farmer(client, db)
    fh = {"Authorization": f"Bearer {ftoken}"}
    listing = _create_listing(client, ftoken)
    lid = listing["id"]
    btoken, _ = _buyer(client, db, approved=True)
    bh = {"Authorization": f"Bearer {btoken}"}
    created = client.post("/api/v1/procurement/requests", json={"listing_id": lid, "quantity_kg": 2, "delivery_date": date.today().isoformat()}, headers=bh)
    assert created.status_code == 201
    rid = created.json()["id"]

    # buyer withdraws own pending request
    w = client.post(f"/api/v1/procurement/requests/{rid}/withdraw", headers=bh)
    assert w.status_code == 200
    assert w.json()["status"] == "withdrawn"
    # terminal status cannot be reopened
    w2 = client.post(f"/api/v1/procurement/requests/{rid}/withdraw", headers=bh)
    assert w2.status_code == 400

    # farmer declines a fresh pending request
    listing2 = _create_listing(client, ftoken)
    lid2 = listing2["id"]
    created2 = client.post("/api/v1/procurement/requests", json={"listing_id": lid2, "quantity_kg": 2, "delivery_date": date.today().isoformat()}, headers=bh)
    assert created2.status_code == 201
    rid2 = created2.json()["id"]
    d = client.post(f"/api/v1/procurement/requests/incoming/{rid2}/decline", json={"reason": "Quality below requirement."}, headers=fh)
    assert d.status_code == 200
    assert d.json()["status"] == "declined"
    assert d.json()["decline_reason"] == "Quality below requirement."
    # buyer can see the outcome and the farmer's reason
    mine = client.get(f"/api/v1/procurement/requests/mine/{rid2}", headers=bh)
    assert mine.status_code == 200
    assert mine.json()["status"] == "declined"
    assert mine.json()["decline_reason"] == "Quality below requirement."
    # terminal status cannot be changed again
    d2 = client.post(f"/api/v1/procurement/requests/incoming/{rid2}/decline", json={"reason": "Too late."}, headers=fh)
    assert d2.status_code == 400

    # farmer sees incoming requests for their listings
    incoming = client.get("/api/v1/procurement/requests/incoming", headers=fh)
    assert incoming.status_code == 200
    assert incoming.json()["total"] >= 2


def test_farmer_cannot_access_other_farmers_requests(client, db):
    ftoken1, _ = _farmer(client, db)
    ftoken2, _ = _farmer(client, db)
    fh1 = {"Authorization": f"Bearer {ftoken1}"}
    fh2 = {"Authorization": f"Bearer {ftoken2}"}
    listing = _create_listing(client, ftoken1)
    lid = listing["id"]
    btoken, _ = _buyer(client, db, approved=True)
    bh = {"Authorization": f"Bearer {btoken}"}
    created = client.post("/api/v1/procurement/requests", json={"listing_id": lid, "quantity_kg": 2, "delivery_date": date.today().isoformat()}, headers=bh)
    assert created.status_code == 201
    rid = created.json()["id"]
    # farmer2 cannot see/decline farmer1's incoming request
    assert client.get(f"/api/v1/procurement/requests/incoming/{rid}", headers=fh2).status_code == 404
    assert client.post(f"/api/v1/procurement/requests/incoming/{rid}/decline", json={}, headers=fh2).status_code == 404


def test_buyer_cannot_access_other_buyers_requests(client, db):
    ftoken, _ = _farmer(client, db)
    fh = {"Authorization": f"Bearer {ftoken}"}
    listing = _create_listing(client, ftoken)
    lid = listing["id"]
    btoken1, _ = _buyer(client, db, approved=True)
    btoken2, _ = _buyer(client, db, approved=True)
    bh1 = {"Authorization": f"Bearer {btoken1}"}
    bh2 = {"Authorization": f"Bearer {btoken2}"}
    created = client.post("/api/v1/procurement/requests", json={"listing_id": lid, "quantity_kg": 2, "delivery_date": date.today().isoformat()}, headers=bh1)
    assert created.status_code == 201
    rid = created.json()["id"]
    assert client.get(f"/api/v1/procurement/requests/mine/{rid}", headers=bh2).status_code == 404
    assert client.post(f"/api/v1/procurement/requests/{rid}/withdraw", headers=bh2).status_code == 404
    # buyer2 can see their own (empty) request list
    mine = client.get("/api/v1/procurement/requests/mine", headers=bh2)
    assert mine.status_code == 200
    assert mine.json()["total"] >= 0


def test_procurement_audit_logs(client, db):
    from backend.app.database.domain.platform import AuditLog
    ftoken, _ = _farmer(client, db)
    fh = {"Authorization": f"Bearer {ftoken}"}
    listing = _create_listing(client, ftoken)
    lid = listing["id"]
    btoken, _ = _buyer(client, db, approved=True)
    bh = {"Authorization": f"Bearer {btoken}"}
    created = client.post("/api/v1/procurement/requests", json={"listing_id": lid, "quantity_kg": 2, "delivery_date": date.today().isoformat()}, headers=bh)
    assert created.status_code == 201
    rid = created.json()["id"]
    client.post(f"/api/v1/procurement/requests/{rid}/withdraw", headers=bh)
    client.get(f"/api/v1/procurement/requests/mine/{rid}", headers=bh)
    created2 = client.post("/api/v1/procurement/requests", json={"listing_id": lid, "quantity_kg": 1, "delivery_date": date.today().isoformat()}, headers=bh)
    assert created2.status_code == 201
    declined = client.post(
        f"/api/v1/procurement/requests/incoming/{created2.json()['id']}/decline",
        json={"reason": "Audit check."},
        headers=fh,
    )
    assert declined.status_code == 200
    logs = db.query(AuditLog).filter(AuditLog.action.like("procurement%")).all()
    actions = sorted({l.action for l in logs})
    assert "procurement_requested" in actions
    assert "procurement_withdrawn" in actions
    assert "procurement_declined" in actions
