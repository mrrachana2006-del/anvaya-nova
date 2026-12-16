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


def _settlement_from(client, db):
    farmer, buyer, contract = _confirmed_contract(client, db)
    did = _delivered_delivery(client, farmer, buyer, contract["id"])
    created = client.post("/api/v1/settlements", json={
        "delivery_id": did, "transport_charge": 5, "other_deductions": 2,
    }, headers=farmer["headers"])
    assert created.status_code == 201, created.text
    return farmer, buyer, created.json()


def _audit_rows(db, action, code=None):
    from backend.app.database.domain.platform import AuditLog
    query = db.query(AuditLog).filter(AuditLog.action == action)
    if code is not None:
        query = query.filter(AuditLog.metadata_json.contains(code))
    return query.all()


def test_settlement_payment_bookkeeping(client, db):
    """SEC-02: buyer records payment; farmer separately acknowledges receipt."""
    farmer, buyer, settlement = _settlement_from(client, db)
    code = settlement["settlement_code"]
    original = {
        "gross_amount": settlement["gross_amount"],
        "deductions_total": settlement["deductions_total"],
        "net_payable": settlement["net_payable"],
    }

    # Farmer cannot record payment details.
    farmer_payment = client.patch(
        f"/api/v1/settlements/mine/{code}/payment",
        json={"payment_status": "paid", "payment_reference": "FARMER-REF", "payment_date": "2026-11-17T10:00:00"},
        headers=farmer["headers"],
    )
    assert farmer_payment.status_code == 403

    # Farmer cannot acknowledge before the buyer records payment.
    early = client.post(f"/api/v1/settlements/mine/{code}/verify-payment", headers=farmer["headers"])
    assert early.status_code == 400

    # Buyer records an incomplete "paid" payment → rejected.
    incomplete = client.patch(
        f"/api/v1/settlements/incoming/{code}/payment",
        json={"payment_status": "paid"},
        headers=buyer["headers"],
    )
    assert incomplete.status_code == 422

    # Buyer records a valid payment.
    paid = client.patch(
        f"/api/v1/settlements/incoming/{code}/payment",
        json={"payment_status": "paid", "payment_reference": "REF-1", "payment_date": "2026-11-17T10:00:00"},
        headers=buyer["headers"],
    )
    assert paid.status_code == 200, paid.text
    assert paid.json()["payment_status"] == "paid"
    assert paid.json()["payment_reference"] == "REF-1"
    assert paid.json()["payment_verified"] is False

    # Farmer acknowledges receipt; the buyer cannot do it for them.
    buyer_ack = client.post(f"/api/v1/settlements/mine/{code}/verify-payment", headers=buyer["headers"])
    assert buyer_ack.status_code == 403
    ack = client.post(f"/api/v1/settlements/mine/{code}/verify-payment", headers=farmer["headers"])
    assert ack.status_code == 200, ack.text
    assert ack.json()["payment_verified"] is True
    assert ack.json()["verified_at"] is not None
    assert ack.json()["verified_by_user_id"] == farmer["user"]["id"]

    # Financial values are unchanged throughout.
    final = client.get(f"/api/v1/settlements/mine/{code}", headers=farmer["headers"]).json()
    for key, value in original.items():
        assert final[key] == value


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


# --- SEC-02: payment bookkeeping --------------------------------------------

def test_buyer_records_payment_details(client, db):
    farmer, buyer, settlement = _settlement_from(client, db)
    code = settlement["settlement_code"]
    r = client.patch(
        f"/api/v1/settlements/incoming/{code}/payment",
        json={"payment_status": "processing", "payment_reference": "BANK-77", "payment_date": "2026-11-20"},
        headers=buyer["headers"],
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["payment_status"] == "processing"
    assert body["payment_reference"] == "BANK-77"
    assert body["payment_date"].startswith("2026-11-20")


def test_buyer_marks_settlement_paid(client, db):
    farmer, buyer, settlement = _settlement_from(client, db)
    code = settlement["settlement_code"]
    r = client.patch(
        f"/api/v1/settlements/incoming/{code}/payment",
        json={"payment_status": "paid", "payment_reference": "UTR-991", "payment_date": "2026-11-21"},
        headers=buyer["headers"],
    )
    assert r.status_code == 200
    assert r.json()["payment_status"] == "paid"
    assert r.json()["payment_verified"] is False


def test_unapproved_buyer_cannot_record_payment(client, db):
    farmer, buyer, settlement = _settlement_from(client, db)
    unapproved = _buyer(client, db, approved=False)
    r = client.patch(
        f"/api/v1/settlements/incoming/{settlement['settlement_code']}/payment",
        json={"payment_status": "paid", "payment_reference": "X", "payment_date": "2026-11-21"},
        headers=unapproved["headers"],
    )
    assert r.status_code == 403


def test_other_buyer_cannot_update_settlement(client, db):
    farmer, buyer, settlement = _settlement_from(client, db)
    other_buyer = _buyer(client, db)
    r = client.patch(
        f"/api/v1/settlements/incoming/{settlement['settlement_code']}/payment",
        json={"payment_status": "paid", "payment_reference": "OTHER", "payment_date": "2026-11-21"},
        headers=other_buyer["headers"],
    )
    assert r.status_code == 404


def test_farmer_cannot_record_payment(client, db):
    farmer, buyer, settlement = _settlement_from(client, db)
    code = settlement["settlement_code"]
    for payload in (
        {"payment_status": "paid", "payment_reference": "F1", "payment_date": "2026-11-21"},
        {"payment_status": "processing", "payment_reference": "F2", "payment_date": "2026-11-21"},
    ):
        r = client.patch(f"/api/v1/settlements/mine/{code}/payment", json=payload, headers=farmer["headers"])
        assert r.status_code == 403


def test_farmer_cannot_modify_payment_reference_or_date(client, db):
    farmer, buyer, settlement = _settlement_from(client, db)
    code = settlement["settlement_code"]
    r = client.patch(
        f"/api/v1/settlements/mine/{code}/payment",
        json={"payment_status": "paid", "payment_reference": "FORGED", "payment_date": "2020-01-01"},
        headers=farmer["headers"],
    )
    assert r.status_code == 403
    r2 = client.patch(
        f"/api/v1/settlements/mine/{code}",
        json={"remarks": "ok", "payment_reference": "FORGED", "payment_date": "2020-01-01"},
        headers=farmer["headers"],
    )
    assert r2.status_code == 200
    assert r2.json()["payment_reference"] is None
    assert r2.json()["payment_date"] is None


def test_farmer_cannot_modify_deductions(client, db):
    farmer, buyer, settlement = _settlement_from(client, db)
    code = settlement["settlement_code"]
    for field in ("transport_charge", "processing_charge", "other_deductions"):
        r = client.patch(
            f"/api/v1/settlements/mine/{code}",
            json={field: 999},
            headers=farmer["headers"],
        )
        assert r.status_code == 400, (field, r.text)
    final = client.get(f"/api/v1/settlements/mine/{code}", headers=farmer["headers"]).json()
    assert final["transport_charge"] == 5
    assert final["other_deductions"] == 2


def test_farmer_cannot_modify_net_payable(client, db):
    farmer, buyer, settlement = _settlement_from(client, db)
    code = settlement["settlement_code"]
    original = settlement["net_payable"]
    r = client.patch(
        f"/api/v1/settlements/mine/{code}",
        json={"remarks": "note", "net_payable": 1},
        headers=farmer["headers"],
    )
    assert r.status_code == 200
    assert r.json()["net_payable"] == original


def test_another_farmer_cannot_acknowledge(client, db):
    farmer, buyer, settlement = _settlement_from(client, db)
    other_farmer = _farmer(client)
    code = settlement["settlement_code"]
    client.patch(
        f"/api/v1/settlements/incoming/{code}/payment",
        json={"payment_status": "paid", "payment_reference": "REF-9", "payment_date": "2026-11-21"},
        headers=buyer["headers"],
    )
    r = client.post(f"/api/v1/settlements/mine/{code}/verify-payment", headers=other_farmer["headers"])
    assert r.status_code == 404


def test_acknowledgement_is_idempotent(client, db):
    farmer, buyer, settlement = _settlement_from(client, db)
    code = settlement["settlement_code"]
    client.patch(
        f"/api/v1/settlements/incoming/{code}/payment",
        json={"payment_status": "paid", "payment_reference": "REF-9", "payment_date": "2026-11-21"},
        headers=buyer["headers"],
    )
    first = client.post(f"/api/v1/settlements/mine/{code}/verify-payment", headers=farmer["headers"])
    second = client.post(f"/api/v1/settlements/mine/{code}/verify-payment", headers=farmer["headers"])
    assert first.status_code == 200 and second.status_code == 200
    assert first.json()["verified_at"] == second.json()["verified_at"]
    assert len(_audit_rows(db, "settlement_receipt_acknowledged", code)) == 1


def test_audit_records_actor_and_changed_fields(client, db):
    farmer, buyer, settlement = _settlement_from(client, db)
    code = settlement["settlement_code"]
    client.patch(
        f"/api/v1/settlements/incoming/{code}/payment",
        json={"payment_status": "paid", "payment_reference": "AUD-1", "payment_date": "2026-11-22"},
        headers=buyer["headers"],
    )
    client.post(f"/api/v1/settlements/mine/{code}/verify-payment", headers=farmer["headers"])

    payment_audits = _audit_rows(db, "settlement_payment_recorded", code)
    ack_audits = _audit_rows(db, "settlement_receipt_acknowledged", code)
    assert len(payment_audits) == 1 and len(ack_audits) == 1

    import json
    payment_meta = json.loads(payment_audits[0].metadata_json)
    ack_meta = json.loads(ack_audits[0].metadata_json)
    assert payment_meta["actor_user_id"] == buyer["user"]["id"]
    assert payment_audits[0].actor_role == "buyer"
    assert "payment_status" in payment_meta["changed_fields"]
    assert payment_meta["previous_values"]["payment_status"] == "pending"
    assert payment_meta["new_values"]["payment_status"] == "paid"
    assert ack_meta["actor_user_id"] == farmer["user"]["id"]
    assert ack_audits[0].actor_role == "farmer"
    assert "payment_verified" in ack_meta["changed_fields"]

    for row in (payment_audits[0], ack_audits[0]):
        assert row.created_at is not None
        blob = json.dumps(payment_meta) + json.dumps(ack_meta)
        assert "password" not in blob.lower() and "token" not in blob.lower()


def test_paid_status_cannot_be_revoked_after_acknowledgement(client, db):
    farmer, buyer, settlement = _settlement_from(client, db)
    code = settlement["settlement_code"]
    client.patch(
        f"/api/v1/settlements/incoming/{code}/payment",
        json={"payment_status": "paid", "payment_reference": "REF-A", "payment_date": "2026-11-22"},
        headers=buyer["headers"],
    )
    client.post(f"/api/v1/settlements/mine/{code}/verify-payment", headers=farmer["headers"])
    r = client.patch(
        f"/api/v1/settlements/incoming/{code}/payment",
        json={"payment_status": "failed", "payment_reference": "REF-B", "payment_date": "2026-11-23"},
        headers=buyer["headers"],
    )
    assert r.status_code == 400
    final = client.get(f"/api/v1/settlements/incoming/{code}", headers=buyer["headers"]).json()
    assert final["payment_status"] == "paid"


def test_invalid_payment_details_rejected(client, db):
    farmer, buyer, settlement = _settlement_from(client, db)
    code = settlement["settlement_code"]
    cases = [
        {"payment_status": "paid"},
        {"payment_status": "paid", "payment_reference": "   "},
        {"payment_status": "paid", "payment_reference": "R", "payment_date": "not-a-date"},
        {"payment_status": "unpaid", "payment_reference": "R"},
    ]
    for payload in cases:
        r = client.patch(f"/api/v1/settlements/incoming/{code}/payment", json=payload, headers=buyer["headers"])
        assert r.status_code in (400, 422), (payload, r.text)
    final = client.get(f"/api/v1/settlements/incoming/{code}", headers=buyer["headers"]).json()
    assert final["payment_status"] == "pending"
