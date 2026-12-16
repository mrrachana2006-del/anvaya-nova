"""PERF-02 — focused pagination, aggregate and authorization coverage.

These tests exercise the endpoints whose list helpers were changed from unbounded
``.all()`` loading to database-side ordering, limits and offsets.
"""
from __future__ import annotations

import uuid

from backend.app.core.security import hash_password
from backend.app.database.domain.enums import UserRole, VerificationStatus
from backend.app.database.domain.identity import BuyerProfile, User
from backend.app.database.domain.platform import Notification

# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #


def _admin(client, db):
    user = User(
        email=f"perf02_admin_{uuid.uuid4().hex[:8]}@example.com",
        password_hash=hash_password("AdminPass1"),
        role=UserRole.ADMIN,
        full_name="PERF-02 Admin",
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
    return {"headers": {"Authorization": f"Bearer {login.json()['access_token']}"}, "user": user}


def _seed_buyers(db, count: int, approved: bool = False) -> list[BuyerProfile]:
    """Insert buyer profiles directly; the list endpoint only needs persisted rows."""
    password_hash = hash_password("BuyerPass1")
    profiles: list[BuyerProfile] = []
    for index in range(count):
        user = User(
            email=f"perf02_buyer_{uuid.uuid4().hex[:8]}@example.com",
            password_hash=password_hash,
            role=UserRole.BUYER,
            full_name=f"PERF-02 Buyer {index}",
            is_active=True,
            is_verified=True,
        )
        db.add(user)
        db.flush()
        profile = BuyerProfile(
            user_id=user.id,
            buyer_code=f"PB{uuid.uuid4().hex[:10].upper()}",
            organization_name=f"PERF-02 Org {index}",
            contact_email=user.email,
            is_approved=approved,
        )
        if approved:
            profile.verification = VerificationStatus.VERIFIED
        db.add(profile)
        profiles.append(profile)
    db.commit()
    for profile in profiles:
        db.refresh(profile)
    return profiles


def _approved_buyer(client, db, industry_name: str = "PERF-02 Unit"):
    response = client.post(
        "/api/v1/auth/register/buyer",
        json={
            "email": f"perf02_ibuyer_{uuid.uuid4().hex[:8]}@example.com",
            "password": "BuyerPass1",
            "full_name": "PERF-02 Industry Buyer",
            "organization_name": "PERF-02 Industries",
            "industry_name": industry_name,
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
    profile.is_approved = True
    profile.verification = VerificationStatus.VERIFIED
    db.commit()
    return {"headers": {"Authorization": f"Bearer {body['access_token']}"}}


def _listing(client, headers, quantity_kg: float = 10) -> dict:
    response = client.post(
        "/api/v1/listings",
        json={
            "crop_id": "crop_tomato",
            "quantity": quantity_kg,
            "unit": "kg",
            "grade": "A",
            "freshness": "Fresh",
            "expected_price": 20,
        },
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()


# --------------------------------------------------------------------------- #
# Admin buyers
# --------------------------------------------------------------------------- #


def test_admin_buyers_pagination_ordering_and_total(client, db):
    admin = _admin(client, db)
    _seed_buyers(db, 25)

    first = client.get(
        "/api/v1/admin/buyers?page=1&page_size=10", headers=admin["headers"]
    )
    second = client.get(
        "/api/v1/admin/buyers?page=2&page_size=10", headers=admin["headers"]
    )
    wide = client.get(
        "/api/v1/admin/buyers?page=1&page_size=20", headers=admin["headers"]
    )
    assert first.status_code == second.status_code == wide.status_code == 200

    first_body, second_body, wide_body = first.json(), second.json(), wide.json()
    assert first_body["total"] >= 25
    assert first_body["total"] == second_body["total"] == wide_body["total"]
    assert first_body["page"] == 1 and first_body["page_size"] == 10
    assert len(first_body["buyers"]) == 10
    assert len(second_body["buyers"]) == 10
    assert len(wide_body["buyers"]) == 20

    first_ids = [buyer["id"] for buyer in first_body["buyers"]]
    second_ids = [buyer["id"] for buyer in second_body["buyers"]]
    wide_ids = [buyer["id"] for buyer in wide_body["buyers"]]
    assert first_ids + second_ids == wide_ids
    assert len(set(first_ids + second_ids)) == 20

    out_of_range = client.get(
        "/api/v1/admin/buyers?page=999&page_size=10", headers=admin["headers"]
    )
    assert out_of_range.status_code == 200
    assert out_of_range.json()["buyers"] == []
    assert out_of_range.json()["total"] >= 25


def test_admin_buyers_filter_combines_with_pagination(client, db):
    admin = _admin(client, db)
    _seed_buyers(db, 4, approved=True)
    _seed_buyers(db, 3, approved=False)

    all_approved = client.get(
        "/api/v1/admin/buyers?status=approved&page_size=100", headers=admin["headers"]
    )
    paged = client.get(
        "/api/v1/admin/buyers?status=approved&page=1&page_size=2",
        headers=admin["headers"],
    )
    assert all_approved.status_code == paged.status_code == 200
    assert all_approved.json()["total"] == paged.json()["total"] >= 4
    assert len(paged.json()["buyers"]) == 2
    assert all(buyer["is_approved"] for buyer in all_approved.json()["buyers"])
    assert all(buyer["is_approved"] for buyer in paged.json()["buyers"])


def test_admin_buyers_rejects_invalid_pagination(client, db):
    admin = _admin(client, db)
    for query in ("page=0", "page=-1", "page_size=0", "page_size=101"):
        response = client.get(
            f"/api/v1/admin/buyers?{query}", headers=admin["headers"]
        )
        assert response.status_code == 422, (query, response.text)


def test_admin_buyers_requires_admin(client, farmer_account, buyer_account):
    assert client.get("/api/v1/admin/buyers").status_code == 401
    assert (
        client.get(
            "/api/v1/admin/buyers", headers=farmer_account["headers"]
        ).status_code
        == 403
    )
    assert (
        client.get(
            "/api/v1/admin/buyers", headers=buyer_account["headers"]
        ).status_code
        == 403
    )


# --------------------------------------------------------------------------- #
# Market alerts
# --------------------------------------------------------------------------- #


def _create_alerts(client, headers, count: int) -> list[int]:
    ids = []
    for index in range(count):
        response = client.post(
            "/api/v1/market/alerts",
            json={
                "crop_id": "crop_tomato",
                "market": f"Market {index}",
                "rule_type": "surge",
                "threshold_value": 10 + index,
            },
            headers=headers,
        )
        assert response.status_code == 201, response.text
        ids.append(response.json()["id"])
    return ids


def test_market_alerts_pagination_and_stable_order(client, farmer_account):
    headers = farmer_account["headers"]
    _create_alerts(client, headers, 12)

    default = client.get("/api/v1/market/alerts", headers=headers)
    first = client.get(
        "/api/v1/market/alerts?page=1&page_size=5", headers=headers
    )
    second = client.get(
        "/api/v1/market/alerts?page=2&page_size=5", headers=headers
    )
    third = client.get(
        "/api/v1/market/alerts?page=3&page_size=5", headers=headers
    )
    wide = client.get(
        "/api/v1/market/alerts?page=1&page_size=12", headers=headers
    )
    assert default.status_code == first.status_code == second.status_code == 200
    assert default.json()["total"] == 12
    assert default.json()["page_size"] == 20
    assert len(default.json()["items"]) == 12

    assert [len(r.json()["items"]) for r in (first, second, third)] == [5, 5, 2]
    paged_ids = [
        item["id"]
        for response in (first, second, third)
        for item in response.json()["items"]
    ]
    assert paged_ids == [item["id"] for item in wide.json()["items"]]
    assert len(set(paged_ids)) == 12

    out_of_range = client.get(
        "/api/v1/market/alerts?page=99&page_size=5", headers=headers
    )
    assert out_of_range.status_code == 200
    assert out_of_range.json()["items"] == []
    assert out_of_range.json()["total"] == 12


def test_market_alerts_invalid_pagination_and_roles(
    client, farmer_account, buyer_account
):
    headers = farmer_account["headers"]
    for query in ("page=0", "page_size=0", "page_size=101"):
        assert (
            client.get(
                f"/api/v1/market/alerts?{query}", headers=headers
            ).status_code
            == 422
        )
    assert client.get("/api/v1/market/alerts").status_code == 401
    assert (
        client.get(
            "/api/v1/market/alerts", headers=buyer_account["headers"]
        ).status_code
        == 403
    )


# --------------------------------------------------------------------------- #
# Post-harvest storage records
# --------------------------------------------------------------------------- #


def _storage_record(client, headers, index: int) -> dict:
    response = client.post(
        "/api/v1/post-harvest/storage-records",
        json={
            "crop_id": "crop_tomato",
            "quantity_kg": 10 + index,
            "storage_start_date": "2026-11-18",
            "storage_facility": f"Cold room {index}",
        },
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_storage_records_pagination_and_isolation(client, farmer_account):
    headers = farmer_account["headers"]
    for index in range(7):
        _storage_record(client, headers, index)

    first = client.get(
        "/api/v1/post-harvest/storage-records?page=1&page_size=5", headers=headers
    )
    second = client.get(
        "/api/v1/post-harvest/storage-records?page=2&page_size=5", headers=headers
    )
    wide = client.get(
        "/api/v1/post-harvest/storage-records?page=1&page_size=10", headers=headers
    )
    assert first.status_code == second.status_code == wide.status_code == 200
    assert first.json()["total"] == 7
    assert len(first.json()["items"]) == 5
    assert len(second.json()["items"]) == 2
    assert [r["id"] for r in first.json()["items"] + second.json()["items"]] == [
        r["id"] for r in wide.json()["items"]
    ]
    # Newest first, stable because id is the tie-breaker.
    assert [r["id"] for r in wide.json()["items"]] == sorted(
        [r["id"] for r in wide.json()["items"]], reverse=True
    )

    out_of_range = client.get(
        "/api/v1/post-harvest/storage-records?page=99", headers=headers
    )
    assert out_of_range.status_code == 200
    assert out_of_range.json()["items"] == []
    assert out_of_range.json()["total"] == 7

    # A different farmer sees none of these rows.
    other = client.post(
        "/api/v1/auth/register/farmer",
        json={
            "email": f"perf02_other_{uuid.uuid4().hex[:8]}@example.com",
            "password": "FarmerPass1",
            "full_name": "Other Farmer",
            "state": "Karnataka",
            "district": "Kolar",
            "crop_ids": ["crop_tomato"],
        },
    )
    other_headers = {"Authorization": f"Bearer {other.json()['access_token']}"}
    isolated = client.get(
        "/api/v1/post-harvest/storage-records", headers=other_headers
    )
    assert isolated.status_code == 200
    assert isolated.json()["total"] == 0
    assert isolated.json()["items"] == []


def test_storage_records_invalid_pagination_and_roles(
    client, farmer_account, buyer_account
):
    headers = farmer_account["headers"]
    for query in ("page=0", "page_size=0", "page_size=101"):
        assert (
            client.get(
                f"/api/v1/post-harvest/storage-records?{query}", headers=headers
            ).status_code
            == 422
        )
    assert client.get("/api/v1/post-harvest/storage-records").status_code == 401
    assert (
        client.get(
            "/api/v1/post-harvest/storage-records",
            headers=buyer_account["headers"],
        ).status_code
        == 403
    )


# --------------------------------------------------------------------------- #
# Industries (owner list and admin pending queue)
# --------------------------------------------------------------------------- #


def test_industry_owner_list_pagination(client, db):
    buyer = _approved_buyer(client, db)
    for index in range(5):
        response = client.post(
            "/api/v1/industries",
            json={
                "industry_name": f"PERF-02 Unit {index}",
                "category": "food_processing",
                "state": "Karnataka",
                "district": "Kolar",
            },
            headers=buyer["headers"],
        )
        assert response.status_code == 201, response.text

    first = client.get(
        "/api/v1/industries/mine/list?page=1&page_size=3", headers=buyer["headers"]
    )
    second = client.get(
        "/api/v1/industries/mine/list?page=2&page_size=3", headers=buyer["headers"]
    )
    wide = client.get(
        "/api/v1/industries/mine/list?page=1&page_size=10", headers=buyer["headers"]
    )
    assert first.status_code == second.status_code == wide.status_code == 200
    assert first.json()["total"] == 6
    assert len(first.json()["items"]) == 3
    assert len(second.json()["items"]) == 3
    assert [i["id"] for i in first.json()["items"] + second.json()["items"]] == [
        i["id"] for i in wide.json()["items"]
    ]

    out_of_range = client.get(
        "/api/v1/industries/mine/list?page=99", headers=buyer["headers"]
    )
    assert out_of_range.status_code == 200
    assert out_of_range.json()["items"] == []
    assert out_of_range.json()["total"] == 6


def test_industry_pending_pagination_and_roles(client, db, farmer_account):
    admin = _admin(client, db)
    buyer = _approved_buyer(client, db, industry_name="PERF-02 Pending Base")
    for index in range(4):
        response = client.post(
            "/api/v1/industries",
            json={
                "industry_name": f"PERF-02 Pending {index}",
                "category": "food_processing",
                "state": "Karnataka",
                "district": "Kolar",
            },
            headers=buyer["headers"],
        )
        assert response.status_code == 201, response.text

    first = client.get(
        "/api/v1/industries/admin/pending?page=1&page_size=2",
        headers=admin["headers"],
    )
    second = client.get(
        "/api/v1/industries/admin/pending?page=2&page_size=2",
        headers=admin["headers"],
    )
    assert first.status_code == second.status_code == 200
    assert first.json()["total"] >= 5
    assert len(first.json()["items"]) == 2
    assert len(second.json()["items"]) == 2
    assert all(
        item["verification"] == "pending"
        for item in first.json()["items"] + second.json()["items"]
    )
    assert [i["id"] for i in first.json()["items"]] != [
        i["id"] for i in second.json()["items"]
    ]

    for query in ("page=0", "page_size=0", "page_size=101"):
        assert (
            client.get(
                f"/api/v1/industries/admin/pending?{query}",
                headers=admin["headers"],
            ).status_code
            == 422
        )
    assert (
        client.get(
            "/api/v1/industries/admin/pending", headers=farmer_account["headers"]
        ).status_code
        == 403
    )
    assert (
        client.get(
            "/api/v1/industries/mine/list", headers=farmer_account["headers"]
        ).status_code
        == 403
    )


# --------------------------------------------------------------------------- #
# Farmer dashboard aggregates
# --------------------------------------------------------------------------- #


def test_farmer_dashboard_uses_bounded_lists_and_sql_aggregates(client, farmer_account):
    headers = farmer_account["headers"]
    for _ in range(25):
        _listing(client, headers, quantity_kg=10)

    response = client.get("/api/v1/farmers/me/dashboard", headers=headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["listings_count"] == 25
    assert body["listing_status_counts"]["published"] == 25
    assert body["available_stock_kg"] == 250.0
    # The response still carries a recent slice, not the whole table.
    assert len(body["listings"]) == 20
    assert body["quality_analyses_count"] == 0
    assert body["latest_analysis"] is None
    assert body["procurement_count"] == 0
    assert body["recent_activity"] == []


def test_farmer_dashboard_maps_notification_message_to_body(
    client, db, farmer_account
):
    note = Notification(
        user_id=farmer_account["user"]["id"],
        title="Cold storage check",
        message="Verify the cold room temperature today.",
    )
    db.add(note)
    db.commit()
    db.refresh(note)

    response = client.get(
        "/api/v1/farmers/me/dashboard", headers=farmer_account["headers"]
    )
    assert response.status_code == 200, response.text
    notifications = response.json()["notifications"]
    matched = next(item for item in notifications if item["id"] == note.id)
    assert matched["title"] == "Cold storage check"
    assert matched["body"] == "Verify the cold room temperature today."


def test_farmer_dashboard_requires_farmer(client, buyer_account):
    assert client.get("/api/v1/farmers/me/dashboard").status_code == 401
    assert (
        client.get(
            "/api/v1/farmers/me/dashboard", headers=buyer_account["headers"]
        ).status_code
        == 403
    )


# --------------------------------------------------------------------------- #
# B2C catalogue
# --------------------------------------------------------------------------- #


def test_b2c_catalogue_pagination_and_totals(client, farmer_account):
    headers = farmer_account["headers"]
    for _ in range(25):
        _listing(client, headers, quantity_kg=5)

    first = client.get(
        "/api/v1/b2c/catalogue?page=1&page_size=10", headers=headers
    )
    last = client.get(
        "/api/v1/b2c/catalogue?page=3&page_size=10", headers=headers
    )
    wide = client.get(
        "/api/v1/b2c/catalogue?page=1&page_size=20", headers=headers
    )
    assert first.status_code == last.status_code == wide.status_code == 200
    assert first.json()["total"] == 25
    assert first.json()["page"] == 1 and first.json()["page_size"] == 10
    assert len(first.json()["items"]) == 10
    assert len(last.json()["items"]) == 5
    assert len(wide.json()["items"]) == 20
    assert [i["listing_id"] for i in first.json()["items"]] == [
        i["listing_id"] for i in wide.json()["items"]
    ][:10]

    out_of_range = client.get(
        "/api/v1/b2c/catalogue?page=99&page_size=10", headers=headers
    )
    assert out_of_range.status_code == 200
    assert out_of_range.json()["items"] == []
    assert out_of_range.json()["total"] == 25


def test_b2c_catalogue_invalid_pagination_and_roles(
    client, farmer_account, buyer_account
):
    headers = farmer_account["headers"]
    for query in ("page=0", "page_size=0", "page_size=101"):
        assert (
            client.get(
                f"/api/v1/b2c/catalogue?{query}", headers=headers
            ).status_code
            == 422
        )
    assert client.get("/api/v1/b2c/catalogue").status_code == 401
    assert (
        client.get(
            "/api/v1/b2c/catalogue", headers=buyer_account["headers"]
        ).status_code
        == 403
    )
