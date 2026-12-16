"""Stage 6.5 — farmer enquiries and industry responses.

All actors and records are created through the normal registration, listing,
requirement and verification endpoints. Matching eligibility is always produced
by the existing Stage 6.4 service; these tests never inject a score.
"""
from __future__ import annotations

import uuid
from datetime import date, timedelta


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def _buyer(client, db, industry_name="Stage65 Unit", state="Karnataka", district="Kolar"):
    email = f"buyer65_{uuid.uuid4().hex[:8]}@example.com"
    response = client.post(
        "/api/v1/auth/register/buyer",
        json={
            "email": email,
            "password": "BuyerPass1",
            "full_name": "Stage 6.5 Buyer",
            "phone": None,
            "organization_name": "Stage 6.5 Org",
            "industry_name": industry_name,
            "category": "food_processing",
            "state": state,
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
        "token": body["access_token"],
        "user": body["user"],
        "headers": {"Authorization": f"Bearer {body['access_token']}"},
    }


def _farmer(client, db=None, district="Kolar", crop_ids=None):
    email = f"farmer65_{uuid.uuid4().hex[:8]}@example.com"
    response = client.post(
        "/api/v1/auth/register/farmer",
        json={
            "email": email,
            "password": "FarmerPass1",
            "full_name": "Stage 6.5 Farmer",
            "phone": None,
            "state": "Karnataka",
            "district": district,
            "crop_ids": crop_ids or ["crop_tomato", "crop_onion"],
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    return {
        "email": email,
        "token": body["access_token"],
        "user": body["user"],
        "headers": {"Authorization": f"Bearer {body['access_token']}"},
    }


def _admin(client, db):
    from backend.app.core.security import hash_password
    from backend.app.database.domain.enums import UserRole
    from backend.app.database.domain.identity import User

    user = User(
        email=f"admin65_{uuid.uuid4().hex[:8]}@example.com",
        password_hash=hash_password("AdminPass1"),
        role=UserRole.ADMIN,
        full_name="Stage 6.5 Admin",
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
            "evidence_reference": "TEST-EVIDENCE-65",
            "notes": "Stage 6.5 verification evidence.",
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
        "title": "Stage 6.5 tomato requirement",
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
        **overrides,
    }
    response = client.post("/api/v1/listings", json=body, headers=farmer["headers"])
    assert response.status_code == 201, response.text
    return response.json()


def _opportunity(client, db, buyer=None, admin=None, requirement_overrides=None, listing_overrides=None):
    buyer = buyer or _buyer(client, db)
    admin = admin or _admin(client, db)
    industry = _verified_industry(client, db, admin, buyer)
    requirement = _requirement(
        client, buyer, industry["id"], **(requirement_overrides or {})
    )
    farmer = _farmer(client, db)
    listing = _listing(client, farmer, **(listing_overrides or {}))
    return {
        "buyer": buyer,
        "admin": admin,
        "industry": industry,
        "requirement": requirement,
        "farmer": farmer,
        "listing": listing,
    }


def _create_enquiry(client, farmer, listing, requirement, message="Interested in this requirement."):
    return client.post(
        "/api/v1/enquiries",
        json={
            "listing_code": listing["listing_code"],
            "requirement_id": requirement["id"],
            "message": message,
        },
        headers=farmer["headers"],
    )


def _action(client, enquiry_id, action, headers, **payload):
    return client.post(
        f"/api/v1/enquiries/{enquiry_id}/{action}", json=payload, headers=headers
    )


def _set_listing(db, listing_id, **values):
    from backend.app.database.domain.agriculture import ProduceListing

    db.expire_all()
    row = db.query(ProduceListing).filter(ProduceListing.id == listing_id).first()
    for key, value in values.items():
        setattr(row, key, value)
    db.commit()


def _set_requirement(db, requirement_id, **values):
    from backend.app.database.domain.identity import IndustryRequirement

    db.expire_all()
    row = (
        db.query(IndustryRequirement)
        .filter(IndustryRequirement.id == requirement_id)
        .first()
    )
    for key, value in values.items():
        setattr(row, key, value)
    db.commit()


def _set_industry(db, industry_id, **values):
    from backend.app.database.domain.identity import Industry

    db.expire_all()
    row = db.query(Industry).filter(Industry.id == industry_id).first()
    for key, value in values.items():
        setattr(row, key, value)
    db.commit()


# --------------------------------------------------------------------------- #
# Creation, projection and ownership
# --------------------------------------------------------------------------- #
def test_farmer_creates_enquiry_and_both_parties_can_read_it(client, db):
    ctx = _opportunity(client, db)
    response = _create_enquiry(
        client, ctx["farmer"], ctx["listing"], ctx["requirement"]
    )
    assert response.status_code == 201, response.text
    enquiry = response.json()
    assert enquiry["status"] == "submitted"
    assert enquiry["enquiry_code"].startswith("ENQ-")
    assert enquiry["farmer_id"]
    assert enquiry["farmer_name"] == "Stage 6.5 Farmer"
    assert enquiry["industry_id"] == ctx["industry"]["id"]
    assert enquiry["requirement_id"] == ctx["requirement"]["id"]
    assert enquiry["listing"]["listing_code"] == ctx["listing"]["listing_code"]
    assert enquiry["requirement"]["title"] == "Stage 6.5 tomato requirement"
    assert "not a purchase" in enquiry["disclaimer"].lower()
    assert enquiry["last_response"] is None

    mine = client.get("/api/v1/enquiries/mine", headers=ctx["farmer"]["headers"])
    assert mine.status_code == 200, mine.text
    assert mine.json()["total"] == 1
    assert mine.json()["status_counts"]["submitted"] == 1

    incoming = client.get(
        "/api/v1/enquiries/incoming", headers=ctx["buyer"]["headers"]
    )
    assert incoming.status_code == 200, incoming.text
    assert incoming.json()["total"] == 1

    for headers in (ctx["farmer"]["headers"], ctx["buyer"]["headers"]):
        detail = client.get(
            f"/api/v1/enquiries/{enquiry['id']}", headers=headers
        )
        assert detail.status_code == 200, detail.text

    history = client.get(
        f"/api/v1/enquiries/{enquiry['id']}/events",
        headers=ctx["farmer"]["headers"],
    )
    assert history.status_code == 200, history.text
    events = history.json()["items"]
    assert [event["action"] for event in events] == ["submitted"]
    assert events[0]["from_status"] is None
    assert events[0]["to_status"] == "submitted"
    assert events[0]["actor_role"] == "farmer"
    assert events[0]["actor_user_id"] == ctx["farmer"]["user"]["id"]


def test_farmer_cannot_enquire_about_another_farmers_listing(client, db):
    ctx = _opportunity(client, db)
    other = _farmer(client, db)
    response = _create_enquiry(client, other, ctx["listing"], ctx["requirement"])
    assert response.status_code == 404, response.text


def test_duplicate_active_enquiry_is_idempotent_and_resubmission_after_rejection_allowed(
    client, db
):
    ctx = _opportunity(client, db)
    first = _create_enquiry(client, ctx["farmer"], ctx["listing"], ctx["requirement"])
    assert first.status_code == 201, first.text
    second = _create_enquiry(client, ctx["farmer"], ctx["listing"], ctx["requirement"])
    assert second.status_code == 200, second.text
    assert second.json()["id"] == first.json()["id"]

    reject = _action(
        client, first.json()["id"], "reject", ctx["buyer"]["headers"],
        reason="Quality specification not met.",
    )
    assert reject.status_code == 200, reject.text
    assert reject.json()["status"] == "rejected"

    again = _create_enquiry(client, ctx["farmer"], ctx["listing"], ctx["requirement"])
    assert again.status_code == 201, again.text
    assert again.json()["id"] != first.json()["id"]


# --------------------------------------------------------------------------- #
# Eligibility validation (never trusted from the browser)
# --------------------------------------------------------------------------- #
def test_unverified_suspended_and_demonstration_industries_are_rejected(client, db):
    from backend.app.database.domain.enums import DataOrigin, VerificationStatus

    ctx = _opportunity(client, db)
    for values in (
        {"verification": VerificationStatus.PENDING},
        {
            "verification": VerificationStatus.SUSPENDED,
            "is_active": False,
        },
        {"data_origin": DataOrigin.DEMONSTRATION},
    ):
        _set_industry(db, ctx["industry"]["id"], **values)
        response = _create_enquiry(
            client, ctx["farmer"], ctx["listing"], ctx["requirement"]
        )
        assert response.status_code == 400, response.text
        assert "industry" in response.json()["detail"]["message"].lower()
        # Restore a verified, active, real record for the next case.
        _set_industry(
            db,
            ctx["industry"]["id"],
            verification=VerificationStatus.VERIFIED,
            is_active=True,
            data_origin=DataOrigin.USER_REGISTERED,
        )


def test_withdrawn_expired_and_draft_listings_are_rejected(client, db):
    from backend.app.database.domain.enums import ListingStatus

    ctx = _opportunity(client, db)
    _set_listing(db, ctx["listing"]["id"], status=ListingStatus.WITHDRAWN)
    response = _create_enquiry(client, ctx["farmer"], ctx["listing"], ctx["requirement"])
    assert response.status_code == 400, response.text

    _set_listing(
        db,
        ctx["listing"]["id"],
        status=ListingStatus.PUBLISHED,
        available_until=date.today() - timedelta(days=1),
    )
    response = _create_enquiry(client, ctx["farmer"], ctx["listing"], ctx["requirement"])
    assert response.status_code == 400, response.text

    _set_listing(
        db,
        ctx["listing"]["id"],
        status=ListingStatus.DRAFT,
        available_until=None,
    )
    response = _create_enquiry(client, ctx["farmer"], ctx["listing"], ctx["requirement"])
    assert response.status_code == 400, response.text


def test_paused_closed_and_expired_requirements_are_rejected(client, db):
    from backend.app.database.domain.enums import RequirementStatus

    ctx = _opportunity(client, db)
    for status in (
        RequirementStatus.PAUSED,
        RequirementStatus.CLOSED,
        RequirementStatus.EXPIRED,
    ):
        _set_requirement(
            db, ctx["requirement"]["id"], status=status, is_active=False
        )
        response = _create_enquiry(
            client, ctx["farmer"], ctx["listing"], ctx["requirement"]
        )
        assert response.status_code == 400, response.text
        _set_requirement(
            db,
            ctx["requirement"]["id"],
            status=RequirementStatus.PUBLISHED,
            is_active=True,
        )


def test_incompatible_commodity_is_rejected(client, db):
    ctx = _opportunity(client, db)
    onion = _listing(client, ctx["farmer"], crop_id="crop_onion", variety="Red")
    response = _create_enquiry(client, ctx["farmer"], onion, ctx["requirement"])
    assert response.status_code == 400, response.text
    assert "commodity" in response.json()["detail"]["message"].lower()


# --------------------------------------------------------------------------- #
# Lifecycle and transitions
# --------------------------------------------------------------------------- #
def test_full_lifecycle_information_request_response_and_acceptance(client, db):
    ctx = _opportunity(client, db)
    enquiry = _create_enquiry(
        client, ctx["farmer"], ctx["listing"], ctx["requirement"]
    ).json()
    eid = enquiry["id"]

    reviewed = _action(client, eid, "review", ctx["buyer"]["headers"])
    assert reviewed.status_code == 200, reviewed.text
    assert reviewed.json()["status"] == "under_review"

    # Repeating the same transition is idempotent.
    again = _action(client, eid, "review", ctx["buyer"]["headers"])
    assert again.status_code == 200, again.text
    assert again.json()["version"] == reviewed.json()["version"]

    missing_reason = _action(
        client, eid, "request-information", ctx["buyer"]["headers"], reason=""
    )
    assert missing_reason.status_code == 400, missing_reason.text

    requested = _action(
        client,
        eid,
        "request-information",
        ctx["buyer"]["headers"],
        reason="Please confirm the harvest date and batch size.",
    )
    assert requested.status_code == 200, requested.text
    assert requested.json()["status"] == "information_requested"
    assert requested.json()["awaits_farmer_response"] is True
    assert "harvest date" in requested.json()["last_response"]

    # Industry cannot skip ahead while waiting for the farmer.
    early_accept = _action(client, eid, "accept", ctx["buyer"]["headers"])
    assert early_accept.status_code == 400, early_accept.text

    missing_info = _action(
        client, eid, "information", ctx["farmer"]["headers"], message=""
    )
    assert missing_info.status_code == 400, missing_info.text

    supplied = _action(
        client,
        eid,
        "information",
        ctx["farmer"]["headers"],
        message="Harvested on the 3rd; 500 kg in one lot.",
    )
    assert supplied.status_code == 200, supplied.text
    assert supplied.json()["status"] == "under_review"
    assert "500 kg" in supplied.json()["last_farmer_message"]
    assert supplied.json()["awaits_farmer_response"] is False

    responded = _action(
        client,
        eid,
        "respond",
        ctx["buyer"]["headers"],
        message="Thank you. We are checking the lot against our line.",
    )
    assert responded.status_code == 200, responded.text
    assert responded.json()["status"] == "under_review"
    assert "checking the lot" in responded.json()["last_response"]

    accepted = _action(
        client, eid, "accept", ctx["buyer"]["headers"], message="We would like to proceed."
    )
    assert accepted.status_code == 200, accepted.text
    body = accepted.json()
    assert body["status"] == "accepted"
    assert body["is_terminal"] is True
    assert body["accepted_at"] is not None
    assert "not a purchase" in body["disclaimer"].lower()

    # Terminal enquiries cannot be reopened or re-rejected.
    assert _action(client, eid, "reject", ctx["buyer"]["headers"], reason="Changed mind.").status_code == 400
    assert _action(client, eid, "withdraw", ctx["farmer"]["headers"]).status_code == 400
    assert _action(client, eid, "review", ctx["buyer"]["headers"]).status_code == 400

    history = client.get(
        f"/api/v1/enquiries/{eid}/events", headers=ctx["buyer"]["headers"]
    )
    assert history.status_code == 200, history.text
    actions = [item["action"] for item in history.json()["items"]]
    assert actions == [
        "submitted",
        "reviewed",
        "information_requested",
        "information_provided",
        "responded",
        "accepted",
    ]
    for item in history.json()["items"]:
        assert item["enquiry_id"] == eid
        assert item["created_at"]
        assert item["actor_user_id"] is not None
        assert item["actor_role"] in {"farmer", "buyer"}


def test_reject_requires_reason_and_is_terminal(client, db):
    ctx = _opportunity(client, db)
    eid = _create_enquiry(
        client, ctx["farmer"], ctx["listing"], ctx["requirement"]
    ).json()["id"]

    assert _action(client, eid, "reject", ctx["buyer"]["headers"]).status_code == 400
    rejected = _action(
        client, eid, "reject", ctx["buyer"]["headers"], reason="No capacity this month."
    )
    assert rejected.status_code == 200, rejected.text
    body = rejected.json()
    assert body["status"] == "rejected"
    assert body["last_response"] == "No capacity this month."
    assert _action(client, eid, "accept", ctx["buyer"]["headers"]).status_code == 400
    assert _action(client, eid, "withdraw", ctx["farmer"]["headers"]).status_code == 400


def test_farmer_can_withdraw_and_view_history(client, db):
    ctx = _opportunity(client, db)
    eid = _create_enquiry(
        client, ctx["farmer"], ctx["listing"], ctx["requirement"]
    ).json()["id"]

    withdrawn = _action(
        client, eid, "withdraw", ctx["farmer"]["headers"], reason="Found another buyer."
    )
    assert withdrawn.status_code == 200, withdrawn.text
    assert withdrawn.json()["status"] == "withdrawn"
    assert withdrawn.json()["withdrawn_at"] is not None
    assert _action(client, eid, "review", ctx["buyer"]["headers"]).status_code == 400

    history = client.get(
        f"/api/v1/enquiries/{eid}/events", headers=ctx["farmer"]["headers"]
    )
    assert [item["action"] for item in history.json()["items"]] == [
        "submitted",
        "withdrawn",
    ]


def test_accept_revalidates_stale_listing_and_requirement(client, db):
    from backend.app.database.domain.enums import ListingStatus, RequirementStatus

    ctx = _opportunity(client, db)
    eid = _create_enquiry(
        client, ctx["farmer"], ctx["listing"], ctx["requirement"]
    ).json()["id"]

    _set_listing(db, ctx["listing"]["id"], status=ListingStatus.WITHDRAWN)
    stale_listing = _action(client, eid, "accept", ctx["buyer"]["headers"])
    assert stale_listing.status_code == 400, stale_listing.text
    assert "listing" in stale_listing.json()["detail"]["message"].lower()

    _set_listing(db, ctx["listing"]["id"], status=ListingStatus.PUBLISHED)
    _set_requirement(
        db, ctx["requirement"]["id"], status=RequirementStatus.EXPIRED, is_active=False
    )
    stale_requirement = _action(client, eid, "accept", ctx["buyer"]["headers"])
    assert stale_requirement.status_code == 400, stale_requirement.text
    assert "requirement" in stale_requirement.json()["detail"]["message"].lower()

    detail = client.get(f"/api/v1/enquiries/{eid}", headers=ctx["farmer"]["headers"])
    assert detail.json()["status"] == "submitted"


def test_optimistic_concurrency_version_conflicts(client, db):
    ctx = _opportunity(client, db)
    eid = _create_enquiry(
        client, ctx["farmer"], ctx["listing"], ctx["requirement"]
    ).json()["id"]

    stale = _action(
        client, eid, "review", ctx["buyer"]["headers"], expected_version=99
    )
    assert stale.status_code == 409, stale.text
    assert "reload" in stale.json()["detail"]["message"].lower()

    reviewed = _action(
        client, eid, "review", ctx["buyer"]["headers"], expected_version=1
    )
    assert reviewed.status_code == 200, reviewed.text
    assert reviewed.json()["version"] == 2

    stale_request = _action(
        client,
        eid,
        "request-information",
        ctx["buyer"]["headers"],
        reason="Need more detail.",
        expected_version=1,
    )
    assert stale_request.status_code == 409, stale_request.text


# --------------------------------------------------------------------------- #
# Privacy and authorization
# --------------------------------------------------------------------------- #
def test_cross_farmer_and_cross_organisation_privacy(client, db):
    ctx = _opportunity(client, db)
    eid = _create_enquiry(
        client, ctx["farmer"], ctx["listing"], ctx["requirement"]
    ).json()["id"]

    other_farmer = _farmer(client, db)
    assert client.get(
        f"/api/v1/enquiries/{eid}", headers=other_farmer["headers"]
    ).status_code == 404
    assert client.get(
        "/api/v1/enquiries/mine", headers=other_farmer["headers"]
    ).json()["total"] == 0

    other_buyer = _buyer(client, db, industry_name="Unrelated Stage65 Unit")
    assert client.get(
        f"/api/v1/enquiries/{eid}", headers=other_buyer["headers"]
    ).status_code == 404
    assert client.get(
        "/api/v1/enquiries/incoming", headers=other_buyer["headers"]
    ).json()["total"] == 0
    assert _action(
        client, eid, "review", other_buyer["headers"]
    ).status_code == 404

    admin = ctx["admin"]
    assert client.get(
        f"/api/v1/enquiries/{eid}", headers=admin["headers"]
    ).status_code == 200
    assert client.get(
        f"/api/v1/enquiries/{eid}/events", headers=admin["headers"]
    ).status_code == 200
    # Admin is a read-only participant: no impersonation of the industry.
    assert _action(client, eid, "review", admin["headers"]).status_code == 403


def test_unauthorized_and_role_guards(client, db):
    ctx = _opportunity(client, db)

    assert client.get("/api/v1/enquiries/mine").status_code == 401
    assert client.get("/api/v1/enquiries/incoming").status_code == 401
    assert _create_enquiry(client, {"headers": {}}, ctx["listing"], ctx["requirement"]).status_code == 401

    assert client.get(
        "/api/v1/enquiries/incoming", headers=ctx["farmer"]["headers"]
    ).status_code == 403
    assert _create_enquiry(
        client, ctx["buyer"], ctx["listing"], ctx["requirement"]
    ).status_code == 403

    unapproved_email = f"unapproved65_{uuid.uuid4().hex[:8]}@example.com"
    registration = client.post(
        "/api/v1/auth/register/buyer",
        json={
            "email": unapproved_email,
            "password": "BuyerPass1",
            "full_name": "Unapproved Buyer",
            "phone": None,
            "organization_name": "Unapproved Org",
            "industry_name": "Unapproved Unit",
            "category": "food_processing",
            "state": "Karnataka",
            "district": "Kolar",
        },
    )
    assert registration.status_code == 201, registration.text
    unapproved = {
        "headers": {"Authorization": f"Bearer {registration.json()['access_token']}"}
    }
    assert client.get(
        "/api/v1/enquiries/incoming", headers=unapproved["headers"]
    ).status_code == 403

    eid = _create_enquiry(
        client, ctx["farmer"], ctx["listing"], ctx["requirement"]
    ).json()["id"]
    # A farmer cannot use an industry action on their own enquiry.
    assert _action(client, eid, "review", ctx["farmer"]["headers"]).status_code == 403


def test_input_length_validation(client, db):
    ctx = _opportunity(client, db)
    too_long = "x" * 2001
    response = _create_enquiry(
        client, ctx["farmer"], ctx["listing"], ctx["requirement"], message=too_long
    )
    assert response.status_code == 422, response.text

    blank = client.post(
        "/api/v1/enquiries",
        json={"listing_code": " ", "requirement_id": ctx["requirement"]["id"]},
        headers=ctx["farmer"]["headers"],
    )
    assert blank.status_code in {404, 422}, blank.text
