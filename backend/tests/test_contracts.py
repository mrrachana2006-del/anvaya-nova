"""Tests for Phase 3.2.2.3 contract management."""
from __future__ import annotations

import uuid
from datetime import date

import pytest


def _farmer(client):
    email = f"cfarmer_{uuid.uuid4().hex[:8]}@example.com"
    r = client.post("/api/v1/auth/register/farmer", json={
        "email": email, "password": "FarmerPass1", "full_name": "Contract Farmer",
        "phone": None, "state": "Karnataka", "district": "Kolar",
        "crop_ids": ["crop_tomato"],
    })
    assert r.status_code == 201, r.text
    return {"token": r.json()["access_token"], "user": r.json()["user"],
            "headers": {"Authorization": f"Bearer {r.json()['access_token']}"}}


def _buyer(client, db, approved=True):
    email = f"cbuyer_{uuid.uuid4().hex[:8]}@example.com"
    r = client.post("/api/v1/auth/register/buyer", json={
        "email": email, "password": "BuyerPass1", "full_name": "Contract Buyer",
        "phone": None, "organization_name": f"Contract Org {uuid.uuid4().hex[:6]}",
        "industry_name": f"Contract Unit {uuid.uuid4().hex[:6]}", "category": "food_processing",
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


def _generate_as_buyer(client, buyer, offer_id):
    return client.post(f"/api/v1/contracts/from-offer/{offer_id}", headers=buyer["headers"])


def _generate_as_farmer(client, farmer, offer_id):
    return client.post(
        f"/api/v1/contracts/incoming/from-offer/{offer_id}", headers=farmer["headers"]
    )


# --------------------------------------------------------------- generation --


def test_generate_requires_authentication(client):
    assert client.post("/api/v1/contracts/from-offer/1").status_code == 401
    assert client.post("/api/v1/contracts/incoming/from-offer/1").status_code == 401


def test_buyer_generates_frozen_contract_from_accepted_offer(client, db):
    farmer, buyer, listing, request, offer, accepted = _setup(client, db)
    r = _generate_as_buyer(client, buyer, accepted["id"])
    assert r.status_code == 201, r.text
    contract = r.json()

    assert contract["offer_id"] == accepted["id"]
    assert contract["offer_code"] == accepted["offer_code"]
    assert contract["request_id"] == request["id"]
    assert contract["request_code"] == request["request_code"]
    assert contract["contract_code"].startswith("CTR-")
    assert contract["status"] == "pending_confirmation"
    assert contract["crop_id"] == "crop_tomato"
    assert contract["crop_name"] == "Tomato"
    assert contract["variety"] == "Roma"
    assert contract["grade"] == "A"
    assert contract["freshness_label"] == "Fresh"
    assert contract["freshness_score"] == pytest.approx(85.0)
    assert contract["quantity_kg"] == pytest.approx(3.0)
    assert contract["unit"] == "kg"
    assert contract["agreed_price_per_kg"] == pytest.approx(29.0)
    assert contract["gross_amount"] == pytest.approx(87.0)
    assert contract["delivery_location"] == "Kolar APMC yard"
    assert contract["delivery_date"] == date.today().isoformat()
    assert contract["terms"] and "Ex-farm" in contract["terms"]
    assert contract["buyer_organization"]
    assert contract["farmer_name"] == "Contract Farmer"
    assert contract["buyer_confirmed"] is False
    assert contract["farmer_confirmed"] is False


def _pending_setup(client, db):
    return _setup(client, db, accept=False)


def test_generation_rejected_for_pending_offer(client, db):
    farmer, buyer, listing, request, offer, _ = _pending_setup(client, db)
    r = _generate_as_buyer(client, buyer, offer["id"])
    assert r.status_code == 400
    assert "accepted" in r.json()["detail"]["message"].lower()


def test_generation_rejected_for_declined_offer(client, db):
    farmer, buyer, listing, request, offer, _ = _pending_setup(client, db)
    assert client.post(
        f"/api/v1/procurement/offers/incoming/{offer['id']}/decline",
        json={"reason": "Too low"}, headers=farmer["headers"],
    ).status_code == 200
    assert _generate_as_buyer(client, buyer, offer["id"]).status_code == 400


def test_generation_rejected_for_withdrawn_offer(client, db):
    farmer, buyer, listing, request, offer, _ = _pending_setup(client, db)
    assert client.post(
        f"/api/v1/procurement/offers/mine/{offer['id']}/withdraw", headers=buyer["headers"]
    ).status_code == 200
    assert _generate_as_buyer(client, buyer, offer["id"]).status_code == 400


def test_generation_rejected_for_countered_offer(client, db):
    farmer, buyer, listing, request, offer, _ = _pending_setup(client, db)
    counter = client.post(
        f"/api/v1/procurement/offers/incoming/{offer['id']}/counter",
        json={"offered_price_per_kg": 31, "quantity_kg": 3}, headers=farmer["headers"],
    )
    assert counter.status_code == 200, counter.text
    assert _generate_as_buyer(client, buyer, offer["id"]).status_code == 400
    assert _generate_as_buyer(client, buyer, counter.json()["id"]).status_code == 400


def test_either_party_can_generate_once(client, db):
    farmer, buyer, listing, request, offer, accepted = _setup(client, db)
    r = _generate_as_farmer(client, farmer, accepted["id"])
    assert r.status_code == 201, r.text
    contract = r.json()

    # The buyer sees the same contract and cannot create a second one.
    mine = client.get("/api/v1/contracts/mine", headers=buyer["headers"])
    assert mine.status_code == 200
    assert [item["id"] for item in mine.json()["items"]] == [contract["id"]]

    duplicate = _generate_as_buyer(client, buyer, accepted["id"])
    assert duplicate.status_code == 409
    assert duplicate.json()["detail"]["code"] == "contract_exists"
    assert duplicate.json()["detail"]["contract_code"] == contract["contract_code"]

    assert _generate_as_farmer(client, farmer, accepted["id"]).status_code == 409
    from backend.app.database.domain.commerce import Contract
    assert db.query(Contract).filter(Contract.offer_id == accepted["id"]).count() == 1


def test_generation_is_scoped_to_the_parties(client, db):
    farmer, buyer, listing, request, offer, accepted = _setup(client, db)
    other_buyer = _buyer(client, db)
    other_farmer = _farmer(client)
    assert _generate_as_buyer(client, other_buyer, accepted["id"]).status_code == 404
    assert _generate_as_farmer(client, other_farmer, accepted["id"]).status_code == 404


def test_snapshot_survives_listing_changes(client, db):
    farmer, buyer, listing, request, offer, accepted = _setup(client, db)
    contract = _generate_as_buyer(client, buyer, accepted["id"]).json()

    patch = client.patch(
        f"/api/v1/listings/mine/{listing['id']}",
        json={"variety": "Changed variety", "grade": "C", "expected_price": 99,
              "freshness": "Poor", "quantity": 1},
        headers=farmer["headers"],
    )
    assert patch.status_code == 200, patch.text

    fetched = client.get(
        f"/api/v1/contracts/mine/{contract['id']}", headers=buyer["headers"]
    ).json()
    assert fetched["variety"] == "Roma"
    assert fetched["grade"] == "A"
    assert fetched["freshness_label"] == "Fresh"
    assert fetched["agreed_price_per_kg"] == pytest.approx(29.0)
    assert fetched["quantity_kg"] == pytest.approx(3.0)


# ------------------------------------------------------------ confirmations --


def test_two_party_confirmation_lifecycle(client, db):
    farmer, buyer, listing, request, offer, accepted = _setup(client, db)
    contract = _generate_as_buyer(client, buyer, accepted["id"]).json()

    first = client.post(
        f"/api/v1/contracts/incoming/{contract['id']}/confirm", headers=farmer["headers"]
    )
    assert first.status_code == 200, first.text
    assert first.json()["status"] == "partially_confirmed"
    assert first.json()["farmer_confirmed"] is True
    assert first.json()["buyer_confirmed"] is False
    assert first.json()["farmer_confirmed_at"]

    second = client.post(
        f"/api/v1/contracts/mine/{contract['id']}/confirm", headers=buyer["headers"]
    )
    assert second.status_code == 200, second.text
    body = second.json()
    assert body["status"] == "confirmed"
    assert body["buyer_confirmed"] is True
    assert body["farmer_confirmed"] is True
    assert body["buyer_confirmed_at"]
    assert body["signed_at"]


def test_repeat_confirmation_is_idempotent(client, db):
    farmer, buyer, listing, request, offer, accepted = _setup(client, db)
    contract = _generate_as_buyer(client, buyer, accepted["id"]).json()

    once = client.post(
        f"/api/v1/contracts/mine/{contract['id']}/confirm", headers=buyer["headers"]
    ).json()
    twice = client.post(
        f"/api/v1/contracts/mine/{contract['id']}/confirm", headers=buyer["headers"]
    )
    assert twice.status_code == 200
    assert twice.json()["status"] == "partially_confirmed"
    assert twice.json()["buyer_confirmed_at"] == once["buyer_confirmed_at"]

    confirmed = client.post(
        f"/api/v1/contracts/incoming/{contract['id']}/confirm", headers=farmer["headers"]
    ).json()
    assert confirmed["status"] == "confirmed"
    repeat = client.post(
        f"/api/v1/contracts/incoming/{contract['id']}/confirm", headers=farmer["headers"]
    )
    assert repeat.status_code == 200
    assert repeat.json()["status"] == "confirmed"


def test_confirmation_is_scoped_to_the_parties(client, db):
    farmer, buyer, listing, request, offer, accepted = _setup(client, db)
    contract = _generate_as_buyer(client, buyer, accepted["id"]).json()
    other_buyer = _buyer(client, db)
    other_farmer = _farmer(client)

    assert client.post(
        f"/api/v1/contracts/mine/{contract['id']}/confirm", headers=other_buyer["headers"]
    ).status_code == 404
    assert client.post(
        f"/api/v1/contracts/incoming/{contract['id']}/confirm", headers=other_farmer["headers"]
    ).status_code == 404
    assert client.post(
        f"/api/v1/contracts/mine/{contract['id']}/confirm", headers=farmer["headers"]
    ).status_code == 403


def test_cancellation_records_actor_and_reason(client, db):
    farmer, buyer, listing, request, offer, accepted = _setup(client, db)
    contract = _generate_as_buyer(client, buyer, accepted["id"]).json()

    r = client.post(
        f"/api/v1/contracts/mine/{contract['id']}/cancel",
        json={"reason": "Buyer withdrew the purchase plan"}, headers=buyer["headers"],
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == "cancelled"
    assert body["cancelled_by_role"] == "buyer"
    assert body["cancellation_reason"] == "Buyer withdrew the purchase plan"
    assert body["cancelled_at"]

    # Neither party can confirm after cancellation.
    assert client.post(
        f"/api/v1/contracts/incoming/{contract['id']}/confirm", headers=farmer["headers"]
    ).status_code == 400
    assert client.post(
        f"/api/v1/contracts/mine/{contract['id']}/confirm", headers=buyer["headers"]
    ).status_code == 400
    # And it cannot be cancelled twice.
    assert client.post(
        f"/api/v1/contracts/mine/{contract['id']}/cancel",
        json={"reason": "again"}, headers=buyer["headers"],
    ).status_code == 400


def test_cancellation_requires_a_reason(client, db):
    farmer, buyer, listing, request, offer, accepted = _setup(client, db)
    contract = _generate_as_buyer(client, buyer, accepted["id"]).json()
    assert client.post(
        f"/api/v1/contracts/mine/{contract['id']}/cancel",
        json={"reason": ""}, headers=buyer["headers"],
    ).status_code == 422
    assert client.post(
        f"/api/v1/contracts/mine/{contract['id']}/cancel",
        json={}, headers=buyer["headers"],
    ).status_code == 422


def test_confirmed_contract_can_be_cancelled_with_attribution(client, db):
    farmer, buyer, listing, request, offer, accepted = _setup(client, db)
    contract = _generate_as_buyer(client, buyer, accepted["id"]).json()
    client.post(f"/api/v1/contracts/mine/{contract['id']}/confirm", headers=buyer["headers"])
    client.post(f"/api/v1/contracts/incoming/{contract['id']}/confirm", headers=farmer["headers"])

    r = client.post(
        f"/api/v1/contracts/incoming/{contract['id']}/cancel",
        json={"reason": "Delivery window could not be met"}, headers=farmer["headers"],
    )
    assert r.status_code == 200, r.text
    assert r.json()["cancelled_by_role"] == "farmer"
    # The original confirmations remain recorded for the audit trail.
    assert r.json()["buyer_confirmed"] is True
    assert r.json()["farmer_confirmed"] is True


# --------------------------------------------------------------- read + pdf --


def test_contract_lists_and_status_filter(client, db):
    farmer, buyer, listing, request, offer, accepted = _setup(client, db)
    contract = _generate_as_buyer(client, buyer, accepted["id"]).json()

    buyer_list = client.get("/api/v1/contracts/mine", headers=buyer["headers"]).json()
    assert buyer_list["total"] == 1
    assert buyer_list["items"][0]["id"] == contract["id"]

    farmer_list = client.get("/api/v1/contracts/incoming", headers=farmer["headers"]).json()
    assert farmer_list["total"] == 1

    filtered = client.get(
        "/api/v1/contracts/mine", params={"status": "confirmed"}, headers=buyer["headers"]
    ).json()
    assert filtered["total"] == 0

    assert client.get(
        f"/api/v1/contracts/mine/{contract['id']}", headers=farmer["headers"]
    ).status_code == 403
    assert client.get(
        f"/api/v1/contracts/incoming/{contract['id']}", headers=buyer["headers"]
    ).status_code == 403


def test_pdf_document_uses_the_frozen_snapshot(client, db):
    farmer, buyer, listing, request, offer, accepted = _setup(client, db)
    contract = _generate_as_buyer(client, buyer, accepted["id"]).json()

    for path, headers in (
        (f"/api/v1/contracts/mine/{contract['id']}/document.pdf", buyer["headers"]),
        (f"/api/v1/contracts/incoming/{contract['id']}/document.pdf", farmer["headers"]),
    ):
        r = client.get(path, headers=headers)
        assert r.status_code == 200, r.text
        assert r.headers["content-type"] == "application/pdf"
        assert contract["contract_code"] in r.headers["content-disposition"]
        assert r.content.startswith(b"%PDF")

    other_buyer = _buyer(client, db)
    assert client.get(
        f"/api/v1/contracts/mine/{contract['id']}/document.pdf", headers=other_buyer["headers"]
    ).status_code == 404


# -------------------------------------------------------------------- audit --


def test_contract_actions_are_audited(client, db):
    from backend.app.database.domain.platform import AuditLog

    farmer, buyer, listing, request, offer, accepted = _setup(client, db)
    contract = _generate_as_buyer(client, buyer, accepted["id"]).json()
    client.post(f"/api/v1/contracts/mine/{contract['id']}/confirm", headers=buyer["headers"])
    client.post(f"/api/v1/contracts/incoming/{contract['id']}/confirm", headers=farmer["headers"])
    client.post(
        f"/api/v1/contracts/mine/{contract['id']}/cancel",
        json={"reason": "Audit check"}, headers=buyer["headers"],
    )

    actions = {
        row.action
        for row in db.query(AuditLog).filter(AuditLog.entity_type == "contract").all()
        if row.entity_id == str(contract["id"])
    }
    assert {"contract_generated", "contract_confirmed", "contract_fully_confirmed",
            "contract_cancelled"}.issubset(actions)
