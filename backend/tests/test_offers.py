"""Tests for Phase 3.2.2.2 buyer offers and farmer negotiation."""
from __future__ import annotations

import uuid
from datetime import date

import pytest


def _farmer(client):
    email = f"ofarmer_{uuid.uuid4().hex[:8]}@example.com"
    r = client.post("/api/v1/auth/register/farmer", json={
        "email": email, "password": "FarmerPass1", "full_name": "Offer Farmer",
        "phone": None, "state": "Karnataka", "district": "Kolar",
        "crop_ids": ["crop_tomato"],
    })
    assert r.status_code == 201, r.text
    return {"token": r.json()["access_token"], "user": r.json()["user"],
            "headers": {"Authorization": f"Bearer {r.json()['access_token']}"}}


def _buyer(client, db, approved=False):
    email = f"obuyer_{uuid.uuid4().hex[:8]}@example.com"
    r = client.post("/api/v1/auth/register/buyer", json={
        "email": email, "password": "BuyerPass1", "full_name": "Offer Buyer",
        "phone": None, "organization_name": f"Org {uuid.uuid4().hex[:6]}",
        "industry_name": f"Unit {uuid.uuid4().hex[:6]}", "category": "food_processing",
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
        "crop_id": "crop_tomato", "quantity": quantity, "unit": "kg",
        "grade": "A", "expected_price": price,
    }, headers=farmer["headers"])
    assert r.status_code == 201, r.text
    return r.json()


def _request(client, buyer, listing_id, quantity=5):
    r = client.post("/api/v1/procurement/requests", json={
        "listing_id": listing_id, "quantity_kg": quantity,
        "delivery_date": date.today().isoformat(),
    }, headers=buyer["headers"])
    assert r.status_code == 201, r.text
    return r.json()


def _offer(client, buyer, request_id, price=24, quantity=3, **extra):
    r = client.post(f"/api/v1/procurement/requests/{request_id}/offers", json={
        "offered_price_per_kg": price, "quantity_kg": quantity, **extra,
    }, headers=buyer["headers"])
    assert r.status_code == 201, r.text
    return r.json()


def _setup(client, db, buyer_approved=True):
    farmer = _farmer(client)
    buyer = _buyer(client, db, approved=buyer_approved)
    listing = _listing(client, farmer)
    request = _request(client, buyer, listing["id"])
    return farmer, buyer, listing, request


# ------------------------------------------------------------------ auth --


def test_unauthenticated_cannot_create_offer(client, db):
    r = client.post("/api/v1/procurement/requests/1/offers", json={
        "offered_price_per_kg": 24, "quantity_kg": 2,
    })
    assert r.status_code == 401


def test_unapproved_buyer_cannot_create_offer(client, db):
    buyer = _buyer(client, db, approved=False)
    r = client.post("/api/v1/procurement/requests/1/offers", json={
        "offered_price_per_kg": 24, "quantity_kg": 2,
    }, headers=buyer["headers"])
    assert r.status_code == 403


def test_approved_buyer_creates_pending_offer(client, db):
    farmer, buyer, listing, request = _setup(client, db)
    offer = _offer(client, buyer, request["id"])
    assert offer["status"] == "pending"
    assert offer["actor_role"] == "buyer"
    assert offer["request_id"] == request["id"]
    assert offer["listing_id"] == listing["id"]
    assert offer["offered_price_per_kg"] == 24.0
    assert offer["parent_offer_id"] is None
    assert offer["buyer_organization"]


def test_farmer_cannot_create_buyer_offer(client, db):
    farmer = _farmer(client)
    r = client.post("/api/v1/procurement/requests/1/offers", json={
        "offered_price_per_kg": 24, "quantity_kg": 2,
    }, headers=farmer["headers"])
    assert r.status_code == 403


def test_buyer_cannot_access_another_buyers_offer(client, db):
    farmer, buyer1, listing, request = _setup(client, db)
    offer = _offer(client, buyer1, request["id"])
    buyer2 = _buyer(client, db, approved=True)
    assert client.get(f"/api/v1/procurement/offers/mine/{offer['id']}", headers=buyer2["headers"]).status_code == 404
    assert client.post(f"/api/v1/procurement/offers/mine/{offer['id']}/withdraw", headers=buyer2["headers"]).status_code == 404
    assert client.post(f"/api/v1/procurement/offers/mine/{offer['id']}/accept", headers=buyer2["headers"]).status_code == 404
    # buyer2 also cannot create an offer against buyer1's request
    r = client.post(f"/api/v1/procurement/requests/{request['id']}/offers", json={
        "offered_price_per_kg": 20, "quantity_kg": 2,
    }, headers=buyer2["headers"])
    assert r.status_code == 404


def test_farmer_cannot_access_another_farmers_offer(client, db):
    farmer1, buyer, listing, request = _setup(client, db)
    offer = _offer(client, buyer, request["id"])
    farmer2 = _farmer(client)
    assert client.get(f"/api/v1/procurement/offers/incoming/{offer['id']}", headers=farmer2["headers"]).status_code == 404
    assert client.post(f"/api/v1/procurement/offers/incoming/{offer['id']}/accept", headers=farmer2["headers"]).status_code == 404
    assert client.post(f"/api/v1/procurement/offers/incoming/{offer['id']}/counter", json={
        "offered_price_per_kg": 30,
    }, headers=farmer2["headers"]).status_code == 404


# ------------------------------------------------------------ validation --


@pytest.mark.parametrize("price", [0, -1])
def test_invalid_price_rejected(client, db, price):
    farmer, buyer, listing, request = _setup(client, db)
    r = client.post(f"/api/v1/procurement/requests/{request['id']}/offers", json={
        "offered_price_per_kg": price, "quantity_kg": 2,
    }, headers=buyer["headers"])
    assert r.status_code == 422


@pytest.mark.parametrize("quantity", [0, -1])
def test_invalid_quantity_rejected(client, db, quantity):
    farmer, buyer, listing, request = _setup(client, db)
    r = client.post(f"/api/v1/procurement/requests/{request['id']}/offers", json={
        "offered_price_per_kg": 24, "quantity_kg": quantity,
    }, headers=buyer["headers"])
    assert r.status_code == 422


def test_quantity_above_request_rejected(client, db):
    farmer, buyer, listing, request = _setup(client, db)
    r = client.post(f"/api/v1/procurement/requests/{request['id']}/offers", json={
        "offered_price_per_kg": 24, "quantity_kg": 6,
    }, headers=buyer["headers"])
    assert r.status_code == 400
    assert "request quantity" in r.json()["detail"]["message"].lower()


def test_quantity_above_current_listing_rejected(client, db):
    from backend.app.database.domain.agriculture import ProduceListing
    farmer, buyer, listing, request = _setup(client, db)
    row = db.query(ProduceListing).filter(ProduceListing.id == listing["id"]).first()
    row.quantity_kg = 2
    db.commit()
    r = client.post(f"/api/v1/procurement/requests/{request['id']}/offers", json={
        "offered_price_per_kg": 24, "quantity_kg": 3,
    }, headers=buyer["headers"])
    assert r.status_code == 400
    assert "listing quantity" in r.json()["detail"]["message"].lower()


def test_withdrawn_request_cannot_receive_offers(client, db):
    farmer, buyer, listing, request = _setup(client, db)
    w = client.post(f"/api/v1/procurement/requests/{request['id']}/withdraw", headers=buyer["headers"])
    assert w.status_code == 200
    r = client.post(f"/api/v1/procurement/requests/{request['id']}/offers", json={
        "offered_price_per_kg": 24, "quantity_kg": 2,
    }, headers=buyer["headers"])
    assert r.status_code == 400


def test_declined_request_cannot_receive_offers(client, db):
    farmer, buyer, listing, request = _setup(client, db)
    d = client.post(f"/api/v1/procurement/requests/incoming/{request['id']}/decline", json={
        "reason": "Not available.",
    }, headers=farmer["headers"])
    assert d.status_code == 200
    r = client.post(f"/api/v1/procurement/requests/{request['id']}/offers", json={
        "offered_price_per_kg": 24, "quantity_kg": 2,
    }, headers=buyer["headers"])
    assert r.status_code == 400


def test_unavailable_listing_cannot_receive_offers(client, db):
    farmer, buyer, listing, request = _setup(client, db)
    off = client.post(f"/api/v1/listings/mine/{listing['id']}/deactivate", headers=farmer["headers"])
    assert off.status_code == 200
    r = client.post(f"/api/v1/procurement/requests/{request['id']}/offers", json={
        "offered_price_per_kg": 24, "quantity_kg": 2,
    }, headers=buyer["headers"])
    assert r.status_code == 400


# ------------------------------------------------------------- lifecycle --


def test_farmer_accepts_buyer_offer(client, db):
    farmer, buyer, listing, request = _setup(client, db)
    offer = _offer(client, buyer, request["id"], price=24)
    r = client.post(f"/api/v1/procurement/offers/incoming/{offer['id']}/accept", headers=farmer["headers"])
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "accepted"


def test_farmer_declines_buyer_offer_with_reason(client, db):
    farmer, buyer, listing, request = _setup(client, db)
    offer = _offer(client, buyer, request["id"])
    r = client.post(f"/api/v1/procurement/offers/incoming/{offer['id']}/decline", json={
        "reason": "Price too low.",
    }, headers=farmer["headers"])
    assert r.status_code == 200
    assert r.json()["status"] == "declined"
    assert r.json()["response_note"] == "Price too low."


def test_farmer_counteroffer_creates_child_and_countered_parent(client, db):
    farmer, buyer, listing, request = _setup(client, db)
    offer = _offer(client, buyer, request["id"], price=24)
    r = client.post(f"/api/v1/procurement/offers/incoming/{offer['id']}/counter", json={
        "offered_price_per_kg": 27, "quantity_kg": 3, "message": "Best I can do.",
    }, headers=farmer["headers"])
    body = r.json()
    assert r.status_code == 200, r.text
    assert body["status"] == "pending"
    assert body["actor_role"] == "farmer"
    assert body["parent_offer_id"] == offer["id"]
    assert body["offered_price_per_kg"] == 27.0
    parent = client.get(f"/api/v1/procurement/offers/mine/{offer['id']}", headers=buyer["headers"])
    assert parent.json()["status"] == "countered"


def test_buyer_accepts_farmer_counteroffer(client, db):
    farmer, buyer, listing, request = _setup(client, db)
    offer = _offer(client, buyer, request["id"], price=24)
    counter = client.post(f"/api/v1/procurement/offers/incoming/{offer['id']}/counter", json={
        "offered_price_per_kg": 26,
    }, headers=farmer["headers"]).json()
    r = client.post(f"/api/v1/procurement/offers/mine/{counter['id']}/accept", headers=buyer["headers"])
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "accepted"
    assert r.json()["offered_price_per_kg"] == 26.0


def test_buyer_declines_farmer_counteroffer(client, db):
    farmer, buyer, listing, request = _setup(client, db)
    offer = _offer(client, buyer, request["id"])
    counter = client.post(f"/api/v1/procurement/offers/incoming/{offer['id']}/counter", json={
        "offered_price_per_kg": 30,
    }, headers=farmer["headers"]).json()
    r = client.post(f"/api/v1/procurement/offers/mine/{counter['id']}/decline", json={
        "reason": "Above my budget.",
    }, headers=buyer["headers"])
    assert r.status_code == 200
    assert r.json()["status"] == "declined"
    assert r.json()["response_note"] == "Above my budget."


def test_buyer_counters_farmer_counteroffer(client, db):
    farmer, buyer, listing, request = _setup(client, db)
    offer = _offer(client, buyer, request["id"], price=24)
    farmer_counter = client.post(f"/api/v1/procurement/offers/incoming/{offer['id']}/counter", json={
        "offered_price_per_kg": 28,
    }, headers=farmer["headers"]).json()
    r = client.post(f"/api/v1/procurement/offers/mine/{farmer_counter['id']}/counter", json={
        "offered_price_per_kg": 25.5, "quantity_kg": 3, "message": "Meet in the middle?",
    }, headers=buyer["headers"])
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == "pending"
    assert body["actor_role"] == "buyer"
    assert body["parent_offer_id"] == farmer_counter["id"]
    assert body["offered_price_per_kg"] == 25.5
    parent = client.get(f"/api/v1/procurement/offers/incoming/{farmer_counter['id']}", headers=farmer["headers"])
    assert parent.json()["status"] == "countered"


def test_buyer_withdraws_own_pending_offer(client, db):
    farmer, buyer, listing, request = _setup(client, db)
    offer = _offer(client, buyer, request["id"])
    r = client.post(f"/api/v1/procurement/offers/mine/{offer['id']}/withdraw", headers=buyer["headers"])
    assert r.status_code == 200
    assert r.json()["status"] == "withdrawn"
    # A fresh offer is allowed after withdrawal.
    again = _offer(client, buyer, request["id"], price=23)
    assert again["status"] == "pending"


def test_terminal_offer_cannot_be_reopened(client, db):
    farmer, buyer, listing, request = _setup(client, db)
    offer = _offer(client, buyer, request["id"])
    assert client.post(f"/api/v1/procurement/offers/incoming/{offer['id']}/accept", headers=farmer["headers"]).status_code == 200
    assert client.post(f"/api/v1/procurement/offers/incoming/{offer['id']}/accept", headers=farmer["headers"]).status_code == 400
    assert client.post(f"/api/v1/procurement/offers/incoming/{offer['id']}/counter", json={
        "offered_price_per_kg": 30,
    }, headers=farmer["headers"]).status_code == 400
    assert client.post(f"/api/v1/procurement/offers/mine/{offer['id']}/withdraw", headers=buyer["headers"]).status_code == 400
    # No second live offer after acceptance.
    r = client.post(f"/api/v1/procurement/requests/{request['id']}/offers", json={
        "offered_price_per_kg": 22, "quantity_kg": 2,
    }, headers=buyer["headers"])
    assert r.status_code == 400


def test_duplicate_pending_offer_and_duplicate_accept_rejected(client, db):
    farmer, buyer, listing, request = _setup(client, db)
    offer = _offer(client, buyer, request["id"])
    dup = client.post(f"/api/v1/procurement/requests/{request['id']}/offers", json={
        "offered_price_per_kg": 23, "quantity_kg": 2,
    }, headers=buyer["headers"])
    assert dup.status_code == 400
    first = client.post(f"/api/v1/procurement/offers/incoming/{offer['id']}/accept", headers=farmer["headers"])
    second = client.post(f"/api/v1/procurement/offers/incoming/{offer['id']}/accept", headers=farmer["headers"])
    assert first.status_code == 200
    assert second.status_code == 400


# -------------------------------------------------------------- integrity --


def test_history_preserves_all_negotiation_prices(client, db):
    farmer, buyer, listing, request = _setup(client, db)
    first = _offer(client, buyer, request["id"], price=24)
    second = client.post(f"/api/v1/procurement/offers/incoming/{first['id']}/counter", json={
        "offered_price_per_kg": 26,
    }, headers=farmer["headers"]).json()
    third = client.post(f"/api/v1/procurement/offers/mine/{second['id']}/counter", json={
        "offered_price_per_kg": 24.5,
    }, headers=buyer["headers"]).json()
    fourth = client.post(f"/api/v1/procurement/offers/incoming/{third['id']}/counter", json={
        "offered_price_per_kg": 25,
    }, headers=farmer["headers"]).json()

    history = client.get(f"/api/v1/procurement/offers/mine/{fourth['id']}/history", headers=buyer["headers"])
    assert history.status_code == 200
    items = history.json()["items"]
    assert [i["id"] for i in items] == [first["id"], second["id"], third["id"], fourth["id"]]
    assert [i["offered_price_per_kg"] for i in items] == [24.0, 26.0, 24.5, 25.0]
    assert [i["status"] for i in items] == ["countered", "countered", "countered", "pending"]
    assert items[1]["parent_offer_id"] == first["id"]
    assert items[2]["parent_offer_id"] == second["id"]
    assert items[3]["parent_offer_id"] == third["id"]
    # Farmer sees the same timeline.
    fh = client.get(f"/api/v1/procurement/offers/incoming/{first['id']}/history", headers=farmer["headers"])
    assert [i["offered_price_per_kg"] for i in fh.json()["items"]] == [24.0, 26.0, 24.5, 25.0]


def test_accepted_price_persists(client, db):
    farmer, buyer, listing, request = _setup(client, db)
    offer = _offer(client, buyer, request["id"], price=24)
    counter = client.post(f"/api/v1/procurement/offers/incoming/{offer['id']}/counter", json={
        "offered_price_per_kg": 25.5,
    }, headers=farmer["headers"]).json()
    assert client.post(f"/api/v1/procurement/offers/mine/{counter['id']}/accept", headers=buyer["headers"]).status_code == 200
    detail = client.get(f"/api/v1/procurement/offers/mine/{counter['id']}", headers=buyer["headers"])
    assert detail.status_code == 200
    assert detail.json()["status"] == "accepted"
    assert detail.json()["offered_price_per_kg"] == 25.5


def test_acceptance_does_not_change_listing_or_create_commerce_rows(client, db):
    from backend.app.database.domain.commerce import Contract, Transaction
    farmer, buyer, listing, request = _setup(client, db)
    before = client.get(f"/api/v1/listings/mine/{listing['id']}", headers=farmer["headers"]).json()
    contracts_before = db.query(Contract).count()
    transactions_before = db.query(Transaction).count()

    offer = _offer(client, buyer, request["id"], price=24)
    assert client.post(f"/api/v1/procurement/offers/incoming/{offer['id']}/accept", headers=farmer["headers"]).status_code == 200

    after = client.get(f"/api/v1/listings/mine/{listing['id']}", headers=farmer["headers"]).json()
    assert after["status"] == before["status"]
    assert after["quantity_kg"] == before["quantity_kg"]
    assert db.query(Contract).count() == contracts_before
    assert db.query(Transaction).count() == transactions_before


def test_offer_audit_logs(client, db):
    from backend.app.database.domain.platform import AuditLog
    farmer, buyer, listing, request = _setup(client, db)

    # Accepted negotiation.
    first = _offer(client, buyer, request["id"])
    counter = client.post(f"/api/v1/procurement/offers/incoming/{first['id']}/counter", json={
        "offered_price_per_kg": 26,
    }, headers=farmer["headers"]).json()
    assert client.post(f"/api/v1/procurement/offers/mine/{counter['id']}/accept", headers=buyer["headers"]).status_code == 200

    # Declined negotiation on a separate request.
    request2 = _request(client, buyer, listing["id"])
    second = _offer(client, buyer, request2["id"], price=22)
    assert client.post(f"/api/v1/procurement/offers/incoming/{second['id']}/decline", json={
        "reason": "No.",
    }, headers=farmer["headers"]).status_code == 200

    # Withdrawn negotiation on a third request.
    request3 = _request(client, buyer, listing["id"])
    third = _offer(client, buyer, request3["id"], price=21)
    assert client.post(f"/api/v1/procurement/offers/mine/{third['id']}/withdraw", headers=buyer["headers"]).status_code == 200

    actions = {row.action for row in db.query(AuditLog).filter(AuditLog.entity_type == "buyer_offer").all()}
    assert {
        "offer_created",
        "offer_countered",
        "counteroffer_accepted",
        "offer_declined",
        "offer_withdrawn",
    } <= actions

    logged = db.query(AuditLog).filter(AuditLog.action == "offer_created").first()
    assert logged is not None
    assert logged.entity_id
    assert logged.metadata_json
