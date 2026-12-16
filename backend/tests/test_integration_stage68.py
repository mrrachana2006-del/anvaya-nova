"""Stage 6.8 — complete farmer-to-industry integration workflow.

Every actor and business record in this module is disposable test data. Names,
titles, notes and evidence references are explicitly prefixed with ``TEST DATA``
so nothing here can be mistaken for a real farmer, industry, procurement demand,
price, agreement or pilot outcome.

Business records are created through the public API. Direct database writes are
used only to simulate the passage of time (expiry) or to seed an administrator
account, never to inject a business result.
"""
from __future__ import annotations

import base64
import uuid
from datetime import date, timedelta

from sqlalchemy import func

from backend.app.database.domain.agriculture import ProduceListing
from backend.app.database.domain.enquiries import IndustryEnquiry
from backend.app.database.domain.identity import (
    BuyerProfile,
    FarmerProfile,
    IndustryRequirement,
)
from backend.app.database.domain.negotiations import (
    EnquiryNegotiation,
    ProcurementAgreement,
)


# --------------------------------------------------------------------------- #
# Test data helpers
# --------------------------------------------------------------------------- #
def _tiny_png() -> bytes:
    return base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+ip1sAAAAASUVORK5CYII="
    )


def _farmer(client, full_name="TEST DATA Farmer"):
    email = f"farmer68_{uuid.uuid4().hex[:8]}@example.com"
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


def _buyer(client, db, industry_name=None):
    name = industry_name or f"TEST DATA Unit {uuid.uuid4().hex[:6]}"
    email = f"buyer68_{uuid.uuid4().hex[:8]}@example.com"
    phone = f"+91-9{uuid.uuid4().int % 1_000_000_000:09d}"
    response = client.post(
        "/api/v1/auth/register/buyer",
        json={
            "email": email,
            "password": "BuyerPass1",
            "full_name": "TEST DATA Buyer",
            "phone": phone,
            "organization_name": f"TEST DATA Org {uuid.uuid4().hex[:6]}",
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
    # Account approval is an administrator prerequisite, not industry
    # verification. The industry itself still has to pass Stage 6.1 review.
    from backend.app.database.domain.enums import VerificationStatus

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
        email=f"admin68_{uuid.uuid4().hex[:8]}@example.com",
        password_hash=hash_password("AdminPass1"),
        role=UserRole.ADMIN,
        full_name="TEST DATA Administrator",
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
    items = response.json()["items"]
    assert items, "buyer registration should create one industry"
    return items[0]


def _submit_review(client, buyer, industry_id):
    response = client.post(
        f"/api/v1/industries/{industry_id}/submit-review",
        headers=buyer["headers"],
    )
    assert response.status_code == 200, response.text
    return response.json()


def _verify_industry(client, admin, buyer, industry=None, approved=True, evidence=True):
    industry = industry or _industry(client, buyer)
    if approved:
        patch = client.patch(
            f"/api/v1/industries/{industry['id']}",
            json={
                "latitude": 13.1357,
                "longitude": 78.1325,
                "contact_phone": "+91-9000000067",
                "contact_email": "testdata-industry@example.com",
                "processing_purpose": "TEST DATA tomato puree production",
                "pickup_available": True,
                "acceptable_defects": "<=10%",
            },
            headers=buyer["headers"],
        )
        assert patch.status_code == 200, patch.text
    _submit_review(client, buyer, industry["id"])
    payload = {"reason": "TEST DATA registry check."}
    if approved and evidence:
        payload.update(
            {
                "evidence_type": "registry_certificate",
                "evidence_reference": f"TEST-DATA-EVIDENCE-{uuid.uuid4().hex[:8]}",
                "notes": "TEST DATA verification evidence; not a real registry record.",
            }
        )
    response = client.post(
        f"/api/v1/industries/{industry['id']}/verify"
        f"?approved={'true' if approved else 'false'}",
        json=payload,
        headers=admin["headers"],
    )
    assert response.status_code == 200, response.text
    return response.json()


def _requirement_body(**overrides):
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
        "processing_purpose": "TEST DATA puree",
        "valid_from": date.today().isoformat(),
        "valid_to": (date.today() + timedelta(days=30)).isoformat(),
        "status": "draft",
        "title": "TEST DATA tomato requirement",
    }
    body.update(overrides)
    return body


def _create_requirement(client, buyer, industry_id, **overrides):
    response = client.post(
        f"/api/v1/industries/{industry_id}/requirements",
        json=_requirement_body(**overrides),
        headers=buyer["headers"],
    )
    assert response.status_code == 201, response.text
    return response.json()


def _publish_requirement(client, buyer, requirement_id):
    response = client.post(
        f"/api/v1/industries/requirements/{requirement_id}/publish",
        json={"reason": "TEST DATA publish."},
        headers=buyer["headers"],
    )
    assert response.status_code == 200, response.text
    return response.json()


def _listing_body(**overrides):
    body = {
        "title": "TEST DATA tomato lot",
        "crop_id": "crop_tomato",
        "variety": "Hybrid",
        "quantity": 500,
        "unit": "kg",
        "grade": "A",
        "freshness": "Fresh",
        "expected_price": 25,
        "state": "Karnataka",
        "district": "Kolar",
        "village": "TEST DATA Vemgal",
        "harvest_date": (date.today() - timedelta(days=1)).isoformat(),
        "available_from": date.today().isoformat(),
        "available_until": (date.today() + timedelta(days=20)).isoformat(),
        "collection_location": "TEST DATA farm gate",
        "description": "TEST DATA hand-picked tomato lot.",
        "status": "draft",
    }
    body.update(overrides)
    return body


def _create_listing_draft(client, farmer, **overrides):
    response = client.post(
        "/api/v1/listings/drafts",
        json=_listing_body(**overrides),
        headers=farmer["headers"],
    )
    assert response.status_code == 201, response.text
    return response.json()


def _publish_listing(client, farmer, listing):
    response = client.post(
        f"/api/v1/listings/mine/{listing['id']}/publish",
        json={"version": listing["version"], "reason": "TEST DATA publish."},
        headers=farmer["headers"],
    )
    assert response.status_code == 200, response.text
    return response.json()


def _proposal(**overrides):
    body = {
        "quantity": 500,
        "unit": "kg",
        "price_per_unit": 25,
        "currency": "INR",
        "collection_or_delivery_date": (date.today() + timedelta(days=7)).isoformat(),
        "location": "TEST DATA Kolar collection point",
        "terms": "TEST DATA farmer-gate loading; quality as declared.",
    }
    body.update(overrides)
    return body


def _enquiry(client, farmer, listing, requirement, message="TEST DATA enquiry."):
    return client.post(
        "/api/v1/enquiries",
        json={
            "listing_code": listing["listing_code"],
            "requirement_id": requirement["id"],
            "message": message,
        },
        headers=farmer["headers"],
    )


def _accepted_enquiry(client, buyer, farmer, listing, requirement):
    response = _enquiry(client, farmer, listing, requirement)
    assert response.status_code == 201, response.text
    enquiry = response.json()
    accepted = client.post(
        f"/api/v1/enquiries/{enquiry['id']}/accept",
        json={"message": "TEST DATA accepted for negotiation only."},
        headers=buyer["headers"],
    )
    assert accepted.status_code == 200, accepted.text
    return accepted.json()


def _notifications(client, headers):
    response = client.get(
        "/api/v1/notifications",
        params={"page_size": 100},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    return response.json()


def _events(client, headers, event_type, entity_id):
    return [
        item
        for item in _notifications(client, headers)["items"]
        if item["event_type"] == event_type
        and item["entity_id"] == str(entity_id)
    ]


def _status(value):
    return str(getattr(value, "value", value))


# --------------------------------------------------------------------------- #
# End-to-end workflow
# --------------------------------------------------------------------------- #
def test_complete_farmer_to_industry_workflow_is_consistent(client, db):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    farmer = _farmer(client, "TEST DATA Workflow Farmer")
    industry = _industry(client, buyer)

    # ---- Step 1: verification ------------------------------------------- #
    _submit_review(client, buyer, industry["id"])
    pending = client.get(
        "/api/v1/industries/admin/pending",
        params={"page_size": 100},
        headers=admin["headers"],
    )
    assert pending.status_code == 200, pending.text
    assert industry["id"] in {item["id"] for item in pending.json()["items"]}

    missing_evidence = client.post(
        f"/api/v1/industries/{industry['id']}/verify?approved=true",
        json={"reason": "TEST DATA evidence omitted."},
        headers=admin["headers"],
    )
    assert missing_evidence.status_code == 400, missing_evidence.text

    verified = _verify_industry(
        client, admin, buyer, industry=industry, approved=True, evidence=True
    )
    assert verified["verification"] == "verified"
    verification_history = client.get(
        f"/api/v1/industries/{industry['id']}/verification-history",
        headers=buyer["headers"],
    )
    assert verification_history.status_code == 200, verification_history.text
    actions = [item["action"] for item in verification_history.json()["items"]]
    assert actions == ["submitted_for_review", "approved"]

    # ---- Step 2: procurement requirement -------------------------------- #
    requirement = _create_requirement(client, buyer, industry["id"])
    assert requirement["status"] == "draft"
    assert requirement["published_at"] is None
    published_requirement = _publish_requirement(
        client, buyer, requirement["id"]
    )
    assert published_requirement["status"] == "published"
    assert published_requirement["published_at"]

    requirement_history = client.get(
        f"/api/v1/industries/requirements/{requirement['id']}/history",
        headers=buyer["headers"],
    )
    assert requirement_history.status_code == 200, requirement_history.text
    assert [item["action"] for item in requirement_history.json()["items"]] == [
        "created",
        "published",
    ]

    # ---- Step 3: farmer listing ----------------------------------------- #
    draft = _create_listing_draft(client, farmer)
    edited = client.patch(
        f"/api/v1/listings/mine/{draft['id']}",
        json={
            "quantity": 500,
            "expected_price": 25,
            "description": "TEST DATA edited before publish.",
            "version": draft["version"],
        },
        headers=farmer["headers"],
    )
    assert edited.status_code == 200, edited.text
    uploaded = client.post(
        f"/api/v1/listings/mine/{draft['id']}/images",
        files={"file": ("test-data.png", _tiny_png(), "image/png")},
        headers=farmer["headers"],
    )
    assert uploaded.status_code == 200, uploaded.text
    assert len(uploaded.json()["image_paths"]) == 1
    removed = client.delete(
        f"/api/v1/listings/mine/{draft['id']}/images/0",
        headers=farmer["headers"],
    )
    assert removed.status_code == 200, removed.text
    assert removed.json()["image_paths"] == []

    current = client.get(
        f"/api/v1/listings/mine/{draft['id']}", headers=farmer["headers"]
    ).json()
    listing = _publish_listing(client, farmer, current)
    assert listing["status"] == "published"
    assert listing["quantity_kg"] == 500

    # ---- Step 4: matching ------------------------------------------------ #
    farmer_matches = client.post(
        f"/api/v1/industries/match/listing/{listing['listing_code']}",
        headers=farmer["headers"],
    )
    assert farmer_matches.status_code == 200, farmer_matches.text
    forward = next(
        item
        for item in farmer_matches.json()
        if item["requirement_id"] == requirement["id"]
    )
    assert forward["industry_id"] == industry["id"]
    assert forward["eligible"] is True
    assert forward["quality_certified"] is False
    assert "laboratory" in forward["disclaimer"].lower() or (
        "certificate" in forward["disclaimer"].lower()
    )

    reverse = client.get(
        f"/api/v1/industries/requirements/{requirement['id']}/matches",
        params={"eligible_only": True, "page_size": 100},
        headers=buyer["headers"],
    )
    assert reverse.status_code == 200, reverse.text
    reverse_item = next(
        item
        for item in reverse.json()["items"]
        if item["listing_code"] == listing["listing_code"]
    )
    assert reverse_item["eligible"] is True
    assert reverse_item["match_score"] > 0

    # ---- Step 5: enquiry ------------------------------------------------- #
    first = _enquiry(client, farmer, listing, requirement)
    assert first.status_code == 201, first.text
    enquiry = first.json()
    assert enquiry["status"] == "submitted"
    replay = _enquiry(client, farmer, listing, requirement)
    assert replay.status_code == 200, replay.text
    assert replay.json()["id"] == enquiry["id"]

    reviewed = client.post(
        f"/api/v1/enquiries/{enquiry['id']}/review",
        json={"message": "TEST DATA under review."},
        headers=buyer["headers"],
    )
    assert reviewed.status_code == 200, reviewed.text
    assert reviewed.json()["status"] == "under_review"

    requested = client.post(
        f"/api/v1/enquiries/{enquiry['id']}/request-information",
        json={"reason": "TEST DATA: please share the harvest date."},
        headers=buyer["headers"],
    )
    assert requested.status_code == 200, requested.text
    assert requested.json()["status"] == "information_requested"

    information = client.post(
        f"/api/v1/enquiries/{enquiry['id']}/information",
        json={"message": "TEST DATA: harvested yesterday morning."},
        headers=farmer["headers"],
    )
    assert information.status_code == 200, information.text
    assert information.json()["status"] == "under_review"

    responded = client.post(
        f"/api/v1/enquiries/{enquiry['id']}/respond",
        json={"message": "TEST DATA: thank you, reviewing the lot."},
        headers=buyer["headers"],
    )
    assert responded.status_code == 200, responded.text

    accepted = client.post(
        f"/api/v1/enquiries/{enquiry['id']}/accept",
        json={"message": "TEST DATA accepted for negotiation only."},
        headers=buyer["headers"],
    )
    assert accepted.status_code == 200, accepted.text
    enquiry_doc = accepted.json()
    assert enquiry_doc["status"] == "accepted"
    assert "not a purchase" in enquiry_doc["disclaimer"].lower()

    enquiry_history = client.get(
        f"/api/v1/enquiries/{enquiry['id']}/events",
        headers=farmer["headers"],
    )
    assert enquiry_history.status_code == 200, enquiry_history.text
    enquiry_actions = [
        event["action"] for event in enquiry_history.json()["items"]
    ]
    for expected in (
        "submitted",
        "reviewed",
        "information_requested",
        "information_provided",
        "responded",
        "accepted",
    ):
        assert expected in enquiry_actions

    # ---- Step 6: negotiation and agreement ------------------------------- #
    created = client.post(
        "/api/v1/negotiations",
        json={
            "enquiry_id": enquiry["id"],
            "message": "TEST DATA: let us discuss quantity and price.",
            "initial_proposal": _proposal(),
        },
        headers=farmer["headers"],
    )
    assert created.status_code == 201, created.text
    negotiation = created.json()
    assert negotiation["status"] == "proposal_submitted"
    assert negotiation["awaiting_party"] == "industry"

    counter = client.post(
        f"/api/v1/negotiations/{negotiation['id']}/proposals",
        json={
            **_proposal(price_per_unit=28),
            "parent_proposal_id": negotiation["latest_proposal"]["id"],
        },
        headers=buyer["headers"],
    )
    assert counter.status_code == 200, counter.text
    negotiation = counter.json()
    assert negotiation["status"] == "counter_proposed"

    agreed = client.post(
        f"/api/v1/negotiations/{negotiation['id']}/proposals/"
        f"{negotiation['latest_proposal']['id']}/accept",
        json={"message": "TEST DATA accepted at INR 28 per kg."},
        headers=farmer["headers"],
    )
    assert agreed.status_code == 200, agreed.text
    negotiation = agreed.json()
    assert negotiation["status"] == "agreed"

    agreement_created = client.post(
        "/api/v1/agreements",
        json={
            "negotiation_id": negotiation["id"],
            "note": "TEST DATA agreement recorded from an agreed negotiation.",
        },
        headers=farmer["headers"],
    )
    assert agreement_created.status_code == 201, agreement_created.text
    agreement = agreement_created.json()
    assert agreement["status"] == "draft"
    replay_agreement = client.post(
        "/api/v1/agreements",
        json={"negotiation_id": negotiation["id"], "note": "TEST DATA replay."},
        headers=farmer["headers"],
    )
    assert replay_agreement.status_code == 200, replay_agreement.text
    assert replay_agreement.json()["id"] == agreement["id"]

    for status_value, actor in (
        ("confirmed", farmer),
        ("in_progress", buyer),
        ("completed", farmer),
    ):
        transition = client.patch(
            f"/api/v1/agreements/{agreement['id']}/status",
            json={
                "status": status_value,
                "message": f"TEST DATA moved to {status_value}.",
            },
            headers=actor["headers"],
        )
        assert transition.status_code == 200, transition.text
        agreement = transition.json()
        assert agreement["status"] == status_value

    agreement_history = client.get(
        f"/api/v1/agreements/{agreement['id']}/history",
        headers=farmer["headers"],
    )
    assert agreement_history.status_code == 200, agreement_history.text
    agreement_actions = [
        event["action"] for event in agreement_history.json()["items"]
    ]
    assert "agreement_completed" in agreement_actions

    # ---- Step 7: notifications ------------------------------------------- #
    buyer_notifications = _notifications(client, buyer["headers"])
    farmer_notifications = _notifications(client, farmer["headers"])
    assert len(
        _events(
            client,
            buyer["headers"],
            "enquiry_received",
            enquiry["id"],
        )
    ) == 1
    assert len(
        _events(
            client,
            farmer["headers"],
            "enquiry_accepted",
            enquiry["id"],
        )
    ) == 1
    assert len(
        _events(
            client,
            buyer["headers"],
            "agreement_confirmed",
            agreement["id"],
        )
    ) == 1
    assert len(
        _events(
            client,
            farmer["headers"],
            "agreement_status_changed",
            agreement["id"],
        )
    ) == 1
    assert buyer_notifications["unread_count"] > 0
    assert farmer_notifications["unread_count"] > 0

    unread_before = farmer_notifications["unread_count"]
    one = next(item for item in farmer_notifications["items"] if not item["is_read"])
    marked = client.post(
        f"/api/v1/notifications/{one['id']}/read",
        headers=farmer["headers"],
    )
    assert marked.status_code == 200, marked.text
    assert marked.json()["is_read"] is True
    count_after_one = client.get(
        "/api/v1/notifications/unread-count", headers=farmer["headers"]
    )
    assert count_after_one.json()["unread_count"] == unread_before - 1

    marked_all = client.post(
        "/api/v1/notifications/read-all", headers=farmer["headers"]
    )
    assert marked_all.status_code == 200, marked_all.text
    assert marked_all.json()["unread_count"] == 0

    # ---- Step 8: dashboards and database consistency --------------------- #
    farmer_dashboard = client.get(
        "/api/v1/farmers/me/dashboard", headers=farmer["headers"]
    )
    assert farmer_dashboard.status_code == 200, farmer_dashboard.text
    farmer_summary = farmer_dashboard.json()["summary"]
    farmer_counts = farmer_summary["counts"]
    assert farmer_counts["listings"] == 1
    assert farmer_counts["available_stock_kg"] == 500.0
    assert farmer_counts["enquiries"] == 1
    assert farmer_counts["enquiries_by_status"]["accepted"] == 1
    assert farmer_counts["negotiations"] == 1
    assert farmer_counts["negotiations_by_status"]["agreed"] == 1
    assert farmer_counts["agreements"] == 1
    assert farmer_counts["agreements_by_status"]["completed"] == 1
    assert farmer_counts["active_agreements"] == 0
    assert farmer_counts["unread_notifications"] == 0
    assert any(
        item["id"] == agreement["id"]
        for item in farmer_summary["recent_agreements"]
    )

    buyer_dashboard = client.get(
        "/api/v1/buyers/me/dashboard", headers=buyer["headers"]
    )
    assert buyer_dashboard.status_code == 200, buyer_dashboard.text
    buyer_counts = buyer_dashboard.json()["counts"]
    assert buyer_counts["industries"] == 1
    assert buyer_counts["verified_industries"] == 1
    assert buyer_counts["requirements"] == 1
    assert buyer_counts["published_requirements"] == 1
    assert buyer_counts["enquiries_received"] == 1
    assert buyer_counts["enquiries_by_status"]["accepted"] == 1
    assert buyer_counts["negotiations"] == 1
    assert buyer_counts["agreements"] == 1
    assert buyer_counts["agreements_by_status"]["completed"] == 1
    assert buyer_counts["active_agreements"] == 0

    admin_dashboard = client.get(
        "/api/v1/admin/dashboard", headers=admin["headers"]
    )
    assert admin_dashboard.status_code == 200, admin_dashboard.text
    admin_counts = admin_dashboard.json()["counts"]

    db.expire_all()
    farmer_profile = (
        db.query(FarmerProfile)
        .filter(FarmerProfile.user_id == farmer["user"]["id"])
        .one()
    )
    assert db.query(ProduceListing).filter(
        ProduceListing.farmer_id == farmer_profile.id
    ).count() == 1
    assert db.query(IndustryEnquiry).filter(
        IndustryEnquiry.farmer_id == farmer_profile.id
    ).count() == 1
    assert db.query(EnquiryNegotiation).filter(
        EnquiryNegotiation.farmer_id == farmer_profile.id
    ).count() == 1
    assert db.query(ProcurementAgreement).filter(
        ProcurementAgreement.farmer_id == farmer_profile.id
    ).count() == 1

    assert admin_counts["enquiries"] == db.query(IndustryEnquiry).count()
    assert admin_counts["negotiations"] == db.query(EnquiryNegotiation).count()
    assert admin_counts["agreements"] == db.query(ProcurementAgreement).count()
    assert admin_counts["requirements"] == db.query(IndustryRequirement).count()

    def _group_counts(model, column):
        rows = (
            db.query(column, func.count(model.id))
            .group_by(column)
            .all()
        )
        return {_status(key): int(value) for key, value in rows}

    assert admin_counts["agreements_by_status"] == _group_counts(
        ProcurementAgreement, ProcurementAgreement.status
    )

    # API statuses and database statuses agree.
    db.expire_all()
    enquiry_row = db.query(IndustryEnquiry).filter(
        IndustryEnquiry.id == enquiry["id"]
    ).one()
    negotiation_row = db.query(EnquiryNegotiation).filter(
        EnquiryNegotiation.id == negotiation["id"]
    ).one()
    agreement_row = db.query(ProcurementAgreement).filter(
        ProcurementAgreement.id == agreement["id"]
    ).one()
    requirement_row = db.query(IndustryRequirement).filter(
        IndustryRequirement.id == requirement["id"]
    ).one()
    listing_row = db.query(ProduceListing).filter(
        ProduceListing.id == listing["id"]
    ).one()
    assert _status(enquiry_row.status) == "accepted"
    assert _status(negotiation_row.status) == "agreed"
    assert _status(agreement_row.status) == "completed"
    assert _status(requirement_row.status) == "published"
    assert _status(listing_row.status) == "published"


# --------------------------------------------------------------------------- #
# Verification, suspension and requirement guards
# --------------------------------------------------------------------------- #
def test_rejection_suspension_and_reinstatement_control_requirements(client, db):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    industry = _industry(client, buyer)

    rejected = _verify_industry(
        client, admin, buyer, industry=industry, approved=False
    )
    assert rejected["verification"] == "rejected"
    history = client.get(
        f"/api/v1/industries/{industry['id']}/verification-history",
        headers=buyer["headers"],
    )
    assert [item["action"] for item in history.json()["items"]] == [
        "submitted_for_review",
        "rejected",
    ]

    blocked_published = client.post(
        f"/api/v1/industries/{industry['id']}/requirements",
        json=_requirement_body(status="published"),
        headers=buyer["headers"],
    )
    assert blocked_published.status_code == 400
    assert "unapproved" in blocked_published.text.lower()

    draft = _create_requirement(client, buyer, industry["id"])
    blocked_publish = client.post(
        f"/api/v1/industries/requirements/{draft['id']}/publish",
        headers=buyer["headers"],
    )
    assert blocked_publish.status_code == 400
    assert "unapproved" in blocked_publish.text.lower()

    # Re-submission and approval are allowed after rejection.
    verified = _verify_industry(
        client, admin, buyer, industry=industry, approved=True
    )
    assert verified["verification"] == "verified"
    published = _publish_requirement(client, buyer, draft["id"])
    assert published["status"] == "published"

    suspended = client.post(
        f"/api/v1/industries/{industry['id']}/suspend",
        json={"reason": "TEST DATA compliance review."},
        headers=admin["headers"],
    )
    assert suspended.status_code == 200, suspended.text
    assert suspended.json()["verification"] == "suspended"

    mine = client.get(
        "/api/v1/industries/requirements/mine", headers=buyer["headers"]
    )
    assert mine.status_code == 200, mine.text
    paused = next(item for item in mine.json()["items"] if item["id"] == draft["id"])
    assert paused["status"] == "paused"

    blocked_resume = client.post(
        f"/api/v1/industries/requirements/{draft['id']}/resume",
        headers=buyer["headers"],
    )
    assert blocked_resume.status_code == 400
    assert "suspended" in blocked_resume.text.lower()

    blocked_create = client.post(
        f"/api/v1/industries/{industry['id']}/requirements",
        json=_requirement_body(status="published"),
        headers=buyer["headers"],
    )
    assert blocked_create.status_code == 400
    assert "suspended" in blocked_create.text.lower()

    # A suspended industry cannot receive a new enquiry.
    farmer = _farmer(client)
    listing = _publish_listing(client, farmer, _create_listing_draft(client, farmer))
    blocked_enquiry = _enquiry(client, farmer, listing, published)
    assert blocked_enquiry.status_code == 400, blocked_enquiry.text
    blocked_message = blocked_enquiry.json()["detail"]["message"].lower()
    assert "requirement" in blocked_message or "industry" in blocked_message

    reinstated = client.post(
        f"/api/v1/industries/{industry['id']}/reinstate",
        json={"reason": "TEST DATA suspension lifted; re-verification requested."},
        headers=admin["headers"],
    )
    assert reinstated.status_code == 200, reinstated.text
    assert reinstated.json()["verification"] == "pending"

    still_blocked = client.post(
        f"/api/v1/industries/requirements/{draft['id']}/resume",
        headers=buyer["headers"],
    )
    assert still_blocked.status_code == 400

    _verify_industry(client, admin, buyer, industry=industry, approved=True)
    resumed = client.post(
        f"/api/v1/industries/requirements/{draft['id']}/resume",
        headers=buyer["headers"],
    )
    assert resumed.status_code == 200, resumed.text
    assert resumed.json()["status"] == "published"


# --------------------------------------------------------------------------- #
# Lifecycle validation, expiry and images
# --------------------------------------------------------------------------- #
def test_requirement_and_listing_lifecycle_validation(client, db):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    farmer = _farmer(client)
    industry = _verify_industry(client, admin, buyer)

    # Invalid quantity range, unknown crop and non-ISO date.
    for payload in (
        _requirement_body(min_quantity_kg=500, max_quantity_kg=100),
        _requirement_body(crop_id="crop_unobtainium"),
        _requirement_body(valid_to="31-12-2026"),
        _requirement_body(offered_price_per_kg=-1),
    ):
        response = client.post(
            f"/api/v1/industries/{industry['id']}/requirements",
            json=payload,
            headers=buyer["headers"],
        )
        assert response.status_code in (400, 422), (payload, response.text)

    requirement = _create_requirement(client, buyer, industry["id"])
    published = _publish_requirement(client, buyer, requirement["id"])
    history = client.get(
        f"/api/v1/industries/requirements/{requirement['id']}/history",
        headers=buyer["headers"],
    )
    actions = [item["action"] for item in history.json()["items"]]
    assert actions == ["created", "published"]

    paused = client.post(
        f"/api/v1/industries/requirements/{requirement['id']}/pause",
        json={"reason": "TEST DATA pause."},
        headers=buyer["headers"],
    )
    assert paused.status_code == 200, paused.text
    assert paused.json()["status"] == "paused"

    resumed = client.post(
        f"/api/v1/industries/requirements/{requirement['id']}/resume",
        headers=buyer["headers"],
    )
    assert resumed.status_code == 200, resumed.text
    assert resumed.json()["status"] == "published"

    closed = client.post(
        f"/api/v1/industries/requirements/{requirement['id']}/close",
        json={"reason": "TEST DATA close."},
        headers=buyer["headers"],
    )
    assert closed.status_code == 200, closed.text
    assert closed.json()["status"] == "closed"
    repeated_close = client.post(
        f"/api/v1/industries/requirements/{requirement['id']}/close",
        headers=buyer["headers"],
    )
    assert repeated_close.status_code == 400

    expired = _create_requirement(client, buyer, industry["id"])
    _publish_requirement(client, buyer, expired["id"])
    db.expire_all()
    row = db.query(IndustryRequirement).filter(
        IndustryRequirement.id == expired["id"]
    ).one()
    row.valid_to = date.today() - timedelta(days=1)
    db.commit()
    mine = client.get(
        "/api/v1/industries/requirements/mine", headers=buyer["headers"]
    ).json()["items"]
    expired_row = next(item for item in mine if item["id"] == expired["id"])
    assert expired_row["status"] == "expired"
    blocked_resume = client.post(
        f"/api/v1/industries/requirements/{expired['id']}/resume",
        headers=buyer["headers"],
    )
    assert blocked_resume.status_code == 400

    # Listing: draft, edit, image add/remove, publish, withdraw.
    draft = _create_listing_draft(client, farmer)
    edited = client.patch(
        f"/api/v1/listings/mine/{draft['id']}",
        json={
            "quantity": 2,
            "unit": "quintal",
            "price_original": 2500,
            "price_unit": "INR_per_quintal",
            "version": draft["version"],
        },
        headers=farmer["headers"],
    )
    assert edited.status_code == 200, edited.text
    assert edited.json()["quantity_kg"] == 200
    assert edited.json()["asking_price_per_kg"] == 25

    image = client.post(
        f"/api/v1/listings/mine/{draft['id']}/images",
        files={"file": ("test-data.png", _tiny_png(), "image/png")},
        headers=farmer["headers"],
    )
    assert image.status_code == 200, image.text
    invalid_image = client.post(
        f"/api/v1/listings/mine/{draft['id']}/images",
        files={"file": ("test-data.txt", b"not an image", "text/plain")},
        headers=farmer["headers"],
    )
    assert invalid_image.status_code == 400
    removed = client.delete(
        f"/api/v1/listings/mine/{draft['id']}/images/0",
        headers=farmer["headers"],
    )
    assert removed.status_code == 200, removed.text

    current = client.get(
        f"/api/v1/listings/mine/{draft['id']}", headers=farmer["headers"]
    ).json()
    published_listing = _publish_listing(client, farmer, current)
    assert published_listing["status"] == "published"

    history = client.get(
        f"/api/v1/listings/mine/{draft['id']}/history", headers=farmer["headers"]
    )
    actions = [item["action"] for item in history.json()["events"]]
    assert actions[:2] == ["created", "updated"]
    assert "published" in actions

    withdrawn = client.post(
        f"/api/v1/listings/mine/{draft['id']}/withdraw",
        json={"version": published_listing["version"], "reason": "TEST DATA withdrawal."},
        headers=farmer["headers"],
    )
    assert withdrawn.status_code == 200, withdrawn.text
    assert withdrawn.json()["status"] == "withdrawn"

    another_draft = _create_listing_draft(client, farmer)
    cannot_withdraw = client.post(
        f"/api/v1/listings/mine/{another_draft['id']}/withdraw",
        headers=farmer["headers"],
    )
    assert cannot_withdraw.status_code == 400

    expiring = _publish_listing(
        client, farmer, _create_listing_draft(client, farmer)
    )
    db.expire_all()
    expiring_row = db.query(ProduceListing).filter(
        ProduceListing.id == expiring["id"]
    ).one()
    expiring_row.available_until = date.today() - timedelta(days=1)
    db.commit()
    detail = client.get(
        f"/api/v1/listings/mine/{expiring['id']}", headers=farmer["headers"]
    )
    assert detail.status_code == 200, detail.text
    assert detail.json()["status"] == "expired"
    public = client.get("/api/v1/listings/public", params={"page_size": 100})
    assert public.status_code == 200, public.text
    assert expiring["id"] not in {item["id"] for item in public.json()["items"]}


# --------------------------------------------------------------------------- #
# Matching factors
# --------------------------------------------------------------------------- #
def test_matching_factors_and_missing_coordinates(client, db):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    farmer = _farmer(client)
    industry = _verify_industry(client, admin, buyer)
    requirement = _publish_requirement(
        client, buyer, _create_requirement(client, buyer, industry["id"])["id"]
    )
    listing = _publish_listing(client, farmer, _create_listing_draft(client, farmer))

    forward = client.post(
        f"/api/v1/industries/match/listing/{listing['listing_code']}",
        headers=farmer["headers"],
    )
    assert forward.status_code == 200, forward.text
    item = next(
        entry
        for entry in forward.json()
        if entry["requirement_id"] == requirement["id"]
    )
    assert item["eligible"] is True
    assert item["quality_certified"] is False
    assert item["price_type"] == "indicative"

    # Coordinates present: a real distance is calculated.
    with_coords = client.post(
        "/api/v1/industries/match",
        json={
            "crop_id": "crop_tomato",
            "variety": "Hybrid",
            "grade": "A",
            "freshness_score": 85,
            "defects_pct": 5,
            "quantity_kg": 500,
            "asking_price_per_kg": 25,
            "state": "Karnataka",
            "district": "Kolar",
            "latitude": 13.0,
            "longitude": 78.0,
        },
        headers=farmer["headers"],
    )
    assert with_coords.status_code == 200, with_coords.text
    located = next(
        entry
        for entry in with_coords.json()
        if entry["requirement_id"] == requirement["id"]
    )
    assert located["distance_km"] is not None
    assert located["distance_km"] >= 0
    assert "distance" not in located["missing_information"]

    # Coordinates absent: distance stays unknown, never fabricated.
    without_coords = client.post(
        "/api/v1/industries/match",
        json={
            "crop_id": "crop_tomato",
            "variety": "Hybrid",
            "grade": "A",
            "freshness_score": 85,
            "defects_pct": 5,
            "quantity_kg": 500,
            "asking_price_per_kg": 25,
            "state": "Karnataka",
            "district": "Kolar",
        },
        headers=farmer["headers"],
    )
    assert without_coords.status_code == 200, without_coords.text
    unlocated = next(
        entry
        for entry in without_coords.json()
        if entry["requirement_id"] == requirement["id"]
    )
    assert unlocated["distance_km"] is None
    assert "distance" in unlocated["missing_information"]

    # Incompatible commodity is not returned.
    incompatible = client.post(
        "/api/v1/industries/match",
        json={
            "crop_id": "crop_onion",
            "variety": "Red",
            "quantity_kg": 500,
            "asking_price_per_kg": 25,
            "state": "Karnataka",
            "district": "Kolar",
            "latitude": 13.0,
            "longitude": 78.0,
        },
        headers=farmer["headers"],
    )
    assert incompatible.status_code == 200, incompatible.text
    assert all(
        entry["requirement_id"] != requirement["id"]
        for entry in incompatible.json()
    )

    # A withdrawn listing is no longer an eligible reverse match.
    client.post(
        f"/api/v1/listings/mine/{listing['id']}/withdraw",
        json={"version": listing["version"]},
        headers=farmer["headers"],
    )
    reverse = client.get(
        f"/api/v1/industries/requirements/{requirement['id']}/matches",
        params={"page_size": 100},
        headers=buyer["headers"],
    )
    assert reverse.status_code == 200, reverse.text
    assert listing["listing_code"] not in {
        entry["listing_code"] for entry in reverse.json()["items"]
    }


# --------------------------------------------------------------------------- #
# Transition guards and partial-failure safety
# --------------------------------------------------------------------------- #
def test_transition_guards_do_not_create_partial_records(client, db):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    farmer = _farmer(client)
    industry = _verify_industry(client, admin, buyer)
    requirement = _publish_requirement(
        client, buyer, _create_requirement(client, buyer, industry["id"])["id"]
    )
    listing = _publish_listing(client, farmer, _create_listing_draft(client, farmer))

    enquiry_response = _enquiry(client, farmer, listing, requirement)
    assert enquiry_response.status_code == 201, enquiry_response.text
    enquiry = enquiry_response.json()

    # Negotiation cannot start before the enquiry is accepted.
    before_accept = client.post(
        "/api/v1/negotiations",
        json={"enquiry_id": enquiry["id"], "initial_proposal": _proposal()},
        headers=farmer["headers"],
    )
    assert before_accept.status_code == 400
    assert "accepted enquiry" in before_accept.json()["detail"]["message"]

    withdrawn = client.post(
        f"/api/v1/enquiries/{enquiry['id']}/withdraw",
        json={"reason": "TEST DATA withdrawal."},
        headers=farmer["headers"],
    )
    assert withdrawn.status_code == 200, withdrawn.text
    assert withdrawn.json()["status"] == "withdrawn"

    for action, payload, headers in (
        ("accept", {"message": "TEST DATA"}, buyer["headers"]),
        ("reject", {"reason": "TEST DATA"}, buyer["headers"]),
        ("request-information", {"reason": "TEST DATA"}, buyer["headers"]),
        ("information", {"message": "TEST DATA"}, farmer["headers"]),
    ):
        response = client.post(
            f"/api/v1/enquiries/{enquiry['id']}/{action}",
            json=payload,
            headers=headers,
        )
        assert response.status_code == 400, (action, response.text)

    # Invalid enquiry attempts leave no negotiation or agreement rows.
    db.expire_all()
    assert db.query(EnquiryNegotiation).filter(
        EnquiryNegotiation.enquiry_id == enquiry["id"]
    ).count() == 0
    assert db.query(ProcurementAgreement).filter(
        ProcurementAgreement.enquiry_id == enquiry["id"]
    ).count() == 0

    # Build a fresh, accepted enquiry for negotiation guards.
    accepted = _accepted_enquiry(client, buyer, farmer, listing, requirement)
    negotiation = client.post(
        "/api/v1/negotiations",
        json={
            "enquiry_id": accepted["id"],
            "message": "TEST DATA negotiation.",
            "initial_proposal": _proposal(),
        },
        headers=farmer["headers"],
    ).json()
    first = negotiation["latest_proposal"]

    own_accept = client.post(
        f"/api/v1/negotiations/{negotiation['id']}/proposals/{first['id']}/accept",
        json={},
        headers=farmer["headers"],
    )
    assert own_accept.status_code == 400
    assert "own proposal" in own_accept.json()["detail"]["message"]

    for bad in (
        _proposal(unit="litre"),
        _proposal(price_per_unit=25.999),
        _proposal(quantity=600),
        _proposal(quantity=50),
        _proposal(collection_or_delivery_date="2020-01-01"),
    ):
        response = client.post(
            f"/api/v1/negotiations/{negotiation['id']}/proposals",
            json=bad,
            headers=farmer["headers"],
        )
        assert response.status_code == 400, (bad, response.text)

    detail = client.get(
        f"/api/v1/negotiations/{negotiation['id']}",
        headers=farmer["headers"],
    )
    assert detail.json()["proposal_count"] == 1
    assert detail.json()["latest_proposal"]["status"] == "pending"

    stale = negotiation["version"]
    counter = client.post(
        f"/api/v1/negotiations/{negotiation['id']}/proposals",
        json={
            **_proposal(price_per_unit=28),
            "parent_proposal_id": first["id"],
        },
        headers=buyer["headers"],
    )
    assert counter.status_code == 200, counter.text
    current = counter.json()

    conflict = client.post(
        f"/api/v1/negotiations/{current['id']}/proposals/"
        f"{current['latest_proposal']['id']}/accept",
        json={"expected_version": stale},
        headers=farmer["headers"],
    )
    assert conflict.status_code == 409, conflict.text

    agreed = client.post(
        f"/api/v1/negotiations/{current['id']}/proposals/"
        f"{current['latest_proposal']['id']}/accept",
        json={"expected_version": current["version"]},
        headers=farmer["headers"],
    )
    assert agreed.status_code == 200, agreed.text
    agreed = agreed.json()

    cancel = client.post(
        f"/api/v1/negotiations/{agreed['id']}/cancel",
        json={"reason": "TEST DATA no longer needed."},
        headers=buyer["headers"],
    )
    assert cancel.status_code == 400

    agreement = client.post(
        "/api/v1/agreements",
        json={"negotiation_id": agreed["id"], "note": "TEST DATA agreement."},
        headers=farmer["headers"],
    )
    assert agreement.status_code == 201, agreement.text
    agreement = agreement.json()

    invalid_transition = client.patch(
        f"/api/v1/agreements/{agreement['id']}/status",
        json={"status": "completed", "message": "TEST DATA skip states."},
        headers=farmer["headers"],
    )
    assert invalid_transition.status_code == 400

    db.expire_all()
    assert db.query(ProcurementAgreement).filter(
        ProcurementAgreement.negotiation_id == agreed["id"]
    ).count() == 1
