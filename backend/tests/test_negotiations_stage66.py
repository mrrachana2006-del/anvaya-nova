"""Stage 6.6 — negotiation and procurement agreement tracking.

Actors, listings, requirements and accepted enquiries are created through the
normal API. Negotiations start only from an accepted Stage 6.5 enquiry; no test
injects a proposal, status or agreement directly through the database except to
simulate time-based expiry or a suspended industry.
"""
from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def _buyer(client, db, industry_name="Stage66 Unit", district="Kolar"):
    email = f"buyer66_{uuid.uuid4().hex[:8]}@example.com"
    response = client.post(
        "/api/v1/auth/register/buyer",
        json={
            "email": email,
            "password": "BuyerPass1",
            "full_name": "Stage 6.6 Buyer",
            "phone": None,
            "organization_name": "Stage 6.6 Org",
            "industry_name": industry_name,
            "category": "food_processing",
            "state": "Karnataka",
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
        "email": email,
        "user": body["user"],
        "headers": {"Authorization": f"Bearer {body['access_token']}"},
    }


def _farmer(client, district="Kolar"):
    email = f"farmer66_{uuid.uuid4().hex[:8]}@example.com"
    response = client.post(
        "/api/v1/auth/register/farmer",
        json={
            "email": email,
            "password": "FarmerPass1",
            "full_name": "Stage 6.6 Farmer",
            "phone": None,
            "state": "Karnataka",
            "district": district,
            "crop_ids": ["crop_tomato", "crop_onion"],
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    return {
        "email": email,
        "user": body["user"],
        "headers": {"Authorization": f"Bearer {body['access_token']}"},
    }


def _admin(client, db):
    from backend.app.core.security import hash_password
    from backend.app.database.domain.enums import UserRole
    from backend.app.database.domain.identity import User

    user = User(
        email=f"admin66_{uuid.uuid4().hex[:8]}@example.com",
        password_hash=hash_password("AdminPass1"),
        role=UserRole.ADMIN,
        full_name="Stage 6.6 Admin",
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


def _verified_industry(client, db, admin, buyer):
    industry = _my_industry(client, buyer)
    patch = client.patch(
        f"/api/v1/industries/{industry['id']}",
        json={
            "latitude": 13.1357,
            "longitude": 78.1325,
            "processing_purpose": "Tomato puree production",
            "pickup_available": True,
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
            "reason": "Registry checked.",
            "evidence_type": "registry_certificate",
            "evidence_reference": "TEST-EVIDENCE-66",
            "notes": "Stage 6.6 verification evidence.",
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
        "total_quantity_kg": 5000,
        "offered_price_per_kg": 30,
        "price_type": "indicative",
        "preferred_state": "Karnataka",
        "preferred_district": "Kolar",
        "max_distance_km": 150,
        "processing_purpose": "Puree",
        "status": "published",
        "title": "Stage 6.6 tomato requirement",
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
        "title": "Stage 6.6 tomato listing",
        **overrides,
    }
    response = client.post("/api/v1/listings", json=body, headers=farmer["headers"])
    assert response.status_code == 201, response.text
    return response.json()


def _opportunity(client, db, requirement_overrides=None, listing_overrides=None):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    requirement = _requirement(
        client, buyer, industry["id"], **(requirement_overrides or {})
    )
    farmer = _farmer(client)
    listing = _listing(client, farmer, **(listing_overrides or {}))
    return {
        "buyer": buyer,
        "admin": admin,
        "industry": industry,
        "requirement": requirement,
        "farmer": farmer,
        "listing": listing,
    }


def _enquiry(client, ctx, message="Interested in this requirement."):
    response = client.post(
        "/api/v1/enquiries",
        json={
            "listing_code": ctx["listing"]["listing_code"],
            "requirement_id": ctx["requirement"]["id"],
            "message": message,
        },
        headers=ctx["farmer"]["headers"],
    )
    assert response.status_code == 201, response.text
    return response.json()


def _accepted_enquiry(client, ctx):
    enquiry = _enquiry(client, ctx)
    response = client.post(
        f"/api/v1/enquiries/{enquiry['id']}/accept",
        json={"message": "Interested; let us negotiate."},
        headers=ctx["buyer"]["headers"],
    )
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "accepted"
    return response.json()


def _proposal(**overrides):
    body = {
        "quantity": 500,
        "unit": "kg",
        "price_per_unit": 25,
        "currency": "INR",
        "collection_or_delivery_date": (date.today() + timedelta(days=7)).isoformat(),
        "location": "Kolar collection point",
        "terms": "Farmer-gate loading; quality as listed.",
    }
    body.update(overrides)
    return body


def _negotiate(client, ctx, proposal=None):
    """Accepted enquiry + farmer opening proposal."""
    enquiry = _accepted_enquiry(client, ctx)
    response = client.post(
        "/api/v1/negotiations",
        json={
            "enquiry_id": enquiry["id"],
            "message": "Let us discuss quantity and price.",
            "initial_proposal": proposal or _proposal(),
        },
        headers=ctx["farmer"]["headers"],
    )
    assert response.status_code == 201, response.text
    negotiation = response.json()
    return enquiry, negotiation


def _counter(client, ctx, negotiation, price=28, **overrides):
    latest = negotiation["latest_proposal"]
    return client.post(
        f"/api/v1/negotiations/{negotiation['id']}/proposals",
        json=_proposal(price_per_unit=price, parent_proposal_id=latest["id"], **overrides),
        headers=ctx["buyer"]["headers"],
    )


def _agreed(client, ctx):
    enquiry, negotiation = _negotiate(client, ctx)
    counter = _counter(client, ctx, negotiation)
    assert counter.status_code == 200, counter.text
    negotiation = counter.json()
    accepted = client.post(
        f"/api/v1/negotiations/{negotiation['id']}/proposals/"
        f"{negotiation['latest_proposal']['id']}/accept",
        json={"message": "Accepted at INR 28 per kg."},
        headers=ctx["farmer"]["headers"],
    )
    assert accepted.status_code == 200, accepted.text
    return enquiry, accepted.json()


def _create_agreement(client, ctx, negotiation, note="Recorded from the agreed negotiation."):
    return client.post(
        "/api/v1/agreements",
        json={"negotiation_id": negotiation["id"], "note": note},
        headers=ctx["farmer"]["headers"],
    )


def _set_industry(db, industry_id, **values):
    from backend.app.database.domain.identity import Industry

    db.expire_all()
    row = db.query(Industry).filter(Industry.id == industry_id).first()
    for key, value in values.items():
        setattr(row, key, value)
    db.commit()


def _set_negotiation_expiry(db, negotiation_id, value):
    from backend.app.database.domain.negotiations import EnquiryNegotiation

    db.expire_all()
    row = (
        db.query(EnquiryNegotiation)
        .filter(EnquiryNegotiation.id == negotiation_id)
        .first()
    )
    row.expires_at = value
    db.commit()


# --------------------------------------------------------------------------- #
# Initiation
# --------------------------------------------------------------------------- #
def test_negotiation_requires_an_accepted_enquiry(client, db):
    ctx = _opportunity(client, db)
    enquiry = _enquiry(client, ctx)
    response = client.post(
        "/api/v1/negotiations",
        json={"enquiry_id": enquiry["id"], "initial_proposal": _proposal()},
        headers=ctx["farmer"]["headers"],
    )
    assert response.status_code == 400, response.text
    assert "accepted enquiry" in response.json()["detail"]["message"]


def test_farmer_starts_negotiation_with_initial_proposal(client, db):
    ctx = _opportunity(client, db)
    enquiry, negotiation = _negotiate(client, ctx)
    assert negotiation["negotiation_code"].startswith("NEG-")
    assert negotiation["status"] == "proposal_submitted"
    assert negotiation["awaiting_party"] == "industry"
    assert negotiation["enquiry_id"] == enquiry["id"]
    assert negotiation["listing_code"] == ctx["listing"]["listing_code"]
    assert negotiation["industry_id"] == ctx["industry"]["id"]
    assert negotiation["proposal_count"] == 1
    first = negotiation["latest_proposal"]
    assert first["proposal_code"].startswith("PROP-")
    assert first["quantity"] == 500
    assert first["quantity_kg"] == 500
    assert first["price_per_unit"] == 25
    assert first["price_per_kg"] == 25
    assert first["currency"] == "INR"
    assert first["total_value"] == 12500
    assert first["status"] == "pending"
    assert "not" in negotiation["disclaimer"].lower()
    assert "payment" in negotiation["disclaimer"].lower()

    mine = client.get("/api/v1/negotiations/mine", headers=ctx["farmer"]["headers"])
    assert mine.status_code == 200, mine.text
    assert mine.json()["total"] == 1
    assert mine.json()["status_counts"]["proposal_submitted"] == 1

    incoming = client.get(
        "/api/v1/negotiations/incoming", headers=ctx["buyer"]["headers"]
    )
    assert incoming.status_code == 200, incoming.text
    assert incoming.json()["total"] == 1

    detail = client.get(
        f"/api/v1/negotiations/{negotiation['id']}",
        headers=ctx["buyer"]["headers"],
    )
    assert detail.status_code == 200, detail.text
    assert detail.json()["latest_proposal"]["id"] == first["id"]

    # Farmer private contact data is never projected.
    assert ctx["farmer"]["email"] not in detail.text


def test_industry_can_initiate_and_farmer_can_counter(client, db):
    ctx = _opportunity(client, db)
    enquiry = _accepted_enquiry(client, ctx)
    created = client.post(
        "/api/v1/negotiations",
        json={"enquiry_id": enquiry["id"], "initial_proposal": _proposal(price_per_unit=24)},
        headers=ctx["buyer"]["headers"],
    )
    assert created.status_code == 201, created.text
    negotiation = created.json()
    assert negotiation["awaiting_party"] == "farmer"

    counter = client.post(
        f"/api/v1/negotiations/{negotiation['id']}/proposals",
        json=_proposal(
            price_per_unit=27,
            parent_proposal_id=negotiation["latest_proposal"]["id"],
        ),
        headers=ctx["farmer"]["headers"],
    )
    assert counter.status_code == 200, counter.text
    assert counter.json()["status"] == "counter_proposed"
    assert counter.json()["awaiting_party"] == "industry"

    accepted = client.post(
        f"/api/v1/negotiations/{negotiation['id']}/proposals/"
        f"{counter.json()['latest_proposal']['id']}/accept",
        json={"message": "Accepted."},
        headers=ctx["buyer"]["headers"],
    )
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["status"] == "agreed"


# --------------------------------------------------------------------------- #
# Proposals, counteroffers and immutability
# --------------------------------------------------------------------------- #
def test_counterproposal_preserves_history_and_terms(client, db):
    ctx = _opportunity(client, db)
    _enquiry_doc, negotiation = _negotiate(client, ctx)
    first = negotiation["latest_proposal"]
    response = _counter(client, ctx, negotiation, price=28)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["proposal_count"] == 2
    assert body["latest_proposal"]["parent_proposal_id"] == first["id"]
    assert body["latest_proposal"]["price_per_unit"] == 28

    by_id = {item["id"]: item for item in body["proposals"]}
    assert by_id[first["id"]]["status"] == "countered"
    # The original proposal's commercial terms are frozen.
    assert by_id[first["id"]]["price_per_unit"] == 25
    assert by_id[first["id"]]["quantity_kg"] == 500
    assert by_id[first["id"]]["terms"] == first["terms"]

    history = client.get(
        f"/api/v1/negotiations/{negotiation['id']}/history",
        headers=ctx["farmer"]["headers"],
    )
    assert history.status_code == 200, history.text
    actions = [event["action"] for event in history.json()["items"]]
    assert actions == [
        "negotiation_initiated",
        "proposal_submitted",
        "proposal_countered",
    ]


def test_proposal_quantity_and_price_validation(client, db):
    ctx = _opportunity(client, db)
    _enquiry_doc, negotiation = _negotiate(client, ctx)
    url = f"/api/v1/negotiations/{negotiation['id']}/proposals"

    cases = [
        _proposal(unit="litre"),
        _proposal(price_per_unit=25.999),
        _proposal(currency="USD"),
        _proposal(quantity=600),  # listing availability is 500 kg
        _proposal(quantity=50),  # below the requirement minimum of 100 kg
        _proposal(collection_or_delivery_date="2020-01-01"),
    ]
    for body in cases:
        response = client.post(url, json=body, headers=ctx["farmer"]["headers"])
        assert response.status_code == 400, (body, response.text)
        assert response.json()["detail"]["code"] == "invalid_negotiation"

    negative = client.post(
        url,
        json=_proposal(quantity=-1),
        headers=ctx["farmer"]["headers"],
    )
    assert negative.status_code == 422, negative.text
    zero_price = client.post(
        url,
        json=_proposal(price_per_unit=0),
        headers=ctx["farmer"]["headers"],
    )
    assert zero_price.status_code == 422, zero_price.text

    # None of the rejected attempts changed the live proposal.
    detail = client.get(
        f"/api/v1/negotiations/{negotiation['id']}",
        headers=ctx["farmer"]["headers"],
    )
    assert detail.json()["proposal_count"] == 1
    assert detail.json()["latest_proposal"]["status"] == "pending"


def test_unit_conversion_quintal_and_tonne(client, db):
    ctx = _opportunity(client, db)
    _enquiry_doc, negotiation = _negotiate(
        client,
        ctx,
        proposal=_proposal(quantity=2, unit="quintal", price_per_unit=2500),
    )
    first = negotiation["latest_proposal"]
    assert first["quantity_kg"] == 200
    assert first["price_per_kg"] == 25
    assert first["total_value"] == 5000

    counter = _counter(
        client,
        ctx,
        negotiation,
        price=28000,
        quantity=0.4,
        unit="ton",
    )
    assert counter.status_code == 200, counter.text
    latest = counter.json()["latest_proposal"]
    assert latest["unit"] == "tonne"
    assert latest["quantity_kg"] == 400
    assert latest["price_per_kg"] == 28
    assert latest["total_value"] == 11200


def test_pending_proposal_rules_and_self_acceptance(client, db):
    ctx = _opportunity(client, db)
    _enquiry_doc, negotiation = _negotiate(client, ctx)
    first = negotiation["latest_proposal"]

    # The proposer cannot accept its own proposal.
    own_accept = client.post(
        f"/api/v1/negotiations/{negotiation['id']}/proposals/{first['id']}/accept",
        json={},
        headers=ctx["farmer"]["headers"],
    )
    assert own_accept.status_code == 400, own_accept.text
    assert "own proposal" in own_accept.json()["detail"]["message"]

    # A second proposal without countering the pending one is refused.
    duplicate = client.post(
        f"/api/v1/negotiations/{negotiation['id']}/proposals",
        json=_proposal(price_per_unit=26),
        headers=ctx["farmer"]["headers"],
    )
    assert duplicate.status_code == 400, duplicate.text

    # Repeating the identical proposal is idempotent, not a duplicate.
    replay = client.post(
        f"/api/v1/negotiations/{negotiation['id']}/proposals",
        json=_proposal(),
        headers=ctx["farmer"]["headers"],
    )
    assert replay.status_code == 200, replay.text
    assert replay.json()["proposal_count"] == 1
    assert replay.json()["latest_proposal"]["id"] == first["id"]

    # The industry may withdraw only its own proposal; the farmer's is not theirs.
    wrong_withdraw = client.post(
        f"/api/v1/negotiations/{negotiation['id']}/proposals/{first['id']}/withdraw",
        json={},
        headers=ctx["buyer"]["headers"],
    )
    assert wrong_withdraw.status_code == 400, wrong_withdraw.text


def test_explicit_acceptance_and_post_acceptance_freeze(client, db):
    ctx = _opportunity(client, db)
    _enquiry_doc, negotiation = _negotiate(client, ctx)
    counter = _counter(client, ctx, negotiation)
    negotiation = counter.json()
    proposal = negotiation["latest_proposal"]

    accepted = client.post(
        f"/api/v1/negotiations/{negotiation['id']}/proposals/{proposal['id']}/accept",
        json={"message": "Agreed."},
        headers=ctx["farmer"]["headers"],
    )
    assert accepted.status_code == 200, accepted.text
    body = accepted.json()
    assert body["status"] == "agreed"
    assert body["agreed_at"]
    assert body["latest_proposal"]["status"] == "accepted"
    assert body["proposal_count"] == 2

    # New proposals and cancellation are refused once agreed.
    blocked = client.post(
        f"/api/v1/negotiations/{negotiation['id']}/proposals",
        json=_proposal(price_per_unit=30),
        headers=ctx["farmer"]["headers"],
    )
    assert blocked.status_code == 400, blocked.text
    cancel = client.post(
        f"/api/v1/negotiations/{negotiation['id']}/cancel",
        json={"reason": "Changed mind."},
        headers=ctx["buyer"]["headers"],
    )
    assert cancel.status_code == 400, cancel.text

    # Accepting the same proposal again is idempotent.
    replay = client.post(
        f"/api/v1/negotiations/{negotiation['id']}/proposals/{proposal['id']}/accept",
        json={},
        headers=ctx["farmer"]["headers"],
    )
    assert replay.status_code == 200, replay.text
    assert replay.json()["status"] == "agreed"


def test_optimistic_concurrency_rejects_stale_version(client, db):
    ctx = _opportunity(client, db)
    _enquiry_doc, negotiation = _negotiate(client, ctx)
    stale = negotiation["version"]
    counter = _counter(client, ctx, negotiation)
    assert counter.status_code == 200
    current = counter.json()
    proposal = current["latest_proposal"]

    response = client.post(
        f"/api/v1/negotiations/{current['id']}/proposals/{proposal['id']}/accept",
        json={"expected_version": stale},
        headers=ctx["farmer"]["headers"],
    )
    assert response.status_code == 409, response.text
    assert response.json()["detail"]["code"] == "negotiation_conflict"

    accepted = client.post(
        f"/api/v1/negotiations/{current['id']}/proposals/{proposal['id']}/accept",
        json={"expected_version": current["version"]},
        headers=ctx["farmer"]["headers"],
    )
    assert accepted.status_code == 200, accepted.text


# --------------------------------------------------------------------------- #
# Rejection, cancellation, expiry and eligibility
# --------------------------------------------------------------------------- #
def test_reject_and_cancel_require_reasons(client, db):
    ctx = _opportunity(client, db)
    _enquiry_doc, negotiation = _negotiate(client, ctx)
    proposal = negotiation["latest_proposal"]

    missing_reason = client.post(
        f"/api/v1/negotiations/{negotiation['id']}/proposals/{proposal['id']}/reject",
        json={},
        headers=ctx["buyer"]["headers"],
    )
    assert missing_reason.status_code == 400, missing_reason.text

    rejected = client.post(
        f"/api/v1/negotiations/{negotiation['id']}/proposals/{proposal['id']}/reject",
        json={"reason": "Price is above our procurement band."},
        headers=ctx["buyer"]["headers"],
    )
    assert rejected.status_code == 200, rejected.text
    body = rejected.json()
    assert body["status"] == "rejected"
    assert body["rejected_at"]
    assert body["latest_proposal"]["status"] == "rejected"

    agreement = _create_agreement(client, ctx, body)
    assert agreement.status_code == 400, agreement.text


def test_cancellation_withdraws_pending_proposal(client, db):
    ctx = _opportunity(client, db)
    _enquiry_doc, negotiation = _negotiate(client, ctx)

    response = client.post(
        f"/api/v1/negotiations/{negotiation['id']}/cancel",
        json={"reason": "Crop availability changed."},
        headers=ctx["farmer"]["headers"],
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "cancelled"
    assert body["cancelled_by_role"] == "farmer"
    assert body["cancellation_reason"] == "Crop availability changed."
    assert body["latest_proposal"]["status"] == "withdrawn"

    replay = client.post(
        f"/api/v1/negotiations/{negotiation['id']}/cancel",
        json={"reason": "Crop availability changed."},
        headers=ctx["farmer"]["headers"],
    )
    assert replay.status_code == 200, replay.text

    agreement = _create_agreement(client, ctx, body)
    assert agreement.status_code == 400, agreement.text


def test_negotiation_expiry_is_processed(client, db):
    ctx = _opportunity(client, db)
    _enquiry_doc, negotiation = _negotiate(client, ctx)
    _set_negotiation_expiry(
        db, negotiation["id"], datetime.utcnow() - timedelta(minutes=1)
    )

    detail = client.get(
        f"/api/v1/negotiations/{negotiation['id']}",
        headers=ctx["farmer"]["headers"],
    )
    assert detail.status_code == 200, detail.text
    body = detail.json()
    assert body["status"] == "expired"
    assert body["expired_at"]
    assert body["latest_proposal"]["status"] == "expired"

    history = client.get(
        f"/api/v1/negotiations/{negotiation['id']}/history",
        headers=ctx["farmer"]["headers"],
    )
    assert "negotiation_expired" in [item["action"] for item in history.json()["items"]]

    agreement = _create_agreement(client, ctx, body)
    assert agreement.status_code == 400, agreement.text


def test_past_expiry_and_suspended_industry_are_refused(client, db):
    ctx = _opportunity(client, db)
    enquiry = _accepted_enquiry(client, ctx)
    past = client.post(
        "/api/v1/negotiations",
        json={"enquiry_id": enquiry["id"], "expires_at": "2020-01-01"},
        headers=ctx["farmer"]["headers"],
    )
    assert past.status_code == 400, past.text

    created = client.post(
        "/api/v1/negotiations",
        json={"enquiry_id": enquiry["id"], "initial_proposal": _proposal()},
        headers=ctx["farmer"]["headers"],
    )
    assert created.status_code == 201, created.text
    negotiation = created.json()
    _set_industry(db, ctx["industry"]["id"], is_active=False)
    blocked = client.post(
        f"/api/v1/negotiations/{negotiation['id']}/proposals",
        json=_proposal(price_per_unit=26),
        headers=ctx["farmer"]["headers"],
    )
    assert blocked.status_code == 400, blocked.text
    assert "verified, active" in blocked.json()["detail"]["message"]
    _set_industry(db, ctx["industry"]["id"], is_active=True)


# --------------------------------------------------------------------------- #
# Authorisation and organisation isolation
# --------------------------------------------------------------------------- #
def test_authorization_and_cross_organisation_isolation(client, db):
    ctx = _opportunity(client, db)
    _enquiry_doc, negotiation = _negotiate(client, ctx)

    other_farmer = _farmer(client, district="Tumkur")
    other_buyer = _buyer(client, db, industry_name="Other Stage66 Unit")

    assert (
        client.get(
            f"/api/v1/negotiations/{negotiation['id']}",
            headers=other_farmer["headers"],
        ).status_code
        == 404
    )
    assert (
        client.get(
            f"/api/v1/negotiations/{negotiation['id']}",
            headers=other_buyer["headers"],
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/v1/negotiations/{negotiation['id']}/cancel",
            json={"reason": "Not mine."},
            headers=other_farmer["headers"],
        ).status_code
        == 404
    )
    assert (
        client.get(
            "/api/v1/negotiations/incoming", headers=other_buyer["headers"]
        ).json()["total"]
        == 0
    )

    # Admin may read but never act.
    detail = client.get(
        f"/api/v1/negotiations/{negotiation['id']}",
        headers=ctx["admin"]["headers"],
    )
    assert detail.status_code == 200, detail.text
    prohibited = client.post(
        f"/api/v1/negotiations/{negotiation['id']}/cancel",
        json={"reason": "Admin override."},
        headers=ctx["admin"]["headers"],
    )
    assert prohibited.status_code == 403, prohibited.text

    # Unauthenticated access is refused.
    assert (
        client.get(f"/api/v1/negotiations/{negotiation['id']}").status_code == 401
    )


# --------------------------------------------------------------------------- #
# Agreements
# --------------------------------------------------------------------------- #
def test_agreement_creation_records_frozen_terms(client, db):
    ctx = _opportunity(client, db)
    enquiry, negotiation = _agreed(client, ctx)
    accepted = negotiation["latest_proposal"]

    response = _create_agreement(client, ctx, negotiation)
    assert response.status_code == 201, response.text
    agreement = response.json()
    assert agreement["agreement_code"].startswith("AGR-")
    assert agreement["status"] == "draft"
    assert agreement["negotiation_id"] == negotiation["id"]
    assert agreement["negotiation_code"] == negotiation["negotiation_code"]
    assert agreement["proposal_code"] == accepted["proposal_code"]
    assert agreement["enquiry_code"] == enquiry["enquiry_code"]
    assert agreement["farmer_name"] == "Stage 6.6 Farmer"
    assert agreement["industry_name"] == ctx["industry"]["industry_name"]
    assert agreement["quantity"] == accepted["quantity"]
    assert agreement["unit"] == accepted["unit"]
    assert agreement["quantity_kg"] == accepted["quantity_kg"]
    assert agreement["price_per_unit"] == accepted["price_per_unit"]
    assert agreement["price_per_kg"] == accepted["price_per_kg"]
    assert agreement["currency"] == "INR"
    assert agreement["total_value"] == accepted["total_value"]
    assert agreement["collection_or_delivery_date"] == accepted[
        "collection_or_delivery_date"
    ]
    assert agreement["terms"] == accepted["terms"]
    assert "payment" in agreement["disclaimer"].lower()

    mine = client.get("/api/v1/agreements/mine", headers=ctx["farmer"]["headers"])
    assert mine.status_code == 200, mine.text
    assert mine.json()["total"] == 1

    incoming = client.get(
        "/api/v1/agreements/incoming", headers=ctx["buyer"]["headers"]
    )
    assert incoming.status_code == 200, incoming.text
    assert incoming.json()["total"] == 1

    history = client.get(
        f"/api/v1/agreements/{agreement['id']}/history",
        headers=ctx["farmer"]["headers"],
    )
    assert history.status_code == 200, history.text
    assert [item["action"] for item in history.json()["items"]] == [
        "agreement_created"
    ]


def test_agreement_requires_agreed_negotiation_and_prevents_duplicates(client, db):
    ctx = _opportunity(client, db)
    _enquiry_doc, negotiation = _negotiate(client, ctx)
    too_early = _create_agreement(client, ctx, negotiation)
    assert too_early.status_code == 400, too_early.text
    assert "agreed negotiation" in too_early.json()["detail"]["message"]

    _counter_ctx = _counter(client, ctx, negotiation)
    agreed = client.post(
        f"/api/v1/negotiations/{negotiation['id']}/proposals/"
        f"{_counter_ctx.json()['latest_proposal']['id']}/accept",
        json={},
        headers=ctx["farmer"]["headers"],
    )
    assert agreed.status_code == 200, agreed.text
    negotiation = agreed.json()

    first = _create_agreement(client, ctx, negotiation)
    assert first.status_code == 201, first.text
    replay = _create_agreement(client, ctx, negotiation)
    assert replay.status_code == 200, replay.text
    assert replay.json()["id"] == first.json()["id"]

    from backend.app.database.domain.negotiations import ProcurementAgreement

    db.expire_all()
    assert (
        db.query(ProcurementAgreement)
        .filter(ProcurementAgreement.negotiation_id == negotiation["id"])
        .count()
        == 1
    )


def _patch_status(client, headers, agreement_id, status, **payload):
    return client.patch(
        f"/api/v1/agreements/{agreement_id}/status",
        json={"status": status, **payload},
        headers=headers,
    )


def test_agreement_status_lifecycle_and_concurrency(client, db):
    ctx = _opportunity(client, db)
    _enquiry_doc, negotiation = _agreed(client, ctx)
    created = _create_agreement(client, ctx, negotiation)
    assert created.status_code == 201, created.text
    agreement = created.json()

    invalid = _patch_status(
        client, ctx["farmer"]["headers"], agreement["id"], "completed"
    )
    assert invalid.status_code == 400, invalid.text
    assert "Cannot change" in invalid.json()["detail"]["message"]

    stale = _patch_status(
        client,
        ctx["farmer"]["headers"],
        agreement["id"],
        "confirmed",
        expected_version=999,
    )
    assert stale.status_code == 409, stale.text

    confirmed = _patch_status(
        client,
        ctx["buyer"]["headers"],
        agreement["id"],
        "confirmed",
        expected_version=1,
        message="Both parties confirmed the recorded terms.",
    )
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["status"] == "confirmed"
    assert confirmed.json()["confirmed_at"]
    version = confirmed.json()["version"]

    replay = _patch_status(
        client,
        ctx["buyer"]["headers"],
        agreement["id"],
        "confirmed",
        expected_version=version,
    )
    assert replay.status_code == 200, replay.text
    assert replay.json()["version"] == version

    in_progress = _patch_status(
        client,
        ctx["farmer"]["headers"],
        agreement["id"],
        "in_progress",
        expected_version=version,
    )
    assert in_progress.status_code == 200, in_progress.text
    assert in_progress.json()["in_progress_at"]

    completed = _patch_status(
        client,
        ctx["buyer"]["headers"],
        agreement["id"],
        "completed",
        expected_version=in_progress.json()["version"],
        message="Collection recorded as complete by the parties.",
    )
    assert completed.status_code == 200, completed.text
    assert completed.json()["status"] == "completed"
    assert completed.json()["completed_at"]
    assert completed.json()["is_terminal"] is True

    blocked = _patch_status(
        client,
        ctx["buyer"]["headers"],
        agreement["id"],
        "cancelled",
        expected_version=completed.json()["version"],
        reason="Too late.",
    )
    assert blocked.status_code == 400, blocked.text

    history = client.get(
        f"/api/v1/agreements/{agreement['id']}/history",
        headers=ctx["farmer"]["headers"],
    )
    assert history.status_code == 200, history.text
    assert [item["action"] for item in history.json()["items"]] == [
        "agreement_created",
        "agreement_confirmed",
        "agreement_in_progress",
        "agreement_completed",
    ]


def test_agreement_dispute_and_cancellation_require_reasons(client, db):
    ctx = _opportunity(client, db)
    _enquiry_doc, negotiation = _agreed(client, ctx)
    agreement = _create_agreement(client, ctx, negotiation).json()

    confirmed = _patch_status(
        client,
        ctx["farmer"]["headers"],
        agreement["id"],
        "confirmed",
        expected_version=agreement["version"],
    )
    assert confirmed.status_code == 200, confirmed.text

    no_reason = _patch_status(
        client,
        ctx["buyer"]["headers"],
        agreement["id"],
        "disputed",
        expected_version=confirmed.json()["version"],
    )
    assert no_reason.status_code == 400, no_reason.text
    assert "reason is required" in no_reason.json()["detail"]["message"]

    disputed = _patch_status(
        client,
        ctx["buyer"]["headers"],
        agreement["id"],
        "disputed",
        expected_version=confirmed.json()["version"],
        reason="Recorded quantity differs from the collection note.",
    )
    assert disputed.status_code == 200, disputed.text
    assert disputed.json()["dispute_reason"].startswith("Recorded quantity")

    no_cancel_reason = _patch_status(
        client,
        ctx["farmer"]["headers"],
        agreement["id"],
        "cancelled",
        expected_version=disputed.json()["version"],
    )
    assert no_cancel_reason.status_code == 400, no_cancel_reason.text

    cancelled = _patch_status(
        client,
        ctx["farmer"]["headers"],
        agreement["id"],
        "cancelled",
        expected_version=disputed.json()["version"],
        reason="The parties agreed to withdraw the arrangement.",
    )
    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json()["status"] == "cancelled"
    assert cancelled.json()["cancelled_at"]
    assert cancelled.json()["cancellation_reason"].startswith("The parties agreed")


def test_agreement_authorization_and_isolation(client, db):
    ctx = _opportunity(client, db)
    _enquiry_doc, negotiation = _agreed(client, ctx)
    agreement = _create_agreement(client, ctx, negotiation).json()

    other_farmer = _farmer(client, district="Tumkur")
    other_buyer = _buyer(client, db, industry_name="Other Agreement Unit")
    assert (
        client.get(
            f"/api/v1/agreements/{agreement['id']}",
            headers=other_farmer["headers"],
        ).status_code
        == 404
    )
    assert (
        client.get(
            f"/api/v1/agreements/{agreement['id']}",
            headers=other_buyer["headers"],
        ).status_code
        == 404
    )
    assert (
        client.patch(
            f"/api/v1/agreements/{agreement['id']}/status",
            json={"status": "confirmed"},
            headers=other_buyer["headers"],
        ).status_code
        == 404
    )

    admin_read = client.get(
        f"/api/v1/agreements/{agreement['id']}",
        headers=ctx["admin"]["headers"],
    )
    assert admin_read.status_code == 200, admin_read.text
    admin_write = client.patch(
        f"/api/v1/agreements/{agreement['id']}/status",
        json={"status": "confirmed"},
        headers=ctx["admin"]["headers"],
    )
    assert admin_write.status_code == 403, admin_write.text

    assert (
        client.get("/api/v1/agreements/incoming", headers=other_buyer["headers"])
        .json()["total"]
        == 0
    )

