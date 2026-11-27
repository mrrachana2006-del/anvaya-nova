"""Phase D — B2B vs B2C comparison calculator."""
from __future__ import annotations

import uuid

import pytest

B2B_BASE = {"price_per_kg": 28, "transport_cost_total": 300, "commission_pct": 2}
B2C_BASE = {
    "price_per_kg": 40,
    "packaging_cost_per_kg": 4,
    "transport_cost_total": 100,
    "commission_pct": 5,
}


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def _admin(client, db):
    from backend.app.core.security import hash_password
    from backend.app.database.domain.enums import UserRole
    from backend.app.database.domain.identity import User

    user = User(
        email=f"cmp_admin_{uuid.uuid4().hex[:8]}@example.com",
        password_hash=hash_password("AdminPass1"),
        role=UserRole.ADMIN,
        full_name="Comparison Admin",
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


def _listing(client, farmer, **overrides):
    payload = {
        "crop_id": "crop_tomato",
        "variety": "Hybrid",
        "quantity": 100,
        "unit": "kg",
        "grade": "A",
        "freshness": "Fresh",
        "expected_price": 30,
        "state": "Karnataka",
        "district": "Kolar",
    }
    payload.update(overrides)
    response = client.post("/api/v1/listings", json=payload, headers=farmer["headers"])
    assert response.status_code == 201, response.text
    return response.json()


def _reference(client, admin, **overrides):
    payload = {
        "crop_id": "crop_tomato",
        "grade": "A",
        "channel": "direct_consumer",
        "state": "Karnataka",
        "district": "Kolar",
        "price_per_kg": 42,
        "source_name": "Kolar retail survey",
        "observed_on": "2026-11-10",
    }
    payload.update(overrides)
    response = client.post(
        "/api/v1/b2c/reference-prices", json=payload, headers=admin["headers"]
    )
    assert response.status_code == 201, response.text
    return response.json()


def _compare(client, farmer, payload, headers=None):
    body = {"b2b": B2B_BASE, "b2c": B2C_BASE}
    body.update(payload)
    return client.post(
        "/api/v1/b2c/comparison",
        json=body,
        headers=headers or farmer["headers"],
    )


# --------------------------------------------------------------------------- #
# Permissions and ownership
# --------------------------------------------------------------------------- #
def test_farmer_compares_own_listing_and_inherits_lot_defaults(client, farmer_account):
    listing = _listing(client, farmer_account, quantity=100, grade="A")
    response = _compare(client, farmer_account, {"listing_id": listing["id"]})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["crop_id"] == "crop_tomato"
    assert body["crop_name"] == "Tomato"
    assert body["quantity_kg"] == 100
    assert body["grade"] == "A"
    assert body["state"] == "Karnataka"
    assert body["district"] == "Kolar"


def test_explicit_quantity_overrides_the_listing(client, farmer_account):
    listing = _listing(client, farmer_account, quantity=100)
    response = _compare(
        client, farmer_account, {"listing_id": listing["id"], "quantity_kg": 40}
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["quantity_kg"] == 40
    assert body["b2b"]["quantity_kg"] == 40
    assert body["b2c"]["quantity_kg"] == 40


def test_comparison_works_without_a_listing(client, farmer_account):
    response = _compare(
        client,
        farmer_account,
        {"crop_id": "crop_tomato", "quantity_kg": 50, "grade": "B"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["crop_id"] == "crop_tomato"
    assert body["quantity_kg"] == 50
    assert body["grade"] == "B"


def test_comparison_requires_crop_without_a_listing(client, farmer_account):
    response = _compare(client, farmer_account, {"quantity_kg": 50})
    assert response.status_code == 400, response.text
    assert "crop_id is required" in response.json()["detail"]["message"]


def test_comparison_requires_quantity_without_a_listing(client, farmer_account):
    response = _compare(client, farmer_account, {"crop_id": "crop_tomato"})
    assert response.status_code == 400, response.text
    assert "quantity" in response.json()["detail"]["message"].lower()


def test_other_farmers_listing_returns_404(client, farmer_account):
    listing = _listing(client, farmer_account)

    email = f"farmer_{uuid.uuid4().hex[:8]}@example.com"
    registered = client.post(
        "/api/v1/auth/register/farmer",
        json={
            "email": email,
            "password": "FarmerPass1",
            "full_name": "Other Farmer",
            "state": "Karnataka",
            "district": "Kolar",
            "crop_ids": ["crop_tomato"],
        },
    )
    assert registered.status_code == 201, registered.text
    headers = {"Authorization": f"Bearer {registered.json()['access_token']}"}

    response = _compare(client, farmer_account, {"listing_id": listing["id"]}, headers=headers)
    assert response.status_code == 404, response.text


def test_buyer_cannot_compare(client, buyer_account, farmer_account):
    listing = _listing(client, farmer_account)
    response = _compare(
        client,
        farmer_account,
        {"listing_id": listing["id"]},
        headers=buyer_account["headers"],
    )
    assert response.status_code == 403, response.text


def test_admin_cannot_compare(client, db, farmer_account):
    admin = _admin(client, db)
    listing = _listing(client, farmer_account)
    response = _compare(
        client, farmer_account, {"listing_id": listing["id"]}, headers=admin["headers"]
    )
    assert response.status_code == 403, response.text


def test_comparison_requires_authentication(client):
    response = client.post(
        "/api/v1/b2c/comparison",
        json={"crop_id": "crop_tomato", "quantity_kg": 10, "b2b": B2B_BASE, "b2c": B2C_BASE},
    )
    assert response.status_code in (401, 403), response.text


# --------------------------------------------------------------------------- #
# Validation
# --------------------------------------------------------------------------- #
def test_missing_b2b_block_is_rejected(client, farmer_account):
    response = client.post(
        "/api/v1/b2c/comparison",
        json={"crop_id": "crop_tomato", "quantity_kg": 10, "b2c": B2C_BASE},
        headers=farmer_account["headers"],
    )
    assert response.status_code == 422, response.text


def test_b2b_price_is_required(client, farmer_account):
    response = _compare(
        client,
        farmer_account,
        {"crop_id": "crop_tomato", "quantity_kg": 10, "b2b": {"transport_cost_total": 10}},
    )
    assert response.status_code == 422, response.text


@pytest.mark.parametrize("price", [0, -1])
def test_b2b_price_must_be_positive(client, farmer_account, price):
    response = _compare(
        client,
        farmer_account,
        {
            "crop_id": "crop_tomato",
            "quantity_kg": 10,
            "b2b": {"price_per_kg": price},
        },
    )
    assert response.status_code == 422, response.text


def test_b2b_rejects_a_smuggled_retail_reference(client, db, farmer_account):
    admin = _admin(client, db)
    reference = _reference(client, admin)
    response = _compare(
        client,
        farmer_account,
        {
            "crop_id": "crop_tomato",
            "quantity_kg": 10,
            "b2b": {"price_per_kg": 28, "retail_price_reference_id": reference["id"]},
        },
    )
    assert response.status_code == 422, response.text


def test_missing_b2c_price_is_rejected(client, farmer_account):
    response = _compare(
        client,
        farmer_account,
        {"crop_id": "crop_tomato", "quantity_kg": 10, "b2c": {"packaging_cost_per_kg": 2}},
    )
    assert response.status_code == 400, response.text
    assert "No B2C price supplied" in response.json()["detail"]["message"]


def test_b2c_rejects_two_price_sources(client, db, farmer_account):
    admin = _admin(client, db)
    reference = _reference(client, admin)
    response = _compare(
        client,
        farmer_account,
        {
            "crop_id": "crop_tomato",
            "quantity_kg": 10,
            "b2c": {
                "price_per_kg": 40,
                "retail_price_reference_id": reference["id"],
            },
        },
    )
    assert response.status_code == 400, response.text


def test_unknown_crop_is_rejected(client, farmer_account):
    response = _compare(
        client,
        farmer_account,
        {"crop_id": "crop_does_not_exist", "quantity_kg": 10},
    )
    assert response.status_code == 400, response.text
    assert "Unknown crop" in response.json()["detail"]["message"]


def test_reference_for_another_crop_is_rejected(client, db, farmer_account):
    admin = _admin(client, db)
    reference = _reference(client, admin, crop_id="crop_onion")
    response = _compare(
        client,
        farmer_account,
        {
            "crop_id": "crop_tomato",
            "quantity_kg": 10,
            "b2c": {"retail_price_reference_id": reference["id"]},
        },
    )
    assert response.status_code == 400, response.text
    assert "different crop" in response.json()["detail"]["message"]


def test_inactive_reference_is_rejected(client, db, farmer_account):
    admin = _admin(client, db)
    reference = _reference(client, admin)
    client.post(
        f"/api/v1/b2c/reference-prices/{reference['id']}/deactivate",
        headers=admin["headers"],
    )
    response = _compare(
        client,
        farmer_account,
        {
            "crop_id": "crop_tomato",
            "quantity_kg": 10,
            "b2c": {"retail_price_reference_id": reference["id"]},
        },
    )
    assert response.status_code == 400, response.text
    assert "no longer active" in response.json()["detail"]["message"]


@pytest.mark.parametrize(
    "b2c",
    [
        {"price_per_kg": 40, "wastage_pct": 100},
        {"price_per_kg": 40, "commission_pct": 100},
        {"price_per_kg": 40, "transport_cost_total": -1},
        {"price_per_kg": 40, "packaging_cost_per_kg": -2},
    ],
)
def test_invalid_b2c_numbers_are_rejected(client, farmer_account, b2c):
    response = _compare(
        client,
        farmer_account,
        {"crop_id": "crop_tomato", "quantity_kg": 10, "b2c": b2c},
    )
    assert response.status_code == 422, response.text


# --------------------------------------------------------------------------- #
# Arithmetic
# --------------------------------------------------------------------------- #
def test_exact_arithmetic_for_both_routes(client, farmer_account):
    listing = _listing(client, farmer_account, quantity=100)
    response = _compare(
        client,
        farmer_account,
        {
            "listing_id": listing["id"],
            "b2b": {
                "price_per_kg": 28,
                "transport_cost_total": 300,
                "commission_pct": 2,
            },
            "b2c": {
                "price_per_kg": 40,
                "wastage_pct": 10,
                "packaging_cost_per_kg": 4,
                "transport_cost_total": 100,
                "commission_pct": 5,
            },
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()

    b2b = body["b2b"]
    assert b2b["sellable_quantity_kg"] == 100
    assert b2b["gross_revenue"] == 2800
    assert b2b["commission_amount"] == 56
    assert b2b["total_expenses"] == 356
    assert b2b["net_return"] == 2444
    assert b2b["net_per_kg"] == 24.44
    assert b2b["cost_per_kg"] == 3.56
    assert b2b["break_even_price_per_kg"] == 3.06

    b2c = body["b2c"]
    assert b2c["sellable_quantity_kg"] == 90
    assert b2c["gross_revenue"] == 3600
    assert b2c["packaging_cost"] == 360
    assert b2c["commission_amount"] == 180
    assert b2c["total_expenses"] == 640
    assert b2c["net_return"] == 2960
    assert b2c["net_per_kg"] == 32.89
    assert b2c["cost_per_kg"] == 7.11
    assert b2c["break_even_price_per_kg"] == 5.38

    difference = body["difference"]
    assert difference["net_return_difference"] == 516
    assert difference["net_per_kg_difference"] == 8.45
    assert difference["higher_net_return"] == "b2c"
    assert "B2C returns" in difference["higher_net_return_label"]


def test_b2b_can_win_the_comparison(client, farmer_account):
    response = _compare(
        client,
        farmer_account,
        {
            "crop_id": "crop_tomato",
            "quantity_kg": 10,
            "b2b": {"price_per_kg": 100},
            "b2c": {"price_per_kg": 20},
        },
    )
    assert response.status_code == 200, response.text
    difference = response.json()["difference"]
    assert difference["higher_net_return"] == "b2b"
    assert difference["net_return_difference"] == -800
    assert "B2B returns" in difference["higher_net_return_label"]


def test_equal_returns_are_a_tie(client, farmer_account):
    response = _compare(
        client,
        farmer_account,
        {
            "crop_id": "crop_tomato",
            "quantity_kg": 10,
            "b2b": {"price_per_kg": 30},
            "b2c": {"price_per_kg": 30},
        },
    )
    assert response.status_code == 200, response.text
    difference = response.json()["difference"]
    assert difference["net_return_difference"] == 0
    assert difference["higher_net_return"] == "tie"
    assert "same net amount" in difference["higher_net_return_label"]


def test_verified_reference_is_used_and_cited_on_the_b2c_side(client, db, farmer_account):
    admin = _admin(client, db)
    reference = _reference(client, admin, price_per_kg=42)
    response = _compare(
        client,
        farmer_account,
        {
            "crop_id": "crop_tomato",
            "quantity_kg": 10,
            "b2c": {"retail_price_reference_id": reference["id"]},
        },
    )
    assert response.status_code == 200, response.text
    b2c = response.json()["b2c"]
    assert b2c["price_per_kg"] == 42
    assert b2c["price_provenance"] == "VERIFIED_REFERENCE"
    assert b2c["reference_id"] == reference["id"]
    assert b2c["reference_source_name"] == "Kolar retail survey"
    assert b2c["reference_observed_on"] == "2026-11-10"
    assert "Kolar retail survey" in b2c["price_source_label"]

    b2b = response.json()["b2b"]
    assert b2b["price_provenance"] == "USER_ENTERED"
    assert b2b["reference_id"] is None


def test_losses_are_preserved_and_flagged(client, farmer_account):
    response = _compare(
        client,
        farmer_account,
        {
            "crop_id": "crop_tomato",
            "quantity_kg": 5,
            "b2b": {"price_per_kg": 10, "transport_cost_total": 500},
            "b2c": {"price_per_kg": 10, "transport_cost_total": 500},
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["b2b"]["net_return"] == -450
    assert body["b2c"]["net_return"] == -450
    assert any("loss" in item.lower() for item in body["b2b"]["assumptions"])
    assert any("Both routes return a loss" in item for item in body["assumptions"])


def test_estimate_provenance_assumptions_and_disclaimer(client, farmer_account):
    response = _compare(
        client, farmer_account, {"crop_id": "crop_tomato", "quantity_kg": 10}
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["provenance"] == "ESTIMATE"
    assert body["disclaimer"]
    assert len(body["assumptions"]) >= 5
    assert len(body["b2b"]["assumptions"]) >= 5
    assert len(body["b2c"]["assumptions"]) >= 5
    assert body["b2b"]["route_label"].startswith("B2B")
    assert body["b2c"]["route_label"].startswith("B2C")
    # The shared assumptions must say the difference is not a recommendation.
    assert any("not a recommendation" in item for item in body["assumptions"])
    assert any("fetched no B2B price" in item for item in body["assumptions"])


def test_grade_is_normalised(client, farmer_account):
    response = _compare(
        client,
        farmer_account,
        {"crop_id": "crop_tomato", "quantity_kg": 10, "grade": "b"},
    )
    assert response.status_code == 200, response.text
    assert response.json()["grade"] == "B"


def test_comparison_persists_nothing(client, db, farmer_account):
    from backend.app.database.domain.b2c import B2CSellingPlan, RetailPriceReference

    before_plans = db.query(B2CSellingPlan).count()
    before_references = db.query(RetailPriceReference).count()

    response = _compare(
        client, farmer_account, {"crop_id": "crop_tomato", "quantity_kg": 10}
    )
    assert response.status_code == 200, response.text

    db.expire_all()
    assert db.query(B2CSellingPlan).count() == before_plans
    assert db.query(RetailPriceReference).count() == before_references
