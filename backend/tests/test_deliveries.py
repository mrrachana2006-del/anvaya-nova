"""Tests for Phase 3.2.2.4 delivery management."""
from __future__ import annotations

import uuid
from datetime import date

import pytest


def _farmer(client):
    email = f"dfarmer_{uuid.uuid4().hex[:8]}@example.com"
    r = client.post("/api/v1/auth/register/farmer", json={
        "email": email, "password": "FarmerPass1", "full_name": "Delivery Farmer",
        "phone": None, "state": "Karnataka", "district": "Kolar",
        "crop_ids": ["crop_tomato"],
    })
    assert r.status_code == 201, r.text
    return {"token": r.json()["access_token"], "user": r.json()["user"],
            "headers": {"Authorization": f"Bearer {r.json()['access_token']}"}}


def _buyer(client, db, approved=True):
    email = f"dbuyer_{uuid.uuid4().hex[:8]}@example.com"
    r = client.post("/api/v1/auth/register/buyer", json={
        "email": email, "password": "BuyerPass1", "full_name": "Delivery Buyer",
        "phone": None, "organization_name": f"Delivery Org {uuid.uuid4().hex[:6]}",
        "industry_name": f"Delivery Unit {uuid.uuid4().hex[:6]}", "category": "food_processing",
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
    r = client.post(
        f"/api/v1/procurement/offers/incoming/{offer_id}/accept", headers=farmer["headers"]
    )
    assert r.status_code == 200, r.text
    return r.json()


def _setup(client, db, accept=True):
    farmer = _farmer(client)
    buyer = _buyer(client, db)
    listing = _listing(client, farmer)
    request = _request(client, buyer, listing["id"])
    offer = _offer(client, buyer, request["id"])
    accepted = _accept(client, farmer, offer["id"]) if accept else None
    return farmer, buyer, listing, request, offer, accepted


def _confirmed_contract(client, db):
    """Run the full buyer -> farmer -> buyer confirmation cycle for a confirmed contract."""
    farmer, buyer, listing, request, offer, accepted = _setup(client, db)
    contract = client.post(f"/api/v1/contracts/from-offer/{offer['id']}", headers=buyer["headers"]).json()
    client.post(f"/api/v1/contracts/incoming/{contract['id']}/confirm", headers=farmer["headers"])
    client.post(f"/api/v1/contracts/mine/{contract['id']}/confirm", headers=buyer["headers"])
    return farmer, buyer, contract


def _create_delivery(client, farmer, contract_id, **overrides):
    payload = {
        "contract_id": contract_id,
        "scheduled_date": date.today().isoformat(),
        "expected_arrival_date": date.today().isoformat(),
    }
    payload.update(overrides)
    return client.post("/api/v1/deliveries", json=payload, headers=farmer["headers"])


def _full_dispatch_path(client, farmer, delivery_id):
    assert client.patch(
        f"/api/v1/deliveries/mine/{delivery_id}/schedule",
        json={"scheduled_date": date.today().isoformat(), "expected_arrival_date": date.today().isoformat()},
        headers=farmer["headers"],
    ).status_code == 200
    assert client.post(f"/api/v1/deliveries/mine/{delivery_id}/ready", headers=farmer["headers"]).status_code == 200
    dispatch = client.post(
        f"/api/v1/deliveries/mine/{delivery_id}/dispatch",
        json={"vehicle_number": "KA-12-AB-1234", "driver_name": "Ravi Kumar", "transport_reference": "TR-9"},
        headers=farmer["headers"],
    )
    assert dispatch.status_code == 200, dispatch.text
    assert client.post(f"/api/v1/deliveries/mine/{delivery_id}/transit", headers=farmer["headers"]).status_code == 200
    return dispatch


# --------------------------------------------------------------------- auth


def test_delivery_creation_requires_authentication(client):
    assert client.post("/api/v1/deliveries", json={"contract_id": 1}).status_code == 401


# ----------------------------------------------------------- creation rules


def test_delivery_cannot_be_created_from_unconfirmed_contract(client, db):
    farmer, buyer, listing, request, offer, accepted = _setup(client, db)
    contract = client.post(f"/api/v1/contracts/from-offer/{offer['id']}", headers=buyer["headers"]).json()
    client.post(f"/api/v1/contracts/incoming/{contract['id']}/confirm", headers=farmer["headers"])
    # Still pending buyer confirmation -> deliveries blocked.
    r = _create_delivery(client, farmer, contract["id"])
    assert r.status_code == 400
    assert r.json()["detail"]["code"] == "invalid_delivery"


def test_delivery_created_from_confirmed_contract(client, db):
    farmer, buyer, contract = _confirmed_contract(client, db)
    r = _create_delivery(client, farmer, contract["id"], quantity_kg=2.0)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["status"] == "scheduled"
    assert body["contract_id"] == contract["id"]
    assert body["delivery_code"].startswith("DLV-")
    assert body["quantity_kg"] == pytest.approx(2.0)
    assert body["unit"] == "kg"
    assert body["crop_name"] == "Tomato"
    assert body["agreed_price_per_kg"] == pytest.approx(29.0)
    assert body["gross_amount"] == pytest.approx(87.0)
    assert body["buyer_notes"] is None
    assert body["farmer_notes"] is None


def test_delivery_creation_is_scoped_to_contract_parties(client, db):
    farmer, buyer, contract = _confirmed_contract(client, db)
    other_farmer = _farmer(client)
    assert _create_delivery(client, other_farmer, contract["id"]).status_code == 404
    assert _create_delivery(client, buyer, contract["id"]).status_code == 403
    # Unknown contract.
    assert _create_delivery(client, farmer, 999999).status_code == 404


# ------------------------------------------------------- over-allocation --


def test_over_allocation_prevented_across_deliveries(client, db):
    farmer, buyer, contract = _confirmed_contract(client, db)
    first = _create_delivery(client, farmer, contract["id"], quantity_kg=2.0)
    assert first.status_code == 201
    second = _create_delivery(client, farmer, contract["id"], quantity_kg=2.0)
    assert second.status_code == 400
    assert second.json()["detail"]["code"] == "invalid_delivery"


def test_full_quantity_delivery_matches_contract(client, db):
    farmer, buyer, contract = _confirmed_contract(client, db)
    r = _create_delivery(client, farmer, contract["id"], quantity_kg=3.0)
    assert r.status_code == 201
    # Over the frozen contract quantity is rejected even when expressed in fractions.
    assert _create_delivery(client, farmer, contract["id"], quantity_kg=0.5).status_code == 400


# --------------------------------------------------------- lifecycle flow --


def test_full_delivery_lifecycle(client, db):
    farmer, buyer, contract = _confirmed_contract(client, db)
    created = _create_delivery(client, farmer, contract["id"], quantity_kg=3.0)
    assert created.status_code == 201
    delivery_id = created.json()["id"]

    # Dispatch before the delivery is ready for dispatch is rejected.
    assert client.post(f"/api/v1/deliveries/mine/{delivery_id}/dispatch", json={}, headers=farmer["headers"]).status_code == 400
    assert client.patch(
        f"/api/v1/deliveries/mine/{delivery_id}/schedule", json={}, headers=farmer["headers"]
    ).status_code == 200
    assert client.post(f"/api/v1/deliveries/mine/{delivery_id}/ready", headers=farmer["headers"]).status_code == 200
    dispatch = client.post(
        f"/api/v1/deliveries/mine/{delivery_id}/dispatch",
        json={"vehicle_number": "KA-12-AB-1234", "driver_name": "Ravi Kumar", "transport_reference": "TR-9"},
        headers=farmer["headers"],
    )
    assert dispatch.status_code == 200, dispatch.text
    assert dispatch.json()["status"] == "dispatched"
    assert dispatch.json()["vehicle_number"] == "KA-12-AB-1234"

    # A dispatched delivery cannot be re-marked ready.
    assert client.post(f"/api/v1/deliveries/mine/{delivery_id}/ready", headers=farmer["headers"]).status_code == 400
    assert client.post(f"/api/v1/deliveries/mine/{delivery_id}/transit", headers=farmer["headers"]).status_code == 200
    # An in-transit delivery cannot transit again.
    assert client.post(f"/api/v1/deliveries/mine/{delivery_id}/transit", headers=farmer["headers"]).status_code == 400

    incoming = client.get(f"/api/v1/deliveries/incoming/{delivery_id}", headers=buyer["headers"]).json()
    assert incoming["status"] == "in_transit"


def test_lifecycle_transitions_are_guarded(client, db):
    farmer, buyer, contract = _confirmed_contract(client, db)
    delivery_id = _create_delivery(client, farmer, contract["id"], quantity_kg=3.0).json()["id"]

    # Buyer cannot drive the farmer lifecycle.
    assert client.patch(
        f"/api/v1/deliveries/mine/{delivery_id}/schedule", json={}, headers=buyer["headers"]
    ).status_code == 403
    assert client.post(f"/api/v1/deliveries/mine/{delivery_id}/ready", headers=buyer["headers"]).status_code == 403
    assert client.post(f"/api/v1/deliveries/mine/{delivery_id}/transit", headers=buyer["headers"]).status_code == 403
    assert client.post(f"/api/v1/deliveries/mine/{delivery_id}/cancel", json={"reason": "no"}, headers=buyer["headers"]).status_code == 403


# ------------------------------------------------------------- buyer flow --


def test_buyer_acknowledges_delivery_and_rejects_duplicate(client, db):
    farmer, buyer, contract = _confirmed_contract(client, db)
    delivery_id = _create_delivery(client, farmer, contract["id"], quantity_kg=3.0).json()["id"]

    # Acknowledge requires an in-transit delivery (scheduled -> blocked).
    assert client.post(
        f"/api/v1/deliveries/incoming/{delivery_id}/acknowledge",
        json={"received_kg": 3}, headers=buyer["headers"],
    ).status_code == 400

    _full_dispatch_path(client, farmer, delivery_id)

    delivered = client.post(
        f"/api/v1/deliveries/incoming/{delivery_id}/acknowledge",
        json={"received_kg": 3, "buyer_notes": "Received in good condition"}, headers=buyer["headers"],
    )
    assert delivered.status_code == 200, delivered.text
    assert delivered.json()["status"] == "delivered"
    assert delivered.json()["net_received_kg"] == pytest.approx(3.0)
    assert delivered.json()["buyer_notes"] == "Received in good condition"

    repeat = client.post(
        f"/api/v1/deliveries/incoming/{delivery_id}/acknowledge",
        json={"received_kg": 3}, headers=buyer["headers"],
    )
    assert repeat.status_code == 400

    # Invalid quantities are rejected.
    assert client.post(
        f"/api/v1/deliveries/incoming/{delivery_id}/acknowledge",
        json={"received_kg": -1}, headers=buyer["headers"],
    ).status_code == 422
    assert client.post(
        f"/api/v1/deliveries/incoming/{delivery_id}/acknowledge",
        json={"received_kg": 3, "rejected_kg": 5}, headers=buyer["headers"],
    ).status_code == 400


def test_partial_receipt_then_full_receipt(client, db):
    farmer, buyer, contract = _confirmed_contract(client, db)
    delivery_id = _create_delivery(client, farmer, contract["id"], quantity_kg=3.0).json()["id"]
    _full_dispatch_path(client, farmer, delivery_id)

    partial = client.post(
        f"/api/v1/deliveries/incoming/{delivery_id}/acknowledge",
        json={"received_kg": 1, "rejected_kg": 0, "buyer_notes": "1 kg damaged transit seal"}, headers=buyer["headers"],
    )
    assert partial.status_code == 200
    assert partial.json()["status"] == "partially_received"

    final = client.post(
        f"/api/v1/deliveries/incoming/{delivery_id}/acknowledge",
        json={"received_kg": 3, "rejected_kg": 0}, headers=buyer["headers"],
    )
    assert final.status_code == 200
    assert final.json()["status"] == "delivered"


def test_full_rejection_marks_delivery_rejected(client, db):
    farmer, buyer, contract = _confirmed_contract(client, db)
    delivery_id = _create_delivery(client, farmer, contract["id"], quantity_kg=3.0).json()["id"]
    _full_dispatch_path(client, farmer, delivery_id)

    rejected = client.post(
        f"/api/v1/deliveries/incoming/{delivery_id}/acknowledge",
        json={"received_kg": 0, "rejected_kg": 3}, headers=buyer["headers"],
    )
    assert rejected.status_code == 200, rejected.text
    assert rejected.json()["status"] == "rejected"


# --------------------------------------------------------------- cancel ----


def test_delivery_cancellation(client, db):
    farmer, buyer, contract = _confirmed_contract(client, db)
    delivery_id = _create_delivery(client, farmer, contract["id"], quantity_kg=3.0).json()["id"]

    cancelled = client.post(
        f"/api/v1/deliveries/mine/{delivery_id}/cancel",
        json={"reason": "Weather window closed"}, headers=farmer["headers"],
    )
    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json()["status"] == "cancelled"

    # A cancelled delivery cannot transition onwards.
    assert client.post(f"/api/v1/deliveries/mine/{delivery_id}/ready", headers=farmer["headers"]).status_code == 400
    assert client.post(
        f"/api/v1/deliveries/mine/{delivery_id}/cancel",
        json={"reason": "again"}, headers=farmer["headers"],
    ).status_code == 400

    # Reason is mandatory.
    delivery_id2 = _create_delivery(client, farmer, contract["id"], quantity_kg=1.0).json()["id"]
    assert client.post(
        f"/api/v1/deliveries/mine/{delivery_id2}/cancel", json={}, headers=farmer["headers"]
    ).status_code == 422


# ----------------------------------------------------------------- lists --


def test_delivery_lists_are_scoped(client, db):
    farmer, buyer, contract = _confirmed_contract(client, db)
    delivery_id = _create_delivery(client, farmer, contract["id"], quantity_kg=3.0).json()["id"]
    _full_dispatch_path(client, farmer, delivery_id)
    client.post(
        f"/api/v1/deliveries/incoming/{delivery_id}/acknowledge",
        json={"received_kg": 3}, headers=buyer["headers"],
    )

    mine = client.get("/api/v1/deliveries/mine", headers=farmer["headers"]).json()
    assert mine["total"] == 1
    assert mine["items"][0]["id"] == delivery_id

    incoming = client.get("/api/v1/deliveries/incoming", headers=buyer["headers"]).json()
    assert incoming["total"] == 1
    assert incoming["items"][0]["id"] == delivery_id

    # An unrelated farmer sees nothing.
    other = _farmer(client)
    assert client.get("/api/v1/deliveries/mine", headers=other["headers"]).json()["total"] == 0
    # An unapproved buyer cannot reach the incoming list at all.
    unapproved = _buyer(client, db, approved=False)
    assert client.get("/api/v1/deliveries/incoming", headers=unapproved["headers"]).status_code == 403


# ----------------------------------------------------------------- pdf ----


def test_delivery_receipt_pdf(client, db):
    farmer, buyer, contract = _confirmed_contract(client, db)
    delivery_id = _create_delivery(client, farmer, contract["id"], quantity_kg=3.0).json()["id"]
    _full_dispatch_path(client, farmer, delivery_id)
    client.post(
        f"/api/v1/deliveries/incoming/{delivery_id}/acknowledge",
        json={"received_kg": 3}, headers=buyer["headers"],
    )

    farmer_pdf = client.get(f"/api/v1/deliveries/mine/{delivery_id}/receipt.pdf", headers=farmer["headers"])
    assert farmer_pdf.status_code == 200
    assert farmer_pdf.headers["content-type"] == "application/pdf"
    assert farmer_pdf.content.startswith(b"%PDF")

    buyer_pdf = client.get(f"/api/v1/deliveries/incoming/{delivery_id}/receipt.pdf", headers=buyer["headers"])
    assert buyer_pdf.status_code == 200
    assert buyer_pdf.content.startswith(b"%PDF")

    # Unknown delivery -> 404.
    assert client.get("/api/v1/deliveries/incoming/999999/receipt.pdf", headers=buyer["headers"]).status_code == 404


def test_evidence_paths_are_rejected_from_client(client, db):
    farmer, buyer, contract = _confirmed_contract(client, db)

    # A fresh delivery is prepared up to ready-for-dispatch.
    delivery_id = _create_delivery(client, farmer, contract["id"], quantity_kg=1.0).json()["id"]
    client.patch(f"/api/v1/deliveries/mine/{delivery_id}/schedule", json={}, headers=farmer["headers"])
    client.post(f"/api/v1/deliveries/mine/{delivery_id}/ready", headers=farmer["headers"])

    # Client-supplied evidence paths are rejected (no upload endpoint in this phase).
    for payload in (
        {"dispatch_evidence_path": "../../etc/passwd"},
        {"dispatch_evidence_path": "C:\\\\Windows\\\\System32\\\\secrets.txt"},
    ):
        rejected = client.post(
            f"/api/v1/deliveries/mine/{delivery_id}/dispatch",
            json=payload, headers=farmer["headers"],
        )
        assert rejected.status_code == 400
        assert rejected.json()["detail"]["code"] == "invalid_delivery"

    # Acknowledgement evidence paths are likewise rejected.
    delivery2 = _create_delivery(client, farmer, contract["id"], quantity_kg=1.0).json()["id"]
    _full_dispatch_path(client, farmer, delivery2)
    ack_rejected = client.post(
        f"/api/v1/deliveries/incoming/{delivery2}/acknowledge",
        json={"received_kg": 1, "receipt_evidence_path": "/etc/shadow"}, headers=buyer["headers"],
    )
    assert ack_rejected.status_code == 400
    assert ack_rejected.json()["detail"]["code"] == "invalid_delivery"


def test_delivery_actions_are_audited(client, db):
    from backend.app.database.domain.platform import AuditLog

    farmer, buyer, contract = _confirmed_contract(client, db)
    delivery = _create_delivery(client, farmer, contract["id"], quantity_kg=3.0).json()
    delivery_id = delivery["id"]
    _full_dispatch_path(client, farmer, delivery_id)
    client.post(
        f"/api/v1/deliveries/incoming/{delivery_id}/acknowledge",
        json={"received_kg": 3}, headers=buyer["headers"],
    )

    actions = {
        row.action
        for row in db.query(AuditLog).filter(AuditLog.entity_type == "delivery").all()
        if row.entity_id == str(delivery_id)
    }
    assert {"delivery_created", "delivery_scheduled", "delivery_ready", "delivery_dispatched",
            "delivery_in_transit", "delivery_acknowledged"}.issubset(actions)

    history = client.get(f"/api/v1/deliveries/mine/{delivery_id}/history", headers=farmer["headers"]).json()
    assert [entry["action"] for entry in history["entries"]] == [
        "delivery_created", "delivery_scheduled", "delivery_ready",
        "delivery_dispatched", "delivery_in_transit", "delivery_acknowledged",
    ]
    assert history["entries"][0]["previous_status"] is None
    assert history["entries"][-1]["status"] == "delivered"


def _setup_large(client, db):
    farmer = _farmer(client)
    buyer = _buyer(client, db)
    listing = _listing(client, farmer, quantity=200, price=25)
    request = _request(client, buyer, listing["id"], quantity=100)
    offer = _offer(client, buyer, request["id"], price=29, quantity=100)
    accepted = _accept(client, farmer, offer["id"])
    return farmer, buyer, listing, request, offer, accepted


def test_concurrent_delivery_creation_does_not_overallocate(client, db):
    import threading

    farmer, buyer, listing, request, offer, accepted = _setup_large(client, db)
    contract = client.post(f"/api/v1/contracts/from-offer/{offer['id']}", headers=buyer["headers"]).json()
    client.post(f"/api/v1/contracts/incoming/{contract['id']}/confirm", headers=farmer["headers"])
    client.post(f"/api/v1/contracts/mine/{contract['id']}/confirm", headers=buyer["headers"])

    results = []
    barrier = threading.Barrier(2)

    def worker():
        barrier.wait()
        r = client.post(
            "/api/v1/deliveries",
            json={"contract_id": contract["id"], "quantity_kg": 60.0},
            headers=farmer["headers"],
        )
        results.append(r.status_code)

    t1 = threading.Thread(target=worker)
    t2 = threading.Thread(target=worker)
    t1.start()
    t2.start()
    t1.join()
    t2.join()

    assert results.count(201) <= 1, results
    mine = client.get("/api/v1/deliveries/mine", headers=farmer["headers"]).json()
    total = sum(item["quantity_kg"] for item in mine["items"])
    assert total <= 100.0, total