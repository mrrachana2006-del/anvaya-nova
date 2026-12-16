"""Stage 6.8 — bounded query and read-consistency checks.

These are structural performance checks, not load tests. They assert that the
read endpoints added in Stage 6.7 issue a bounded number of statements and that
their statement count does not grow with the number of rows the caller owns.
That is the observable property that prevents an N+1 regression; wall-clock
timings are deliberately not asserted because they are environment dependent.

All accounts and records are disposable TEST DATA. Business rows are created
through the public API; no performance result is fabricated.
"""
from __future__ import annotations

import uuid
from datetime import date, timedelta

from sqlalchemy import event

from backend.app.database.domain.identity import BuyerProfile


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def _farmer(client):
    email = f"farmer68perf_{uuid.uuid4().hex[:8]}@example.com"
    phone = f"+91-9{uuid.uuid4().int % 1_000_000_000:09d}"
    response = client.post(
        "/api/v1/auth/register/farmer",
        json={
            "email": email,
            "password": "FarmerPass1",
            "full_name": "TEST DATA Performance Farmer",
            "phone": phone,
            "state": "Karnataka",
            "district": "Kolar",
            "crop_ids": ["crop_tomato"],
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    return {
        "user": body["user"],
        "headers": {"Authorization": f"Bearer {body['access_token']}"},
    }


def _buyer(client, db):
    from backend.app.database.domain.enums import VerificationStatus

    email = f"buyer68perf_{uuid.uuid4().hex[:8]}@example.com"
    phone = f"+91-9{uuid.uuid4().int % 1_000_000_000:09d}"
    response = client.post(
        "/api/v1/auth/register/buyer",
        json={
            "email": email,
            "password": "BuyerPass1",
            "full_name": "TEST DATA Performance Buyer",
            "phone": phone,
            "organization_name": f"TEST DATA Performance Org {uuid.uuid4().hex[:6]}",
            "industry_name": f"TEST DATA Performance Unit {uuid.uuid4().hex[:6]}",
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
        .one()
    )
    profile.is_approved = True
    profile.verification = VerificationStatus.VERIFIED
    db.commit()
    industry = client.get(
        "/api/v1/industries/mine/list", headers={"Authorization": f"Bearer {body['access_token']}"}
    ).json()["items"][0]
    return {
        "user": body["user"],
        "profile_id": profile.id,
        "industry": industry,
        "headers": {"Authorization": f"Bearer {body['access_token']}"},
    }


def _admin(client, db):
    from backend.app.core.security import hash_password
    from backend.app.database.domain.enums import UserRole
    from backend.app.database.domain.identity import User

    user = User(
        email=f"admin68perf_{uuid.uuid4().hex[:8]}@example.com",
        password_hash=hash_password("AdminPass1"),
        role=UserRole.ADMIN,
        full_name="TEST DATA Performance Administrator",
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
    return {"headers": {"Authorization": f"Bearer {login.json()['access_token']}"}}


def _verify_industry(client, admin, buyer):
    industry = buyer["industry"]
    patch = client.patch(
        f"/api/v1/industries/{industry['id']}",
        json={
            "latitude": 13.1357,
            "longitude": 78.1325,
            "processing_purpose": "TEST DATA performance check",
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
            "reason": "TEST DATA performance registry check.",
            "evidence_type": "registry_certificate",
            "evidence_reference": f"TEST-DATA-PERF-{uuid.uuid4().hex[:8]}",
        },
        headers=admin["headers"],
    )
    assert verified.status_code == 200, verified.text
    return verified.json()


def _requirement(client, buyer, industry):
    response = client.post(
        f"/api/v1/industries/{industry['id']}/requirements",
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
            "processing_purpose": "TEST DATA performance requirement",
            "valid_from": date.today().isoformat(),
            "valid_to": (date.today() + timedelta(days=30)).isoformat(),
            "status": "published",
            "title": "TEST DATA performance tomato requirement",
        },
        headers=buyer["headers"],
    )
    assert response.status_code == 201, response.text
    return response.json()


def _listing(client, farmer, title="TEST DATA performance lot"):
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
            "harvest_date": (date.today() - timedelta(days=1)).isoformat(),
            "available_from": date.today().isoformat(),
            "available_until": (date.today() + timedelta(days=20)).isoformat(),
            "title": title,
        },
        headers=farmer["headers"],
    )
    assert response.status_code == 201, response.text
    return response.json()


def _accepted_enquiry(client, buyer, farmer, listing, requirement):
    created = client.post(
        "/api/v1/enquiries",
        json={
            "listing_code": listing["listing_code"],
            "requirement_id": requirement["id"],
            "message": "TEST DATA performance enquiry.",
        },
        headers=farmer["headers"],
    )
    assert created.status_code == 201, created.text
    accepted = client.post(
        f"/api/v1/enquiries/{created.json()['id']}/accept",
        json={"message": "TEST DATA performance acceptance."},
        headers=buyer["headers"],
    )
    assert accepted.status_code == 200, accepted.text
    return accepted.json()


def _proposal():
    return {
        "quantity": 500,
        "unit": "kg",
        "price_per_unit": 25,
        "currency": "INR",
        "collection_or_delivery_date": (date.today() + timedelta(days=7)).isoformat(),
        "location": "TEST DATA performance collection point",
        "terms": "TEST DATA performance terms.",
    }


def _count_selects(db, action):
    statements = []

    def _capture(conn, cursor, statement, parameters, context, executemany):
        if statement.lstrip().upper().startswith("SELECT"):
            statements.append(statement)

    engine = db.get_bind()
    event.listen(engine, "before_cursor_execute", _capture)
    try:
        response = action()
    finally:
        event.remove(engine, "before_cursor_execute", _capture)
    assert response.status_code == 200, response.text
    return len(statements), response.json()


# --------------------------------------------------------------------------- #
# Tests
# --------------------------------------------------------------------------- #
def test_read_endpoint_query_counts_are_bounded_and_do_not_grow(client, db):
    farmer = _farmer(client)
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    industry = _verify_industry(client, admin, buyer)
    requirement = _requirement(client, buyer, industry)
    listing = _listing(client, farmer)
    enquiry = _accepted_enquiry(client, buyer, farmer, listing, requirement)
    negotiation = client.post(
        "/api/v1/negotiations",
        json={
            "enquiry_id": enquiry["id"],
            "message": "TEST DATA performance negotiation.",
            "initial_proposal": _proposal(),
        },
        headers=farmer["headers"],
    )
    assert negotiation.status_code == 201, negotiation.text

    # Farmer dashboard: the statement count must stay flat while the farmer's
    # own row volume grows from one listing to thirteen.
    first_count, first_body = _count_selects(
        db,
        lambda: client.get("/api/v1/farmers/me/dashboard", headers=farmer["headers"]),
    )
    for index in range(12):
        _listing(client, farmer, title=f"TEST DATA performance lot {index}")
    db.expire_all()
    second_count, second_body = _count_selects(
        db,
        lambda: client.get("/api/v1/farmers/me/dashboard", headers=farmer["headers"]),
    )
    assert second_body["summary"]["counts"]["listings"] == 13
    assert first_body["summary"]["counts"]["listings"] == 1
    assert second_count <= first_count + 2, (first_count, second_count)
    assert second_count < 45, second_count

    buyer_count, buyer_body = _count_selects(
        db,
        lambda: client.get("/api/v1/buyers/me/dashboard", headers=buyer["headers"]),
    )
    assert buyer_body["counts"]["requirements"] == 1
    assert buyer_count < 45, buyer_count

    admin_count, admin_body = _count_selects(
        db,
        lambda: client.get("/api/v1/admin/dashboard", headers=admin["headers"]),
    )
    assert admin_body["counts"]["agreements"] >= 0
    assert admin_count < 45, admin_count

    notification_count, notification_body = _count_selects(
        db,
        lambda: client.get(
            "/api/v1/notifications",
            params={"page_size": 10},
            headers=farmer["headers"],
        ),
    )
    assert notification_body["page_size"] == 10
    assert notification_count < 15, notification_count

    enquiry_count, enquiry_body = _count_selects(
        db,
        lambda: client.get("/api/v1/enquiries/mine", headers=farmer["headers"]),
    )
    assert enquiry_body["total"] >= 1
    assert enquiry_count < 15, enquiry_count

    negotiation_count, negotiation_body = _count_selects(
        db,
        lambda: client.get(
            "/api/v1/negotiations/mine", headers=farmer["headers"]
        ),
    )
    assert negotiation_body["total"] >= 1
    assert negotiation_count < 15, negotiation_count

    agreement_count, _ = _count_selects(
        db,
        lambda: client.get("/api/v1/agreements/mine", headers=farmer["headers"]),
    )
    assert agreement_count < 15, agreement_count


def test_repeated_reads_are_consistent_and_do_not_mutate_business_rows(client, db):
    farmer = _farmer(client)
    buyer = _buyer(client, db)
    admin = _admin(client, db)
    industry = _verify_industry(client, admin, buyer)
    requirement = _requirement(client, buyer, industry)
    listing = _listing(client, farmer)
    enquiry = _accepted_enquiry(client, buyer, farmer, listing, requirement)

    db.expire_all()
    from backend.app.database.domain.agriculture import ProduceListing
    from backend.app.database.domain.enquiries import IndustryEnquiry
    from backend.app.database.domain.negotiations import EnquiryNegotiation

    before = (
        db.query(ProduceListing).count(),
        db.query(IndustryEnquiry).count(),
        db.query(EnquiryNegotiation).count(),
    )

    dashboards = []
    for _ in range(5):
        response = client.get(
            "/api/v1/farmers/me/dashboard", headers=farmer["headers"]
        )
        assert response.status_code == 200, response.text
        dashboards.append(response.json()["summary"]["counts"])

    assert all(item == dashboards[0] for item in dashboards)
    assert dashboards[0]["listings"] == 1
    assert dashboards[0]["enquiries"] == 1

    unread_counts = []
    for _ in range(5):
        response = client.get(
            "/api/v1/notifications/unread-count", headers=farmer["headers"]
        )
        assert response.status_code == 200, response.text
        unread_counts.append(response.json()["unread_count"])
    assert all(item == unread_counts[0] for item in unread_counts)

    db.expire_all()
    after = (
        db.query(ProduceListing).count(),
        db.query(IndustryEnquiry).count(),
        db.query(EnquiryNegotiation).count(),
    )
    assert after == before
    assert db.query(IndustryEnquiry).filter(
        IndustryEnquiry.id == enquiry["id"]
    ).one().status.value == "accepted"
