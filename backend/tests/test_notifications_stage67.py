"""Stage 6.7 — notifications and role dashboards.

Business events are produced through the normal Stage 6.4–6.6 endpoints. Only
pagination/visibility/rollback probes insert rows directly, because those cases
are about transport and transaction semantics rather than business workflow.
"""
from __future__ import annotations

import uuid
from datetime import date, timedelta

import pytest

from backend.app.database.domain.enums import (
    DataOrigin,
    IndustryCategory,
    NotificationSeverity,
    UserRole,
    VerificationStatus,
)
from backend.app.database.domain.identity import (
    BuyerProfile,
    FarmerCrop,
    FarmerProfile,
    Industry,
)
from backend.app.database.domain.platform import Notification
from backend.app.services.notifications_service import NotificationService


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def _farmer(client, full_name="Stage 6.7 Farmer"):
    email = f"farmer67_{uuid.uuid4().hex[:8]}@example.com"
    response = client.post(
        "/api/v1/auth/register/farmer",
        json={
            "email": email,
            "password": "FarmerPass1",
            "full_name": full_name,
            "phone": None,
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
    name = industry_name or f"Stage67 Unit {uuid.uuid4().hex[:6]}"
    email = f"buyer67_{uuid.uuid4().hex[:8]}@example.com"
    response = client.post(
        "/api/v1/auth/register/buyer",
        json={
            "email": email,
            "password": "BuyerPass1",
            "full_name": "Stage 6.7 Buyer",
            "phone": None,
            "organization_name": f"Stage 6.7 Org {uuid.uuid4().hex[:6]}",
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
    from backend.app.database.domain.identity import User

    user = User(
        email=f"admin67_{uuid.uuid4().hex[:8]}@example.com",
        password_hash=hash_password("AdminPass1"),
        role=UserRole.ADMIN,
        full_name="Stage 6.7 Admin",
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
    return {
        "user": {"id": user.id, "email": user.email},
        "headers": {"Authorization": f"Bearer {login.json()['access_token']}"},
    }


def _my_industry(client, buyer):
    response = client.get(
        "/api/v1/industries/mine/list", headers=buyer["headers"]
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["items"]
    return body["items"][0]


def _verified_industry(client, admin, buyer):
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
            "evidence_reference": "TEST-EVIDENCE-67",
            "notes": "Stage 6.7 verification evidence.",
        },
        headers=admin["headers"],
    )
    assert verify.status_code == 200, verify.text
    return verify.json()


def _requirement(client, buyer, industry_id):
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
            "processing_purpose": "Puree",
            "status": "published",
            "title": "Stage 6.7 tomato requirement",
        },
        headers=buyer["headers"],
    )
    assert response.status_code == 201, response.text
    return response.json()


def _listing(client, farmer):
    response = client.post(
        "/api/v1/listings",
        json={
            "crop_id": "crop_tomato",
            "variety": "Hybrid",
            "quantity": 500,
            "unit": "kg",
            "grade": "A",
            "freshness": "Fresh",
            "expected_price": 25,
            "state": "Karnataka",
            "district": "Kolar",
            "title": "Stage 6.7 tomato listing",
        },
        headers=farmer["headers"],
    )
    assert response.status_code == 201, response.text
    return response.json()


def _opportunity(client, db):
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    industry = _verified_industry(client, admin, buyer)
    requirement = _requirement(client, buyer, industry["id"])
    farmer = _farmer(client)
    listing = _listing(client, farmer)
    return {
        "buyer": buyer,
        "admin": admin,
        "industry": industry,
        "requirement": requirement,
        "farmer": farmer,
        "listing": listing,
    }


def _enquiry(client, ctx):
    response = client.post(
        "/api/v1/enquiries",
        json={
            "listing_code": ctx["listing"]["listing_code"],
            "requirement_id": ctx["requirement"]["id"],
            "message": "Interested in this requirement.",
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
    return response.json()


def _proposal(price=25, delivery_days=3):
    return {
        "quantity": 500,
        "unit": "kg",
        "price_per_unit": price,
        "currency": "INR",
        "collection_or_delivery_date": (
            date.today() + timedelta(days=delivery_days)
        ).isoformat(),
        "location": "Kolar collection point",
        "terms": "Farmer-gate loading; quality as listed.",
    }


def _negotiate(client, ctx, delivery_days=3):
    enquiry = _accepted_enquiry(client, ctx)
    response = client.post(
        "/api/v1/negotiations",
        json={
            "enquiry_id": enquiry["id"],
            "message": "Let us discuss quantity and price.",
            "initial_proposal": _proposal(delivery_days=delivery_days),
        },
        headers=ctx["farmer"]["headers"],
    )
    assert response.status_code == 201, response.text
    return enquiry, response.json()


def _agreed(client, ctx, delivery_days=3):
    enquiry, negotiation = _negotiate(client, ctx, delivery_days=delivery_days)
    counter = client.post(
        f"/api/v1/negotiations/{negotiation['id']}/proposals",
        json={
            **_proposal(price=28, delivery_days=delivery_days),
            "parent_proposal_id": negotiation["latest_proposal"]["id"],
        },
        headers=ctx["buyer"]["headers"],
    )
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


def _create_agreement(client, ctx, negotiation):
    response = client.post(
        "/api/v1/agreements",
        json={"negotiation_id": negotiation["id"], "note": "Stage 6.7 agreement."},
        headers=ctx["farmer"]["headers"],
    )
    assert response.status_code == 201, response.text
    return response.json()


def _set_agreement_status(client, ctx, agreement, status, actor="farmer"):
    response = client.patch(
        f"/api/v1/agreements/{agreement['id']}/status",
        json={"status": status, "message": f"Moved to {status}."},
        headers=ctx[actor]["headers"],
    )
    assert response.status_code == 200, response.text
    return response.json()


def _notifications(client, headers, **params):
    query = {"page_size": 100, **params}
    response = client.get(
        "/api/v1/notifications", params=query, headers=headers
    )
    assert response.status_code == 200, response.text
    return response.json()


def _events(client, headers, event_type, entity_id=None):
    items = _notifications(client, headers)["items"]
    return [
        item
        for item in items
        if item["event_type"] == event_type
        and (entity_id is None or item["entity_id"] == str(entity_id))
    ]


# --------------------------------------------------------------------------- #
# Event creation, self-exclusion and deduplication
# --------------------------------------------------------------------------- #
def test_enquiry_notifies_industry_but_not_the_actor(client, db):
    ctx = _opportunity(client, db)
    enquiry = _enquiry(client, ctx)

    received = _events(client, ctx["buyer"]["headers"], "enquiry_received", enquiry["id"])
    assert len(received) == 1
    item = received[0]
    assert item["entity_type"] == "industry_enquiry"
    assert item["link"] == "/industry-connect?tab=enquiries"
    assert "Stage 6.7 Farmer" in item["title"]
    assert item["is_read"] is False
    assert item["read_at"] is None

    farmer_events = _notifications(client, ctx["farmer"]["headers"])["items"]
    assert not [e for e in farmer_events if e["event_type"] == "enquiry_received"]


def test_repeated_enquiry_submission_does_not_duplicate_notification(client, db):
    ctx = _opportunity(client, db)
    enquiry = _enquiry(client, ctx)
    replay = client.post(
        "/api/v1/enquiries",
        json={
            "listing_code": ctx["listing"]["listing_code"],
            "requirement_id": ctx["requirement"]["id"],
            "message": "Interested in this requirement.",
        },
        headers=ctx["farmer"]["headers"],
    )
    assert replay.status_code == 200, replay.text
    assert len(
        _events(
            client, ctx["buyer"]["headers"], "enquiry_received", enquiry["id"]
        )
    ) == 1


def test_information_response_and_acceptance_notifications(client, db):
    ctx = _opportunity(client, db)
    enquiry = _enquiry(client, ctx)

    requested = client.post(
        f"/api/v1/enquiries/{enquiry['id']}/request-information",
        json={"reason": "Please share the harvest date."},
        headers=ctx["buyer"]["headers"],
    )
    assert requested.status_code == 200, requested.text
    farmer_items = _events(
        client, ctx["farmer"]["headers"], "enquiry_information_requested", enquiry["id"]
    )
    assert len(farmer_items) == 1
    assert "harvest date" in farmer_items[0]["message"]
    assert "Stage67 Unit" in farmer_items[0]["message"]

    provided = client.post(
        f"/api/v1/enquiries/{enquiry['id']}/information",
        json={"message": "Harvested yesterday morning."},
        headers=ctx["farmer"]["headers"],
    )
    assert provided.status_code == 200, provided.text
    assert len(
        _events(
            client,
            ctx["buyer"]["headers"],
            "enquiry_information_provided",
            enquiry["id"],
        )
    ) == 1

    responded = client.post(
        f"/api/v1/enquiries/{enquiry['id']}/respond",
        json={"message": "Thank you; reviewing the lot."},
        headers=ctx["buyer"]["headers"],
    )
    assert responded.status_code == 200, responded.text
    assert len(
        _events(
            client, ctx["farmer"]["headers"], "enquiry_responded", enquiry["id"]
        )
    ) == 1

    accepted = client.post(
        f"/api/v1/enquiries/{enquiry['id']}/accept",
        json={"message": "Accepted for negotiation."},
        headers=ctx["buyer"]["headers"],
    )
    assert accepted.status_code == 200, accepted.text
    accepted_items = _events(
        client, ctx["farmer"]["headers"], "enquiry_accepted", enquiry["id"]
    )
    assert len(accepted_items) == 1
    assert "not a purchase" in accepted_items[0]["message"]


# --------------------------------------------------------------------------- #
# Proposal, agreement and approaching-date notifications
# --------------------------------------------------------------------------- #
def test_proposal_and_agreement_lifecycle_notifications(client, db):
    ctx = _opportunity(client, db)
    enquiry, negotiation = _negotiate(client, ctx)

    submitted = _events(
        client, ctx["buyer"]["headers"], "proposal_submitted",
        negotiation["latest_proposal"]["id"],
    )
    assert len(submitted) == 1
    assert submitted[0]["link"] == "/negotiations"

    counter = client.post(
        f"/api/v1/negotiations/{negotiation['id']}/proposals",
        json={
            **_proposal(price=28),
            "parent_proposal_id": negotiation["latest_proposal"]["id"],
        },
        headers=ctx["buyer"]["headers"],
    )
    assert counter.status_code == 200, counter.text
    negotiation = counter.json()

    countered = _events(
        client, ctx["farmer"]["headers"], "proposal_countered",
        negotiation["latest_proposal"]["id"],
    )
    assert len(countered) == 1
    assert "INR 28" in countered[0]["message"]

    accepted = client.post(
        f"/api/v1/negotiations/{negotiation['id']}/proposals/"
        f"{negotiation['latest_proposal']['id']}/accept",
        json={"message": "Accepted."},
        headers=ctx["farmer"]["headers"],
    )
    assert accepted.status_code == 200, accepted.text
    assert len(
        _events(
            client,
            ctx["buyer"]["headers"],
            "proposal_accepted",
            negotiation["latest_proposal"]["id"],
        )
    ) == 1

    agreement = _create_agreement(client, ctx, accepted.json())
    assert _events(
        client, ctx["buyer"]["headers"], "agreement_confirmed", agreement["id"]
    ) == []

    confirmed = _set_agreement_status(client, ctx, agreement, "confirmed", "farmer")
    confirmed_events = _events(
        client, ctx["buyer"]["headers"], "agreement_confirmed", agreement["id"]
    )
    assert len(confirmed_events) == 1
    assert confirmed_events[0]["link"] == "/negotiations?tab=agreements"
    assert "not confirmed" in confirmed_events[0]["message"]

    _set_agreement_status(client, ctx, confirmed, "in_progress", "buyer")
    changed = _events(
        client, ctx["farmer"]["headers"], "agreement_status_changed", agreement["id"]
    )
    assert len(changed) == 1
    assert "In progress" in changed[0]["title"]


def test_approaching_delivery_date_reminder_is_idempotent(client, db):
    ctx = _opportunity(client, db)
    _, negotiation = _agreed(client, ctx, delivery_days=2)
    agreement = _create_agreement(client, ctx, negotiation)
    _set_agreement_status(client, ctx, agreement, "confirmed", "farmer")

    first = _events(
        client,
        ctx["farmer"]["headers"],
        "agreement_date_approaching",
        agreement["id"],
    )
    assert len(first) == 1
    assert first[0]["is_read"] is False
    assert agreement["collection_or_delivery_date"] in first[0]["message"]

    second = _events(
        client,
        ctx["farmer"]["headers"],
        "agreement_date_approaching",
        agreement["id"],
    )
    assert len(second) == 1
    assert second[0]["id"] == first[0]["id"]

    buyer_items = _events(
        client,
        ctx["buyer"]["headers"],
        "agreement_date_approaching",
        agreement["id"],
    )
    assert len(buyer_items) == 1


# --------------------------------------------------------------------------- #
# Read state, recipient isolation and pagination
# --------------------------------------------------------------------------- #
def test_unread_count_mark_one_and_mark_all(client, db, farmer_account):
    farmer_id = farmer_account["user"]["id"]
    for index in range(25):
        db.add(
            Notification(
                user_id=farmer_id,
                type="system",
                severity=NotificationSeverity.INFO,
                title=f"Pagination probe {index}",
                message="Synthetic pagination row.",
                event_type="probe",
                idempotency_key=f"probe:{farmer_id}:{index}",
            )
        )
    db.commit()

    unread = client.get(
        "/api/v1/notifications/unread-count", headers=farmer_account["headers"]
    )
    assert unread.status_code == 200
    assert unread.json()["unread_count"] == 25

    first = _notifications(
        client, farmer_account["headers"], page=1, page_size=10
    )
    assert first["total"] == 25
    assert first["page"] == 1
    assert first["page_size"] == 10
    assert first["unread_count"] == 25
    assert len(first["items"]) == 10

    third = _notifications(
        client, farmer_account["headers"], page=3, page_size=10
    )
    assert len(third["items"]) == 5

    target = first["items"][0]["id"]
    marked = client.post(
        f"/api/v1/notifications/{target}/read", headers=farmer_account["headers"]
    )
    assert marked.status_code == 200, marked.text
    assert marked.json()["is_read"] is True
    assert marked.json()["read_at"] is not None

    marked_again = client.post(
        f"/api/v1/notifications/{target}/read", headers=farmer_account["headers"]
    )
    assert marked_again.status_code == 200
    assert marked_again.json()["read_at"] == marked.json()["read_at"]

    all_read = client.post(
        "/api/v1/notifications/read-all", headers=farmer_account["headers"]
    )
    assert all_read.status_code == 200, all_read.text
    assert all_read.json() == {"marked_read": 24, "unread_count": 0}

    unread_only = _notifications(
        client, farmer_account["headers"], unread_only=True
    )
    assert unread_only["total"] == 0
    assert unread_only["items"] == []


def test_notifications_are_recipient_scoped(client, db, farmer_account, buyer_account):
    farmer_id = farmer_account["user"]["id"]
    row = Notification(
        user_id=farmer_id,
        type="system",
        severity=NotificationSeverity.INFO,
        title="Private probe",
        is_read=False,
        event_type="probe",
        idempotency_key=f"private:{farmer_id}",
    )
    db.add(row)
    db.commit()
    db.refresh(row)

    buyer_items = _notifications(client, buyer_account["headers"])["items"]
    assert not [item for item in buyer_items if item["id"] == row.id]

    denied = client.post(
        f"/api/v1/notifications/{row.id}/read", headers=buyer_account["headers"]
    )
    assert denied.status_code == 404
    assert denied.json()["detail"]["code"] == "not_found"


# --------------------------------------------------------------------------- #
# Industry registration and verification events
# --------------------------------------------------------------------------- #
def test_industry_registration_and_verification_notifications(client, db):
    admin = _admin(client, db)
    peer_admin = _admin(client, db)
    buyer = _buyer(client, db)
    industry = _my_industry(client, buyer)

    pending = _events(
        client, admin["headers"], "industry_review_pending", industry["id"]
    )
    assert len(pending) == 1
    assert "awaiting" in pending[0]["message"]
    assert pending[0]["link"] == "/admin/buyers"
    assert len(
        _events(
            client, peer_admin["headers"], "industry_review_pending", industry["id"]
        )
    ) == 1

    review = client.post(
        f"/api/v1/industries/{industry['id']}/submit-review",
        headers=buyer["headers"],
    )
    assert review.status_code == 200, review.text
    assert len(
        _events(
            client, admin["headers"], "industry_review_pending", industry["id"]
        )
    ) == 2

    verify = client.post(
        f"/api/v1/industries/{industry['id']}/verify?approved=true",
        json={
            "reason": "Registry checked.",
            "evidence_reference": "TEST-EVIDENCE-67",
        },
        headers=admin["headers"],
    )
    assert verify.status_code == 200, verify.text

    owner_events = _events(
        client,
        buyer["headers"],
        "industry_verification_decision",
        industry["id"],
    )
    assert len(owner_events) == 1
    assert "verified" in owner_events[0]["message"]

    # The acting administrator is never notified about their own decision.
    assert not [
        item
        for item in _notifications(client, admin["headers"])["items"]
        if item["event_type"] in {
            "industry_verification_decision",
            "industry_verification_decision_admin",
        }
        and item["entity_id"] == str(industry["id"])
    ]
    peer_events = _events(
        client,
        peer_admin["headers"],
        "industry_verification_decision_admin",
        industry["id"],
    )
    assert len(peer_events) == 1


# --------------------------------------------------------------------------- #
# Dashboards
# --------------------------------------------------------------------------- #
def test_dashboards_enforce_role_permissions(client, db):
    farmer = _farmer(client)
    buyer = _buyer(client, db)
    admin = _admin(client, db)

    assert client.get(
        "/api/v1/farmers/me/dashboard", headers=farmer["headers"]
    ).status_code == 200
    assert client.get(
        "/api/v1/buyers/me/dashboard", headers=buyer["headers"]
    ).status_code == 200
    assert client.get(
        "/api/v1/admin/dashboard", headers=admin["headers"]
    ).status_code == 200

    forbidden = [
        ("/api/v1/buyers/me/dashboard", farmer["headers"]),
        ("/api/v1/admin/dashboard", farmer["headers"]),
        ("/api/v1/farmers/me/dashboard", buyer["headers"]),
        ("/api/v1/admin/dashboard", buyer["headers"]),
        ("/api/v1/farmers/me/dashboard", admin["headers"]),
        ("/api/v1/buyers/me/dashboard", admin["headers"]),
    ]
    for path, headers in forbidden:
        response = client.get(path, headers=headers)
        assert response.status_code == 403, (path, response.text)


def test_fresh_dashboards_have_explicit_empty_states(client, db):
    farmer = _farmer(client)
    buyer = _buyer(client, db)

    farmer_body = client.get(
        "/api/v1/farmers/me/dashboard", headers=farmer["headers"]
    ).json()
    # Existing Stage 6.3 dashboard fields remain intact.
    assert farmer_body["profile"] is not None
    assert farmer_body["listings"] == []
    summary = farmer_body["summary"]
    assert summary["has_profile"] is True
    assert summary["counts"]["enquiries"] == 0
    assert summary["counts"]["negotiations"] == 0
    assert summary["counts"]["agreements"] == 0
    assert summary["recent_enquiries"] == []
    assert summary["upcoming_agreements"] == []

    buyer_body = client.get(
        "/api/v1/buyers/me/dashboard", headers=buyer["headers"]
    ).json()
    assert buyer_body["has_profile"] is True
    assert buyer_body["counts"]["enquiries_received"] == 0
    assert buyer_body["counts"]["agreements"] == 0
    assert buyer_body["recent_agreements"] == []
    # Real registration always creates exactly one real industry.
    assert buyer_body["counts"]["industries"] == 1
    assert buyer_body["counts"]["demonstration_industries"] == 0


def test_dashboard_metrics_follow_real_records(client, db):
    ctx = _opportunity(client, db)
    _, negotiation = _agreed(client, ctx)
    agreement = _create_agreement(client, ctx, negotiation)
    _set_agreement_status(client, ctx, agreement, "confirmed", "farmer")

    farmer_body = client.get(
        "/api/v1/farmers/me/dashboard", headers=ctx["farmer"]["headers"]
    ).json()
    counts = farmer_body["summary"]["counts"]
    assert counts["enquiries"] == 1
    assert counts["enquiries_by_status"] == {"accepted": 1}
    assert counts["negotiations"] == 1
    assert counts["active_negotiations"] == 0
    assert counts["agreements"] == 1
    assert counts["agreements_by_status"] == {"confirmed": 1}
    assert counts["active_agreements"] == 1
    assert counts["upcoming_dates"] == 1
    assert counts["unread_notifications"] >= 1
    assert farmer_body["summary"]["recent_enquiries"][0]["link"] == (
        "/industry-connect?tab=enquiries"
    )
    assert farmer_body["summary"]["recent_negotiations"][0]["link"] == (
        "/negotiations"
    )
    assert farmer_body["summary"]["recent_agreements"][0]["link"] == (
        "/negotiations?tab=agreements"
    )
    assert (
        farmer_body["summary"]["upcoming_agreements"][0]["agreement_code"]
        == agreement["agreement_code"]
    )

    buyer_body = client.get(
        "/api/v1/buyers/me/dashboard", headers=ctx["buyer"]["headers"]
    ).json()
    buyer_counts = buyer_body["counts"]
    assert buyer_counts["enquiries_received"] == 1
    assert buyer_counts["enquiries_by_status"] == {"accepted": 1}
    assert buyer_counts["negotiations"] == 1
    assert buyer_counts["agreements"] == 1
    assert buyer_counts["active_agreement_value_inr"] == agreement["total_value"]
    assert buyer_counts["upcoming_dates"] == 1

    admin_body = client.get(
        "/api/v1/admin/dashboard", headers=ctx["admin"]["headers"]
    ).json()
    admin_counts = admin_body["counts"]
    assert admin_counts["enquiries"] >= 1
    assert admin_counts["negotiations"] >= 1
    assert admin_counts["agreements"] >= 1
    assert admin_counts["farmers"] >= 1
    assert admin_counts["buyers"] >= 1
    assert admin_counts["admins"] >= 1
    assert admin_body["recent_activity"]


def test_admin_dashboard_labels_and_excludes_demonstration_industries(client, db):
    admin = _admin(client, db)
    buyer = _buyer(client, db)
    profile = db.query(BuyerProfile).filter(BuyerProfile.id == buyer["profile_id"]).first()

    before = client.get(
        "/api/v1/admin/dashboard", headers=admin["headers"]
    ).json()["counts"]

    demo = Industry(
        buyer_id=profile.id,
        industry_name="[DEMO] Stage 6.7 Sample Unit",
        category=IndustryCategory.VEGETABLE_PROCESSING,
        state="Karnataka",
        district="Kolar",
        data_origin=DataOrigin.DEMONSTRATION,
        verification=VerificationStatus.PENDING,
    )
    db.add(demo)
    db.commit()

    after_body = client.get(
        "/api/v1/admin/dashboard", headers=admin["headers"]
    ).json()
    after = after_body["counts"]
    assert after["demonstration_industries"] == before["demonstration_industries"] + 1
    assert after["industries"] == before["industries"]
    assert after["industries_pending_review"] == before["industries_pending_review"]
    assert all(
        item["industry_name"] != demo.industry_name
        for item in after_body["pending_industries"]
    )
    assert after_body["demonstration_notice"]


# --------------------------------------------------------------------------- #
# Transaction safety
# --------------------------------------------------------------------------- #
def test_uncommitted_notification_is_not_visible_to_another_session(
    db, session_factory, farmer_account
):
    from sqlalchemy import func

    farmer_id = farmer_account["user"]["id"]
    row = Notification(
        user_id=farmer_id,
        type="system",
        severity=NotificationSeverity.INFO,
        title="Uncommitted probe",
        event_type="probe",
        idempotency_key=f"visibility:{farmer_id}",
    )
    db.add(row)
    db.flush()

    reader = session_factory()
    try:
        visible = (
            reader.query(func.count(Notification.id))
            .filter(Notification.idempotency_key == f"visibility:{farmer_id}")
            .scalar()
        )
        assert visible == 0
    finally:
        reader.close()

    db.commit()
    reader = session_factory()
    try:
        committed = (
            reader.query(func.count(Notification.id))
            .filter(Notification.idempotency_key == f"visibility:{farmer_id}")
            .scalar()
        )
        assert committed == 1
    finally:
        reader.close()


def test_notification_insert_failure_preserves_business_transaction(db):
    from sqlalchemy import func

    from backend.app.core.security import hash_password
    from backend.app.database.domain.identity import User

    user = User(
        email=f"txn67_{uuid.uuid4().hex[:8]}@example.com",
        password_hash=hash_password("FarmerPass1"),
        role=UserRole.FARMER,
        full_name="Transaction Farmer",
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.flush()
    farmer = FarmerProfile(
        user_id=user.id,
        farmer_code=f"ANVF-TXN-{uuid.uuid4().hex[:6]}",
        state="Karnataka",
        district="Kolar",
    )
    db.add(farmer)
    db.flush()

    # A deliberate invalid severity makes the notification insert fail inside
    # its savepoint. The unrelated business row added in the same transaction
    # must still commit.
    db.add(FarmerCrop(farmer_id=farmer.id, crop_id="crop_onion", season="Stage67"))
    result = NotificationService.create(
        db,
        user_id=user.id,
        event_type="probe",
        title="Will fail safely",
        severity="not-a-real-severity",  # type: ignore[arg-type]
        idempotency_key=f"failure:{user.id}",
    )
    assert result is None
    db.commit()

    persisted = (
        db.query(func.count(FarmerCrop.id))
        .filter(FarmerCrop.farmer_id == farmer.id, FarmerCrop.season == "Stage67")
        .scalar()
    )
    assert persisted == 1
    assert (
        db.query(func.count(Notification.id))
        .filter(Notification.idempotency_key == f"failure:{user.id}")
        .scalar()
    ) == 0


def test_notification_generator_failure_does_not_break_enquiry(
    client, db, monkeypatch
):
    ctx = _opportunity(client, db)

    def boom(*args, **kwargs):
        raise RuntimeError("simulated notification outage")

    monkeypatch.setattr(NotificationService, "create", staticmethod(boom))

    enquiry = _enquiry(client, ctx)
    assert enquiry["enquiry_code"].startswith("ENQ-")

    # The persisted business record is the source of truth even when no
    # notification could be produced.
    detail = client.get(
        f"/api/v1/enquiries/{enquiry['id']}", headers=ctx["farmer"]["headers"]
    )
    assert detail.status_code == 200
    assert detail.json()["status"] == "submitted"


def test_idempotency_key_prevents_direct_duplicate(db, farmer_account):
    from sqlalchemy import func

    farmer_id = farmer_account["user"]["id"]
    key = f"direct-duplicate:{farmer_id}"
    first = NotificationService.create(
        db,
        user_id=farmer_id,
        event_type="probe",
        title="First",
        idempotency_key=key,
    )
    assert first is not None
    db.commit()

    second = NotificationService.create(
        db,
        user_id=farmer_id,
        event_type="probe",
        title="Second",
        idempotency_key=key,
    )
    assert second is None
    db.commit()

    assert (
        db.query(func.count(Notification.id))
        .filter(Notification.idempotency_key == key)
        .scalar()
    ) == 1
