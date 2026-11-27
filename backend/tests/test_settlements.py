"""Tests for Phase 3.2.2.5 settlement management."""
from __future__ import annotations

import uuid
from datetime import date

import pytest


def _farmer(client):
    email = f"sffarmer_{uuid.uuid4().hex[:8]}@example.com"
    r = client.post("/api/v1/auth/register/farmer", json={
        "email": email, "password": "FarmerPass1", "full_name": "Settle Farmer",
        "phone": None, "state": "Karnataka", "district": "Kolar",
        "crop_ids": ["crop_tomato"],
    })
    assert r.status_code == 201, r.text
    return {"token": r.json()["access_token"], "user": r.json()["user"],
            "headers": {"Authorization": f"Bearer {r.json()['access_token']}"}}


def _buyer(client, db, approved=True):
    email = f"sbuyer_{uuid.uuid4().hex[:8]}@example.com"
    r = client.post("/api/v1/auth/register/buyer", json={
        "email": email, "password": "BuyerPass1", "full_name": "Settle Buyer",
        "phone": None, "organization_name": f"Settle Org {uuid.uuid4().hex[:6]}",
        "industry_name": f"Settle Unit {uuid.uuid4().hex[:6]}", "category": "food_processing",
        "state": "Karnataka", "district": "Kolar",
    })
    assert r.status_code == 201, r.text
    token = r.json()["access_token"]
    uid = r.json()["user"]["id"]
    if approved:
        from backend.app.database.domain.enums import VerificationStatus
        from backend.app.database.domain.identity import BuyerProfile
        bp = db.query(BuyerProfile).filter(BuyerProfile.user_id == uid).first()
        bp.is_approved = True
        bp.verification = VerificationStatus.VERIFIED
        db.commit()
    return {"token": token, "user": r.json()["user"],
            "headers": {"Authorization": f"Bearer {token}"}}


def _listing(client, farmer, quantity=10, price=25):
    r = client.post("/api/v1/listings", json={
        "crop_id": "crop_tomato", "variety": "Roma", "quantity": quantity, "unit": "kg",
        "grade": "A", "freshness": "Fresh", "expected_price": price,
    }, headers=farmer["headers"])
    assert r.status_code == 201, r.text
    return r.json()


def _request(client, buyer, listing_id, quantity=5):
    r = client.post("/api/v1/procurement/requests", json={
        "listing_id": listing_id, "quantity_kg": quantity,
        "delivery_location": "Kolar APMC yard",
        "delivery_date": date.today().isoformat(),
    }, headers=buyer["headers"])
    assert r.status_code == 201, r.text
    return r.json()


def _offer(client, buyer, request_id, price=29, quantity=3):
    r = client.post(f"/api/v1/procurement/requests/{request_id}/offers", json={
        "offered_price_per_kg": price, "quantity_kg": quantity,
        "delivery_terms": "Ex-farm, buyer arranges pickup",
    }, headers=buyer["headers"])
    assert r.status_code == 201, r.text
    return r.json()


def _accept(client, farmer, offer_id):
    r = client.post(f"/api/v1/procurement/offers/incoming/{offer_id}/accept", headers=farmer["headers"])
    assert r.status_code == 200, r.text
    return r.json()


def _confirmed_contract(client, db):
    farmer = _farmer(client)
    buyer = _buyer(client, db)
    listing = _listing(client, farmer)
    request = _request(client, buyer, listing["id"])
    offer = _offer(client, buyer, request["id"])
    accepted = _accept(client, farmer, offer["id"])
    contract = client.post(f"/api/v1/contracts/from-offer/{offer['id']}", headers=buyer["headers"]).json()
    client.post(f"/api/v1/contracts/incoming/{contract['id']}/confirm", headers=farmer["headers"])
    client.post(f"/api/v1/contracts/mine/{contract['id']}/confirm", headers=buyer["headers"])
    return farmer, buyer, contract


def _delivered_delivery(client, farmer, buyer, contract_id):
    r = client.post("/api/v1/deliveries", json={"contract_id": contract_id, "quantity_kg": 3.0}, headers=farmer["headers"])
    assert r.status_code == 201, r.text
    did = r.json()["id"]
    client.patch(f"/api/v1/deliveries/mine/{did}/schedule", json={}, headers=farmer["headers"])
    client.post(f"/api/v1/deliveries/mine/{did}/ready", headers=farmer["headers"])
    client.post(f"/api/v1/deliveries/mine/{did}/dispatch", json={"vehicle_number": "KA-1"}, headers=farmer["headers"])
    client.post(f"/api/v1/deliveries/mine/{did}/transit", headers=farmer["headers"])
    client.post(f"/api/v1/deliveries/incoming/{did}/acknowledge", json={"received_kg": 3}, headers=buyer["headers"])
    return did


def test_settlement_requires_auth(client):
    assert client.post("/api/v1/settlements", json={"delivery_id": 1}).status_code == 401


def test_settlement_created_from_delivered_delivery(client, db):
    farmer, buyer, contract = _confirmed_contract(client, db)
    did = _delivered_delivery(client, farmer, buyer, contract["id"])
    r = client.post("/api/v1/settlements", json={"delivery_id": did, "transport_charge": 5, "remarks": "ok"}, headers=farmer["headers"])
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["quantity_received_kg"] == 3.0
    assert body["agreed_price_per_kg"] == 29.0
    assert body["gross_amount"] == 87.0
    assert body["transport_charge"] == 5.0
    assert body["net_payable"] == 82.0
    assert body["payment_status"] == "pending"
    assert body["settlement_code"].startswith("STL-")
    assert body["contract_code"] == contract["contract_code"]


def test_settlement_rejected_from_nondelivered_delivery(client, db):
    farmer, buyer, contract = _confirmed_contract(client, db)
    r = client.post("/api/v1/deliveries", json={"contract_id": contract["id"], "quantity_kg": 3.0}, headers=farmer["headers"])
    did = r.json()["id"]
    # Still scheduled -> not eligible.
    r2 = client.post("/api/v1/settlements", json={"delivery_id": did}, headers=farmer["headers"])
    assert r2.status_code == 400


def test_settlement_one_per_delivery(client, db):
    farmer, buyer, contract = _confirmed_contract(client, db)
    did = _delivered_delivery(client, farmer, buyer, contract["id"])
    assert client.post("/api/v1/settlements", json={"delivery_id": did}, headers=farmer["headers"]).status_code == 201
    dup = client.post("/api/v1/settlements", json={"delivery_id": did}, headers=farmer["headers"])
    assert dup.status_code == 400


def test_settlement_scoped_to_farmer(client, db):
    farmer, buyer, contract = _confirmed_contract(client, db)
    did = _delivered_delivery(client, farmer, buyer, contract["id"])
    other = _farmer(client)
    assert client.post("/api/v1/settlements", json={"delivery_id": did}, headers=other["headers"]).status_code == 404
    assert client.get("/api/v1/settlements/incoming", headers=buyer["headers"]).status_code == 200


def test_settlement_lists_and_pdf(client, db):
    farmer, buyer, contract = _confirmed_contract(client, db)
    did = _delivered_delivery(client, farmer, buyer, contract["id"])
    created = client.post("/api/v1/settlements", json={"delivery_id": did}, headers=farmer["headers"]).json()
    code = created["settlement_code"]

    mine = client.get("/api/v1/settlements/mine", headers=farmer["headers"]).json()
    assert mine["total"] == 1
    incoming = client.get("/api/v1/settlements/incoming", headers=buyer["headers"]).json()
    assert incoming["total"] == 1

    pdf = client.get(f"/api/v1/settlements/mine/{code}/slip.pdf", headers=farmer["headers"])
    assert pdf.status_code == 200
    assert pdf.content.startswith(b"%PDF")
    buyer_pdf = client.get(f"/api/v1/settlements/incoming/{code}/slip.pdf", headers=buyer["headers"])
    assert buyer_pdf.status_code == 200


def test_settlement_payment_bookkeeping(client, db):
    farmer, buyer, contract = _confirmed_contract(client, db)
    did = _delivered_delivery(client, farmer, buyer, contract["id"])
    code = client.post("/api/v1/settlements", json={"delivery_id": did}, headers=farmer["headers"]).json()["settlement_code"]
    r = client.patch(f"/api/v1/settlements/mine/{code}/payment", json={"payment_status": "paid", "payment_reference": "REF-1", "payment_date": "2026-11-17T10:00:00"}, headers=farmer["headers"])
    assert r.status_code == 200
    assert r.json()["payment_status"] == "paid"
    assert r.json()["payment_reference"] == "REF-1"


def test_settlement_authorization(client, db):
    farmer, buyer, contract = _confirmed_contract(client, db)
    did = _delivered_delivery(client, farmer, buyer, contract["id"])
    # Buyer cannot create a settlement.
    assert client.post("/api/v1/settlements", json={"delivery_id": did}, headers=buyer["headers"]).status_code in (403, 404)
    code = client.post("/api/v1/settlements", json={"delivery_id": did}, headers=farmer["headers"]).json()["settlement_code"]
    # Farmer cannot view buyer-scoped incoming list item as buyer-only; buyer can view incoming.
    assert client.get(f"/api/v1/settlements/incoming/{code}", headers=buyer["headers"]).status_code == 200
    # Farmer cannot access incoming endpoint.
    assert client.get("/api/v1/settlements/incoming", headers=farmer["headers"]).status_code == 403
    farmer, buyer, contract = _confirmed_contract(client, db)
    did = _delivered_delivery(client, farmer, buyer, contract["id"])
    r = client.post("/api/v1/settlements", json={"delivery_id": did, "other_deductions": 1000}, headers=farmer["headers"])
    assert r.status_code == 400

def test_concurrent_settlement_creation_one_per_delivery(client, db):
    import threading

    farmer, buyer, contract = _confirmed_contract(client, db)
    did = _delivered_delivery(client, farmer, buyer, contract["id"])

    results = []
    barrier = threading.Barrier(2)

    def worker():
        barrier.wait()
        r = client.post("/api/v1/settlements", json={"delivery_id": did}, headers=farmer["headers"])
        results.append(r.status_code)

    t1 = threading.Thread(target=worker)
    t2 = threading.Thread(target=worker)
    t1.start()
    t2.start()
    t1.join()
    t2.join()

    assert results.count(201) <= 1, results