"""Stage 6.8 — backend security and access-control integration tests.

Every actor and record is disposable TEST DATA created through the normal
registration and business endpoints. The module verifies authorization on the
backend; it does not rely on frontend route guards.
"""
from __future__ import annotations

import uuid
from datetime import date, timedelta

from backend.app.database.domain.enquiries import IndustryEnquiry
from backend.app.database.domain.identity import BuyerProfile, FarmerProfile
from backend.app.database.domain.negotiations import (
    EnquiryNegotiation,
    ProcurementAgreement,
)


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def _farmer(client, full_name="TEST DATA Security Farmer"):
    email = f"farmer68sec_{uuid.uuid4().hex[:8]}@example.com"
    phone = f"+91-9{uuid.uuid4().int % 1_000_000_000:09d}"
    response = client.post(
        "/api/v1/auth/register/farmer",
        json={
            "email": email,
            "password": "FarmerPass1",
            "full_name": full_name,
            "phone": phone,
            "state": "Karnataka",
            "district": "Kolar",
            "crop_ids": ["crop_tomato"],
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    return {
        "email": email,
        "phone": phone,
        "user": body["user"],
        "headers": {"Authorization": f"Bearer {body['access_token']}"},
    }


def _buyer(client, db, industry_name=None):
    from backend.app.database.domain.enums import VerificationStatus

    name = industry_name or f"TEST DATA Security Unit {uuid.uuid4().hex[:6]}"
    email = f"buyer68sec_{uuid.uuid4().hex[:8]}@example.com"
    phone = f"+91-9{uuid.uuid4().int % 1_000_000_000:09d}"
    response = client.post(
        "/api/v1/auth/register/buyer",
        json={
            "email": email,
            "password": "BuyerPass1",
            "full_name": "TEST DATA Security Buyer",
            "phone": phone,
            "organization_name": f"TEST DATA Security Org {uuid.uuid4().hex[:6]}",
            "industry_name": name,
            "category": "food_processing",
            "state": "Karnataka",
            "district": "Kolar",
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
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
        "profile_id": profile.id,
        "headers": {"Authorization": f"Bearer {body['access_token']}"},
    }


def _admin(client, db):
    from backend.app.core.security import hash_password
    from backend.app.database.domain.enums import UserRole
    from backend.app.database.domain.identity import User

    user = User(
        email=f"admin68sec_{uuid.uuid4().hex[:8]}@example.com",
        password_hash=hash_password("AdminPass1"),
        role=UserRole.ADMIN,
        full_name="TEST DATA Security Administrator",
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    login = client.post(
        "/api/v1/auth/login",
        json={"email": user.email, "password": "AdminPass1"},
    )
    assert login.status_code == 200, login.text
    return {
        "user": {"id": user.id, "email": user.email},
        "headers": {"Authorization": f"Bearer {login.json()['access_token']}"},
    }


def _industry(client, buyer):
    response = client.get("/api/v1/industries/mine/list", headers=buyer["headers"])
    assert response.status_code == 200, response.text
    return response.json()["items"][0]


def _verified_industry(client, admin, buyer):
    industry = _industry(client, buyer)
    patch = client.patch(
        f"/api/v1/industries/{industry['id']}",
        json={
            "latitude": 13.1357,
            "longitude": 78.1325,
            "contact_phone": "+91-9333333368",
            "contact_email": "security-industry@example.com",
            "processing_purpose": "TEST DATA security workflow",
            "pickup_available": True,
        },
        headers=buyer["headers"],
    )
    assert patch.status_code == 200, patch.text
    submitted = client.post(
        f"/api/v1/industries/{industry['id']}/submit-review",
        headers=buyer["headers"],
    )
    assert submitted.status_code == 200, submitted.text
    verified = client.post(
        f"/api/v1/industries/{industry['id']}/verify?approved=true",
        json={
            "reason": "TEST DATA security registry check.",
            "evidence_type": "registry_certificate",
            "evidence_reference": f"TEST-DATA-SEC-{uuid.uuid4().hex[:8]}",
            "notes": "TEST DATA evidence; not a real registry record.",
        },
        headers=admin["headers"],
    )
    assert verified.status_code == 200, verified.text
    return verified.json()


def _requirement(client, buyer, industry_id, status="published"):
    response = client.post(
        f"/api/v1/industries/{industry_id}/requirements",
        json={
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
            "processing_purpose": "TEST DATA security requirement",
            "valid_from": date.today().isoformat(),
            "valid_to": (date.today() + timedelta(days=30)).isoformat(),
            "status": status,
            "title": "TEST DATA security tomato requirement",
        },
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
        "village": "TEST DATA Security Village",
        "harvest_date": (date.today() - timedelta(days=1)).isoformat(),
        "available_from": date.today().isoformat(),
        "available_until": (date.today() + timedelta(days=20)).isoformat(),
        "title": "TEST DATA security tomato lot",
    }
    body.update(overrides)
    response = client.post("/api/v1/listings", json=body, headers=farmer["headers"])
    assert response.status_code == 201, response.text
    return response.json()


def _enquiry(client, farmer, listing, requirement):
    response = client.post(
        "/api/v1/enquiries",
        json={
            "listing_code": listing["listing_code"],
            "requirement_id": requirement["id"],
            "message": "TEST DATA security enquiry.",
        },
        headers=farmer["headers"],
    )
    # Repeating an open enquiry is idempotent and returns the existing row.
    assert response.status_code in (200, 201), response.text
    return response.json()


def _accepted_enquiry(client, buyer, farmer, listing, requirement):
    enquiry = _enquiry(client, farmer, listing, requirement)
    accepted = client.post(
        f"/api/v1/enquiries/{enquiry['id']}/accept",
        json={"message": "TEST DATA security acceptance."},
        headers=buyer["headers"],
    )
    assert accepted.status_code == 200, accepted.text
    return accepted.json()


def _proposal(price=25):
    return {
        "quantity": 500,
        "unit": "kg",
        "price_per_unit": price,
        "currency": "INR",
        "collection_or_delivery_date": (date.today() + timedelta(days=7)).isoformat(),
        "location": "TEST DATA security collection point",
        "terms": "TEST DATA security terms.",
    }


def _negotiation(client, buyer, farmer, enquiry, price=25):
    created = client.post(
        "/api/v1/negotiations",
        json={
            "enquiry_id": enquiry["id"],
            "message": "TEST DATA security negotiation.",
            "initial_proposal": _proposal(price),
        },
        headers=farmer["headers"],
    )
    assert created.status_code == 201, created.text
    negotiation = created.json()
    counter = client.post(
        f"/api/v1/negotiations/{negotiation['id']}/proposals",
        json={
            **_proposal(price + 3),
            "parent_proposal_id": negotiation["latest_proposal"]["id"],
        },
        headers=buyer["headers"],
    )
    assert counter.status_code == 200, counter.text
    negotiation = counter.json()
    accepted = client.post(
        f"/api/v1/negotiations/{negotiation['id']}/proposals/"
        f"{negotiation['latest_proposal']['id']}/accept",
        json={"message": "TEST DATA security agreed."},
        headers=farmer["headers"],
    )
    assert accepted.status_code == 200, accepted.text
    return accepted.json()


def _agreement(client, farmer, negotiation):
    response = client.post(
        "/api/v1/agreements",
        json={"negotiation_id": negotiation["id"], "note": "TEST DATA security agreement."},
        headers=farmer["headers"],
    )
    assert response.status_code == 201, response.text
    return response.json()


# --------------------------------------------------------------------------- #
# Authentication
# --------------------------------------------------------------------------- #
def test_protected_endpoints_reject_unauthenticated_access(client):
    cases = [
        ("get", "/api/v1/listings/mine", None),
        ("post", "/api/v1/listings", {}),
        ("get", "/api/v1/enquiries/mine", None),
        ("get", "/api/v1/enquiries/incoming", None),
        ("get", "/api/v1/negotiations/mine", None),
        ("get", "/api/v1/negotiations/incoming", None),
        ("get", "/api/v1/agreements/mine", None),
        ("get", "/api/v1/agreements/incoming", None),
        ("get", "/api/v1/notifications", None),
        ("get", "/api/v1/notifications/unread-count", None),
        ("get", "/api/v1/farmers/me/dashboard", None),
        ("get", "/api/v1/buyers/me/dashboard", None),
        ("get", "/api/v1/admin/dashboard", None),
        ("get", "/api/v1/industries/mine/list", None),
        ("get", "/api/v1/industries/requirements/mine", None),
        ("post", "/api/v1/industries/match", {}),
    ]
    for method, path, body in cases:
        if method == "get":
            response = client.get(path)
        else:
            response = client.post(path, json=body)
        assert response.status_code == 401, (method, path, response.status_code, response.text)


# --------------------------------------------------------------------------- #
# Farmer isolation
# --------------------------------------------------------------------------- #
def test_farmer_records_are_isolated_between_farmers(client, db):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    owner = _farmer(client, "TEST DATA Owner Farmer")
    other = _farmer(client, "TEST DATA Other Farmer")
    industry = _verified_industry(client, admin, buyer)
    requirement = _requirement(client, buyer, industry["id"])
    listing = _listing(client, owner)
    enquiry = _enquiry(client, owner, listing, requirement)

    assert client.get(
        f"/api/v1/listings/mine/{listing['id']}", headers=other["headers"]
    ).status_code == 404
    assert client.get(
        f"/api/v1/listings/mine/{listing['id']}/history", headers=other["headers"]
    ).status_code == 404
    assert client.patch(
        f"/api/v1/listings/mine/{listing['id']}",
        json={"quantity": 9},
        headers=other["headers"],
    ).status_code == 404
    assert client.post(
        f"/api/v1/listings/mine/{listing['id']}/publish",
        json={},
        headers=other["headers"],
    ).status_code == 404
    assert client.post(
        f"/api/v1/listings/mine/{listing['id']}/withdraw",
        json={},
        headers=other["headers"],
    ).status_code == 404
    assert client.delete(
        f"/api/v1/listings/mine/{listing['id']}/images/0",
        headers=other["headers"],
    ).status_code == 404

    assert client.get(
        f"/api/v1/enquiries/{enquiry['id']}", headers=other["headers"]
    ).status_code == 404
    assert client.get(
        f"/api/v1/enquiries/{enquiry['id']}/events", headers=other["headers"]
    ).status_code == 404
    assert client.post(
        f"/api/v1/enquiries/{enquiry['id']}/withdraw",
        json={"reason": "TEST DATA"},
        headers=other["headers"],
    ).status_code == 404
    assert client.post(
        f"/api/v1/enquiries/{enquiry['id']}/information",
        json={"message": "TEST DATA"},
        headers=other["headers"],
    ).status_code == 404

    other_list = client.get(
        "/api/v1/enquiries/mine", headers=other["headers"]
    )
    assert other_list.status_code == 200, other_list.text
    assert enquiry["id"] not in {item["id"] for item in other_list.json()["items"]}
    owner_list = client.get(
        "/api/v1/enquiries/mine", headers=owner["headers"]
    )
    assert enquiry["id"] in {item["id"] for item in owner_list.json()["items"]}

    # Another farmer cannot use the owner's private listing code.
    blocked = client.post(
        "/api/v1/enquiries",
        json={
            "listing_code": listing["listing_code"],
            "requirement_id": requirement["id"],
            "message": "TEST DATA impersonation attempt.",
        },
        headers=other["headers"],
    )
    assert blocked.status_code == 404, blocked.text

    db.expire_all()
    assert db.query(IndustryEnquiry).filter(
        IndustryEnquiry.farmer_id
        == db.query(FarmerProfile.id)
        .filter(FarmerProfile.user_id == other["user"]["id"])
        .scalar()
    ).count() == 0


# --------------------------------------------------------------------------- #
# Buyer organisation isolation
# --------------------------------------------------------------------------- #
def test_buyer_organisations_are_isolated(client, db):
    owner = _buyer(client, db)
    other = _buyer(client, db)
    admin = _admin(client, db)
    farmer = _farmer(client)
    industry = _verified_industry(client, admin, owner)
    requirement = _requirement(client, owner, industry["id"])
    draft = _requirement(client, owner, industry["id"], status="draft")
    listing = _listing(client, farmer)
    accepted = _accepted_enquiry(client, owner, farmer, listing, requirement)
    enquiry = accepted
    negotiation = _negotiation(client, owner, farmer, accepted)
    agreement = _agreement(client, farmer, negotiation)

    # Another organisation cannot mutate the requirement or its private draft.
    for method, path, body in (
        ("patch", f"/api/v1/industries/requirements/{requirement['id']}", {"offered_price_per_kg": 1}),
        ("post", f"/api/v1/industries/requirements/{requirement['id']}/publish", {}),
        ("post", f"/api/v1/industries/requirements/{requirement['id']}/pause", {}),
        ("post", f"/api/v1/industries/requirements/{requirement['id']}/resume", {}),
        ("post", f"/api/v1/industries/requirements/{requirement['id']}/close", {}),
        ("get", f"/api/v1/industries/requirements/{draft['id']}", None),
    ):
        if method == "get":
            response = client.get(path, headers=other["headers"])
        elif method == "patch":
            response = client.patch(path, json=body, headers=other["headers"])
        else:
            response = client.post(path, json=body, headers=other["headers"])
        assert response.status_code == 404, (method, path, response.text)

    other_mine = client.get(
        "/api/v1/industries/requirements/mine", headers=other["headers"]
    )
    assert requirement["id"] not in {
        item["id"] for item in other_mine.json()["items"]
    }
    assert draft["id"] not in {item["id"] for item in other_mine.json()["items"]}

    # Enquiries belong to one buying organisation.
    assert client.get(
        f"/api/v1/enquiries/{enquiry['id']}", headers=other["headers"]
    ).status_code == 404
    assert client.get(
        f"/api/v1/enquiries/{enquiry['id']}/events", headers=other["headers"]
    ).status_code == 404
    others_incoming = client.get(
        "/api/v1/enquiries/incoming", headers=other["headers"]
    )
    assert enquiry["id"] not in {
        item["id"] for item in others_incoming.json()["items"]
    }
    for action, payload in (
        ("accept", {"message": "TEST DATA"}),
        ("reject", {"reason": "TEST DATA"}),
        ("request-information", {"reason": "TEST DATA"}),
        ("respond", {"message": "TEST DATA"}),
    ):
        assert client.post(
            f"/api/v1/enquiries/{enquiry['id']}/{action}",
            json=payload,
            headers=other["headers"],
        ).status_code == 404

    # Negotiations and agreements are equally scoped.
    assert client.get(
        f"/api/v1/negotiations/{negotiation['id']}", headers=other["headers"]
    ).status_code == 404
    assert client.get(
        f"/api/v1/negotiations/{negotiation['id']}/history",
        headers=other["headers"],
    ).status_code == 404
    assert client.post(
        f"/api/v1/negotiations/{negotiation['id']}/proposals",
        json=_proposal(),
        headers=other["headers"],
    ).status_code == 404
    assert client.get(
        f"/api/v1/agreements/{agreement['id']}", headers=other["headers"]
    ).status_code == 404
    assert client.get(
        f"/api/v1/agreements/{agreement['id']}/history",
        headers=other["headers"],
    ).status_code == 404
    assert client.patch(
        f"/api/v1/agreements/{agreement['id']}/status",
        json={"status": "confirmed", "message": "TEST DATA"},
        headers=other["headers"],
    ).status_code == 404

    assert negotiation["id"] not in {
        item["id"]
        for item in client.get(
            "/api/v1/negotiations/incoming", headers=other["headers"]
        ).json()["items"]
    }
    assert agreement["id"] not in {
        item["id"]
        for item in client.get(
            "/api/v1/agreements/incoming", headers=other["headers"]
        ).json()["items"]
    }


# --------------------------------------------------------------------------- #
# Administrator-only operations
# --------------------------------------------------------------------------- #
def test_admin_endpoints_reject_farmer_and_buyer_roles(client, db):
    farmer = _farmer(client)
    buyer = _buyer(client, db)
    industry = _industry(client, buyer)

    admin_calls = [
        ("get", "/api/v1/industries/admin/pending", None),
        ("get", "/api/v1/industries/admin/history", None),
        ("get", "/api/v1/industries/requirements/admin/all", None),
        ("get", "/api/v1/admin/dashboard", None),
    ]
    for actor in (farmer, buyer):
        for method, path, body in admin_calls:
            params = {"industry_id": industry["id"]} if path.endswith("/history") else None
            response = (
                client.get(path, params=params, headers=actor["headers"])
                if method == "get"
                else client.post(path, json=body, headers=actor["headers"])
            )
            assert response.status_code == 403, (path, response.status_code, response.text)

        verify_attempt = client.post(
            f"/api/v1/industries/{industry['id']}/verify?approved=true",
            json={"reason": "TEST DATA", "evidence_reference": "TEST DATA"},
            headers=actor["headers"],
        )
        assert verify_attempt.status_code == 403, verify_attempt.text

        suspend_attempt = client.post(
            f"/api/v1/industries/{industry['id']}/suspend",
            json={"reason": "TEST DATA"},
            headers=actor["headers"],
        )
        assert suspend_attempt.status_code == 403, suspend_attempt.text


# --------------------------------------------------------------------------- #
# Privacy
# --------------------------------------------------------------------------- #
def test_private_contact_data_is_not_leaked(client, db):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    farmer = _farmer(client)
    industry = _industry(client, buyer)

    contact = client.patch(
        f"/api/v1/industries/{industry['id']}",
        json={
            "contact_phone": "+91-9444444468",
            "contact_email": "private-industry@example.com",
        },
        headers=buyer["headers"],
    )
    assert contact.status_code == 200, contact.text
    withheld = client.get(f"/api/v1/industries/{industry['id']}/contact")
    assert withheld.status_code == 200, withheld.text
    assert withheld.json()["contact_phone"] is None
    assert "withheld" in withheld.json()["note"].lower()

    verified = _verified_industry(client, admin, buyer)
    visible = client.get(f"/api/v1/industries/{verified['id']}/contact")
    assert visible.status_code == 200, visible.text
    assert visible.json()["contact_phone"] == "+91-9333333368"

    requirement = _requirement(client, buyer, verified["id"])
    listing = _listing(client, farmer)
    accepted = _accepted_enquiry(client, buyer, farmer, listing, requirement)
    enquiry = accepted
    negotiation = _negotiation(client, buyer, farmer, accepted)
    agreement = _agreement(client, farmer, negotiation)

    for path, headers in (
        (f"/api/v1/enquiries/{enquiry['id']}", buyer["headers"]),
        (f"/api/v1/negotiations/{negotiation['id']}", buyer["headers"]),
        (f"/api/v1/agreements/{agreement['id']}", buyer["headers"]),
    ):
        response = client.get(path, headers=headers)
        assert response.status_code == 200, response.text
        text = response.text
        assert farmer["phone"] not in text
        assert farmer["email"] not in text

    # Notifications carry workflow text, never farmer contact details.
    notifications = client.get(
        "/api/v1/notifications", params={"page_size": 100}, headers=buyer["headers"]
    )
    assert notifications.status_code == 200, notifications.text
    assert farmer["phone"] not in notifications.text
    assert farmer["email"] not in notifications.text


# --------------------------------------------------------------------------- #
# Manipulated identifiers and invalid transitions
# --------------------------------------------------------------------------- #
def test_manipulated_ids_and_invalid_transitions_are_rejected(client, db):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    farmer = _farmer(client)
    industry = _verified_industry(client, admin, buyer)
    requirement = _requirement(client, buyer, industry["id"])
    listing = _listing(client, farmer)
    enquiry = _enquiry(client, farmer, listing, requirement)

    not_found = [
        client.get("/api/v1/listings/mine/999999", headers=farmer["headers"]),
        client.get("/api/v1/enquiries/999999", headers=farmer["headers"]),
        client.get("/api/v1/enquiries/-1", headers=farmer["headers"]),
        client.get("/api/v1/negotiations/999999", headers=farmer["headers"]),
        client.get("/api/v1/agreements/999999", headers=farmer["headers"]),
        client.get("/api/v1/industries/999999"),
    ]
    for response in not_found:
        assert response.status_code == 404, response.text

    missing_requirement = client.post(
        "/api/v1/enquiries",
        json={
            "listing_code": listing["listing_code"],
            "requirement_id": 999999,
            "message": "TEST DATA missing requirement.",
        },
        headers=farmer["headers"],
    )
    assert missing_requirement.status_code == 404, missing_requirement.text

    missing_enquiry = client.post(
        "/api/v1/negotiations",
        json={"enquiry_id": 999999, "initial_proposal": _proposal()},
        headers=farmer["headers"],
    )
    assert missing_enquiry.status_code == 404, missing_enquiry.text

    missing_negotiation = client.post(
        "/api/v1/agreements",
        json={"negotiation_id": 999999, "note": "TEST DATA"},
        headers=farmer["headers"],
    )
    assert missing_negotiation.status_code == 404, missing_negotiation.text

    accepted = client.post(
        f"/api/v1/enquiries/{enquiry['id']}/accept",
        json={"message": "TEST DATA accepted."},
        headers=buyer["headers"],
    )
    assert accepted.status_code == 200, accepted.text
    negotiation = client.post(
        "/api/v1/negotiations",
        json={
            "enquiry_id": enquiry["id"],
            "message": "TEST DATA negotiation.",
            "initial_proposal": _proposal(),
        },
        headers=farmer["headers"],
    )
    assert negotiation.status_code == 201, negotiation.text
    negotiation = negotiation.json()

    unknown_status = client.patch(
        f"/api/v1/agreements/999999/status",
        json={"status": "approved", "message": "TEST DATA"},
        headers=farmer["headers"],
    )
    assert unknown_status.status_code == 404, unknown_status.text

    # A draft agreement cannot jump straight to completed.
    agreed = client.post(
        f"/api/v1/negotiations/{negotiation['id']}/proposals",
        json={
            **_proposal(28),
            "parent_proposal_id": negotiation["latest_proposal"]["id"],
        },
        headers=buyer["headers"],
    )
    assert agreed.status_code == 200, agreed.text
    agreed = agreed.json()
    accepted_proposal = client.post(
        f"/api/v1/negotiations/{agreed['id']}/proposals/"
        f"{agreed['latest_proposal']['id']}/accept",
        json={"message": "TEST DATA agreed."},
        headers=farmer["headers"],
    )
    assert accepted_proposal.status_code == 200, accepted_proposal.text
    agreement = _agreement(client, farmer, accepted_proposal.json())

    jump = client.patch(
        f"/api/v1/agreements/{agreement['id']}/status",
        json={"status": "completed", "message": "TEST DATA invalid jump."},
        headers=farmer["headers"],
    )
    assert jump.status_code == 400, jump.text
    unknown = client.patch(
        f"/api/v1/agreements/{agreement['id']}/status",
        json={"status": "approved", "message": "TEST DATA unknown status."},
        headers=farmer["headers"],
    )
    assert unknown.status_code == 400, unknown.text

    db.expire_all()
    assert db.query(ProcurementAgreement).filter(
        ProcurementAgreement.id == agreement["id"]
    ).one().status.value == "draft"


# --------------------------------------------------------------------------- #
# Suspension revalidation
# --------------------------------------------------------------------------- #
def test_suspension_blocks_pending_acceptance_and_agreement_creation(client, db):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    farmer = _farmer(client)
    industry = _verified_industry(client, admin, buyer)
    requirement = _requirement(client, buyer, industry["id"])

    pending_listing = _listing(client, farmer, title="TEST DATA pending lot")
    pending_enquiry = _enquiry(client, farmer, pending_listing, requirement)

    agreed_listing = _listing(client, farmer, title="TEST DATA agreed lot")
    agreed_enquiry = _accepted_enquiry(
        client, buyer, farmer, agreed_listing, requirement
    )
    negotiation = _negotiation(client, buyer, farmer, agreed_enquiry)

    suspended = client.post(
        f"/api/v1/industries/{industry['id']}/suspend",
        json={"reason": "TEST DATA security suspension."},
        headers=admin["headers"],
    )
    assert suspended.status_code == 200, suspended.text

    blocked_accept = client.post(
        f"/api/v1/enquiries/{pending_enquiry['id']}/accept",
        json={"message": "TEST DATA acceptance after suspension."},
        headers=buyer["headers"],
    )
    assert blocked_accept.status_code == 400, blocked_accept.text

    blocked_agreement = client.post(
        "/api/v1/agreements",
        json={
            "negotiation_id": negotiation["id"],
            "note": "TEST DATA agreement after suspension.",
        },
        headers=farmer["headers"],
    )
    assert blocked_agreement.status_code == 400, blocked_agreement.text
    assert "industry" in blocked_agreement.json()["detail"]["message"].lower()

    db.expire_all()
    assert db.query(ProcurementAgreement).filter(
        ProcurementAgreement.negotiation_id == negotiation["id"]
    ).count() == 0
    assert db.query(IndustryEnquiry).filter(
        IndustryEnquiry.id == pending_enquiry["id"]
    ).one().status.value == "submitted"


# --------------------------------------------------------------------------- #
# Concurrency and duplicate submissions
# --------------------------------------------------------------------------- #
def test_duplicate_and_stale_writes_have_no_side_effects(client, db):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    farmer = _farmer(client)
    industry = _verified_industry(client, admin, buyer)
    requirement = _requirement(client, buyer, industry["id"])
    listing = _listing(client, farmer)

    first = _enquiry(client, farmer, listing, requirement)
    replay = _enquiry(client, farmer, listing, requirement)
    assert replay["id"] == first["id"]
    db.expire_all()
    assert db.query(IndustryEnquiry).filter(
        IndustryEnquiry.listing_id == listing["id"],
        IndustryEnquiry.requirement_id == requirement["id"],
        IndustryEnquiry.farmer_id
        == db.query(FarmerProfile.id)
        .filter(FarmerProfile.user_id == farmer["user"]["id"])
        .scalar(),
    ).count() == 1

    stale_listing = client.patch(
        f"/api/v1/listings/mine/{listing['id']}",
        json={"quantity": 900, "version": 999},
        headers=farmer["headers"],
    )
    assert stale_listing.status_code == 409, stale_listing.text

    stale_requirement = client.patch(
        f"/api/v1/industries/requirements/{requirement['id']}",
        json={"offered_price_per_kg": 99, "expected_version": 999},
        headers=buyer["headers"],
    )
    assert stale_requirement.status_code == 409, stale_requirement.text

    accepted = client.post(
        f"/api/v1/enquiries/{first['id']}/accept",
        json={"message": "TEST DATA accepted."},
        headers=buyer["headers"],
    )
    assert accepted.status_code == 200, accepted.text
    negotiation = client.post(
        "/api/v1/negotiations",
        json={
            "enquiry_id": first["id"],
            "message": "TEST DATA negotiation.",
            "initial_proposal": _proposal(),
        },
        headers=farmer["headers"],
    )
    assert negotiation.status_code == 201, negotiation.text
    negotiation = negotiation.json()
    counter = client.post(
        f"/api/v1/negotiations/{negotiation['id']}/proposals",
        json={
            **_proposal(28),
            "parent_proposal_id": negotiation["latest_proposal"]["id"],
        },
        headers=buyer["headers"],
    )
    assert counter.status_code == 200, counter.text
    current = counter.json()
    stale_accept = client.post(
        f"/api/v1/negotiations/{current['id']}/proposals/"
        f"{current['latest_proposal']['id']}/accept",
        json={"expected_version": negotiation["version"]},
        headers=farmer["headers"],
    )
    assert stale_accept.status_code == 409, stale_accept.text
    assert client.get(
        f"/api/v1/negotiations/{current['id']}", headers=farmer["headers"]
    ).json()["status"] == "counter_proposed"

    agreed = client.post(
        f"/api/v1/negotiations/{current['id']}/proposals/"
        f"{current['latest_proposal']['id']}/accept",
        json={"expected_version": current["version"]},
        headers=farmer["headers"],
    )
    assert agreed.status_code == 200, agreed.text
    agreement = _agreement(client, farmer, agreed.json())
    replay_agreement = client.post(
        "/api/v1/agreements",
        json={"negotiation_id": agreed.json()["id"], "note": "TEST DATA replay."},
        headers=farmer["headers"],
    )
    assert replay_agreement.status_code == 200, replay_agreement.text
    assert replay_agreement.json()["id"] == agreement["id"]

    db.expire_all()
    assert db.query(ProcurementAgreement).filter(
        ProcurementAgreement.negotiation_id == agreed.json()["id"]
    ).count() == 1
    assert db.query(EnquiryNegotiation).filter(
        EnquiryNegotiation.enquiry_id == first["id"]
    ).count() == 1
