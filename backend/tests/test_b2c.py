"""Phase C — B2C direct selling: retail references, selling plans and estimates."""
from __future__ import annotations

import uuid

import pytest


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def _admin(client, db):
    from backend.app.core.security import hash_password
    from backend.app.database.domain.enums import UserRole
    from backend.app.database.domain.identity import User

    user = User(
        email=f"b2c_admin_{uuid.uuid4().hex[:8]}@example.com",
        password_hash=hash_password("AdminPass1"),
        role=UserRole.ADMIN,
        full_name="B2C Admin",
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
        "variety": "Hybrid",
        "grade": "A",
        "channel": "direct_consumer",
        "state": "Karnataka",
        "district": "Kolar",
        "price_per_kg": 40,
        "source_name": "Field survey, Kolar market",
        "source_url": "https://example.com/survey",
        "observed_on": "2026-11-10",
    }
    payload.update(overrides)
    response = client.post(
        "/api/v1/b2c/reference-prices", json=payload, headers=admin["headers"]
    )
    return response


def _created_reference(client, admin, **overrides):
    response = _reference(client, admin, **overrides)
    assert response.status_code == 201, response.text
    return response.json()


# --------------------------------------------------------------------------- #
# Channels
# --------------------------------------------------------------------------- #
def test_channels_are_public_and_fixed(client):
    response = client.get("/api/v1/b2c/channels")
    assert response.status_code == 200, response.text
    body = response.json()
    values = [item["value"] for item in body["items"]]
    assert values == [
        "direct_consumer",
        "local_retailer",
        "supermarket",
        "online_marketplace",
        "farm_gate",
    ]
    assert body["note"]
    for item in body["items"]:
        assert item["label"] and item["typical_buyer"] and item["description"]
        # No channel may advertise a price or a guaranteed fee.
        assert "\u20b9" not in item["description"]


# --------------------------------------------------------------------------- #
# Reference prices: permissions and validation
# --------------------------------------------------------------------------- #
def test_reference_list_is_honestly_empty(client):
    response = client.get("/api/v1/b2c/reference-prices", params={"crop_id": "crop_ragi"})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["total"] == 0
    assert body["items"] == []
    assert "does not generate or estimate retail prices" in body["note"]


def test_admin_creates_reference(client, db):
    admin = _admin(client, db)
    body = _created_reference(client, admin)
    assert body["provenance"] == "VERIFIED_REFERENCE"
    assert body["price_per_kg"] == 40
    assert body["source_name"] == "Field survey, Kolar market"
    assert body["observed_on"] == "2026-11-10"
    assert body["is_active"] is True


def test_farmer_cannot_create_reference(client, farmer_account):
    response = client.post(
        "/api/v1/b2c/reference-prices",
        json={
            "crop_id": "crop_tomato",
            "price_per_kg": 40,
            "source_name": "My own guess",
            "observed_on": "2026-11-10",
        },
        headers=farmer_account["headers"],
    )
    assert response.status_code == 403, response.text


def test_buyer_cannot_create_reference(client, buyer_account):
    response = client.post(
        "/api/v1/b2c/reference-prices",
        json={
            "crop_id": "crop_tomato",
            "price_per_kg": 40,
            "source_name": "Shop board",
            "observed_on": "2026-11-10",
        },
        headers=buyer_account["headers"],
    )
    assert response.status_code == 403, response.text


def test_reference_requires_source(client, db):
    admin = _admin(client, db)
    payload = {
        "crop_id": "crop_tomato",
        "price_per_kg": 40,
        "observed_on": "2026-11-10",
    }
    response = client.post(
        "/api/v1/b2c/reference-prices", json=payload, headers=admin["headers"]
    )
    assert response.status_code == 422, response.text


def test_reference_requires_observation_date(client, db):
    admin = _admin(client, db)
    payload = {"crop_id": "crop_tomato", "price_per_kg": 40, "source_name": "Notice board"}
    response = client.post(
        "/api/v1/b2c/reference-prices", json=payload, headers=admin["headers"]
    )
    assert response.status_code == 422, response.text


def test_reference_rejects_future_observation_date(client, db):
    admin = _admin(client, db)
    response = _reference(client, admin, observed_on="2099-01-01")
    assert response.status_code == 422, response.text


def test_reference_rejects_non_positive_price(client, db):
    admin = _admin(client, db)
    for value in (0, -5):
        response = _reference(client, admin, price_per_kg=value)
        assert response.status_code == 422, response.text


def test_reference_rejects_unknown_crop(client, db):
    admin = _admin(client, db)
    response = _reference(client, admin, crop_id="crop_does_not_exist")
    assert response.status_code == 400, response.text
    assert "Unknown crop" in response.json()["detail"]["message"]


def test_reference_rejects_unknown_channel(client, db):
    admin = _admin(client, db)
    response = _reference(client, admin, channel="black_market")
    assert response.status_code == 422, response.text


def test_reference_list_filters_and_normalises_grade(client, db):
    admin = _admin(client, db)
    created = _created_reference(client, admin, crop_id="crop_onion", grade="b")
    assert created["grade"] == "B"

    by_crop = client.get("/api/v1/b2c/reference-prices", params={"crop_id": "crop_onion"})
    assert by_crop.status_code == 200
    ids = [item["id"] for item in by_crop.json()["items"]]
    assert created["id"] in ids

    by_grade = client.get(
        "/api/v1/b2c/reference-prices", params={"crop_id": "crop_onion", "grade": "b"}
    )
    assert [item["id"] for item in by_grade.json()["items"]] == [created["id"]]

    by_channel = client.get(
        "/api/v1/b2c/reference-prices",
        params={"crop_id": "crop_onion", "channel": "supermarket"},
    )
    assert by_channel.json()["total"] == 0
    assert by_channel.json()["note"]


def test_deactivated_reference_disappears_from_public_list(client, db):
    admin = _admin(client, db)
    created = _created_reference(client, admin, crop_id="crop_ragi")
    response = client.post(
        f"/api/v1/b2c/reference-prices/{created['id']}/deactivate",
        headers=admin["headers"],
    )
    assert response.status_code == 200, response.text
    assert response.json()["is_active"] is False

    listing = client.get("/api/v1/b2c/reference-prices", params={"crop_id": "crop_ragi"})
    assert created["id"] not in [item["id"] for item in listing.json()["items"]]


def test_deactivate_unknown_reference_returns_404(client, db):
    admin = _admin(client, db)
    response = client.post(
        "/api/v1/b2c/reference-prices/999999/deactivate", headers=admin["headers"]
    )
    assert response.status_code == 404, response.text


def test_reference_creation_requires_authentication(client):
    response = client.post(
        "/api/v1/b2c/reference-prices",
        json={
            "crop_id": "crop_tomato",
            "price_per_kg": 40,
            "source_name": "Anonymous",
            "observed_on": "2026-11-10",
        },
    )
    assert response.status_code in (401, 403), response.text


# --------------------------------------------------------------------------- #
# Selling plans
# --------------------------------------------------------------------------- #
def test_farmer_creates_plan_with_defaults(client, farmer_account):
    listing = _listing(client, farmer_account)
    response = client.put(
        f"/api/v1/b2c/plans/{listing['id']}",
        json={"channel": "farm_gate"},
        headers=farmer_account["headers"],
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["listing_id"] == listing["id"]
    assert body["channel"] == "farm_gate"
    assert body["wastage_pct"] == 0
    assert body["transport_cost_total"] == 0
    assert body["commission_pct"] == 0


def test_plan_upsert_is_idempotent(client, farmer_account):
    listing = _listing(client, farmer_account)
    first = client.put(
        f"/api/v1/b2c/plans/{listing['id']}",
        json={"channel": "local_retailer", "transport_cost_total": 120},
        headers=farmer_account["headers"],
    )
    assert first.status_code == 200
    second = client.put(
        f"/api/v1/b2c/plans/{listing['id']}",
        json={"packaging_cost_per_kg": 3},
        headers=farmer_account["headers"],
    )
    assert second.status_code == 200
    body = second.json()
    # Earlier inputs survive a partial update.
    assert body["channel"] == "local_retailer"
    assert body["transport_cost_total"] == 120
    assert body["packaging_cost_per_kg"] == 3

    fetched = client.get(
        f"/api/v1/b2c/plans/{listing['id']}", headers=farmer_account["headers"]
    )
    assert fetched.status_code == 200
    assert fetched.json()["packaging_cost_per_kg"] == 3


def test_plan_is_absent_until_created(client, farmer_account):
    listing = _listing(client, farmer_account)
    response = client.get(
        f"/api/v1/b2c/plans/{listing['id']}", headers=farmer_account["headers"]
    )
    assert response.status_code == 200, response.text
    assert response.json() is None


def test_plan_is_isolated_between_farmers(client, farmer_account):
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

    assert client.get(f"/api/v1/b2c/plans/{listing['id']}", headers=headers).status_code == 404
    assert (
        client.put(
            f"/api/v1/b2c/plans/{listing['id']}",
            json={"transport_cost_total": 1},
            headers=headers,
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/v1/b2c/plans/{listing['id']}/estimate",
            json={},
            headers=headers,
        ).status_code
        == 404
    )


def test_buyer_cannot_use_farmer_b2c_endpoints(client, buyer_account, farmer_account):
    listing = _listing(client, farmer_account)
    assert (
        client.get("/api/v1/b2c/catalogue", headers=buyer_account["headers"]).status_code == 403
    )
    assert (
        client.get(
            f"/api/v1/b2c/plans/{listing['id']}", headers=buyer_account["headers"]
        ).status_code
        == 403
    )


@pytest.mark.parametrize(
    "payload",
    [
        {"transport_cost_total": -1},
        {"marketing_cost_total": -0.01},
        {"labour_cost_total": -100},
        {"other_cost_total": -5},
        {"packaging_cost_per_kg": -2},
        {"wastage_pct": 100},
        {"wastage_pct": -1},
        {"commission_pct": 100},
        {"commission_pct": -1},
        {"selling_quantity_kg": 0},
        {"expected_retail_price_per_kg": 0},
    ],
)
def test_plan_rejects_invalid_numbers(client, farmer_account, payload):
    listing = _listing(client, farmer_account)
    response = client.put(
        f"/api/v1/b2c/plans/{listing['id']}",
        json=payload,
        headers=farmer_account["headers"],
    )
    assert response.status_code == 422, response.text


def test_plan_rejects_reference_for_another_crop(client, db, farmer_account):
    admin = _admin(client, db)
    reference = _created_reference(client, admin, crop_id="crop_onion")
    listing = _listing(client, farmer_account, crop_id="crop_tomato")
    response = client.put(
        f"/api/v1/b2c/plans/{listing['id']}",
        json={"retail_price_reference_id": reference["id"]},
        headers=farmer_account["headers"],
    )
    assert response.status_code == 400, response.text
    assert "different crop" in response.json()["detail"]["message"]


def test_plan_rejects_inactive_reference(client, db, farmer_account):
    admin = _admin(client, db)
    reference = _created_reference(client, admin, crop_id="crop_tomato")
    client.post(
        f"/api/v1/b2c/reference-prices/{reference['id']}/deactivate",
        headers=admin["headers"],
    )
    listing = _listing(client, farmer_account, crop_id="crop_tomato")
    response = client.put(
        f"/api/v1/b2c/plans/{listing['id']}",
        json={"retail_price_reference_id": reference["id"]},
        headers=farmer_account["headers"],
    )
    assert response.status_code == 400, response.text
    assert "no longer active" in response.json()["detail"]["message"]


def test_plan_rejects_manual_price_and_reference_together(client, db, farmer_account):
    admin = _admin(client, db)
    reference = _created_reference(client, admin, crop_id="crop_tomato")
    listing = _listing(client, farmer_account, crop_id="crop_tomato")
    response = client.put(
        f"/api/v1/b2c/plans/{listing['id']}",
        json={
            "expected_retail_price_per_kg": 45,
            "retail_price_reference_id": reference["id"],
        },
        headers=farmer_account["headers"],
    )
    assert response.status_code == 400, response.text


def test_plan_can_switch_from_manual_price_to_reference(client, db, farmer_account):
    admin = _admin(client, db)
    reference = _created_reference(client, admin, crop_id="crop_tomato")
    listing = _listing(client, farmer_account, crop_id="crop_tomato")
    client.put(
        f"/api/v1/b2c/plans/{listing['id']}",
        json={"expected_retail_price_per_kg": 45},
        headers=farmer_account["headers"],
    )
    switched = client.put(
        f"/api/v1/b2c/plans/{listing['id']}",
        json={
            "expected_retail_price_per_kg": None,
            "retail_price_reference_id": reference["id"],
        },
        headers=farmer_account["headers"],
    )
    assert switched.status_code == 200, switched.text
    body = switched.json()
    assert body["expected_retail_price_per_kg"] is None
    assert body["retail_price_reference_id"] == reference["id"]


# --------------------------------------------------------------------------- #
# Estimates
# --------------------------------------------------------------------------- #
def _plan_and_estimate(client, farmer, listing_id, plan, overrides=None):
    saved = client.put(
        f"/api/v1/b2c/plans/{listing_id}", json=plan, headers=farmer["headers"]
    )
    assert saved.status_code == 200, saved.text
    response = client.post(
        f"/api/v1/b2c/plans/{listing_id}/estimate",
        json=overrides or {},
        headers=farmer["headers"],
    )
    return response


def test_estimate_arithmetic_is_exact(client, farmer_account):
    listing = _listing(client, farmer_account, quantity=100)
    response = _plan_and_estimate(
        client,
        farmer_account,
        listing["id"],
        {
            "channel": "direct_consumer",
            "selling_quantity_kg": 100,
            "expected_retail_price_per_kg": 40,
            "wastage_pct": 10,
            "packaging_cost_per_kg": 2,
            "transport_cost_total": 100,
            "marketing_cost_total": 50,
            "labour_cost_total": 20,
            "other_cost_total": 10,
            "commission_pct": 5,
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    # Q=100, w=10% -> 90 kg sellable; 40/kg -> 3600 gross.
    assert body["sellable_quantity_kg"] == 90
    assert body["gross_revenue"] == 3600
    assert body["packaging_cost"] == 180
    assert body["commission_amount"] == 180
    assert body["fixed_costs"] == 180
    assert body["total_expenses"] == 540
    assert body["net_return"] == 3060
    assert body["net_per_kg"] == 34
    # (180 + 2*90) / (90 * 0.95) = 4.21
    assert body["break_even_price_per_kg"] == 4.21


def test_estimate_quantity_defaults_to_listing_quantity(client, farmer_account):
    listing = _listing(client, farmer_account, quantity=25)
    response = _plan_and_estimate(
        client,
        farmer_account,
        listing["id"],
        {"expected_retail_price_per_kg": 50},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["quantity_kg"] == 25
    assert body["sellable_quantity_kg"] == 25
    assert body["gross_revenue"] == 1250


def test_estimate_without_plan_uses_overrides(client, farmer_account):
    listing = _listing(client, farmer_account, quantity=10)
    response = client.post(
        f"/api/v1/b2c/plans/{listing['id']}/estimate",
        json={"expected_retail_price_per_kg": 30},
        headers=farmer_account["headers"],
    )
    assert response.status_code == 200, response.text
    assert response.json()["gross_revenue"] == 300


def test_estimate_rejects_missing_price(client, farmer_account):
    listing = _listing(client, farmer_account)
    response = client.post(
        f"/api/v1/b2c/plans/{listing['id']}/estimate",
        json={"wastage_pct": 5},
        headers=farmer_account["headers"],
    )
    assert response.status_code == 400, response.text
    assert "No retail price supplied" in response.json()["detail"]["message"]


def test_estimate_rejects_disabling_wastage_guard(client, farmer_account):
    listing = _listing(client, farmer_account)
    response = client.post(
        f"/api/v1/b2c/plans/{listing['id']}/estimate",
        json={"expected_retail_price_per_kg": 30, "wastage_pct": 99.9},
        headers=farmer_account["headers"],
    )
    # 99.9% is accepted by the schema; the sellable remainder must still be > 0.
    assert response.status_code == 200, response.text
    assert response.json()["sellable_quantity_kg"] == 0.1


def test_estimate_uses_verified_reference_and_cites_it(client, db, farmer_account):
    admin = _admin(client, db)
    reference = _created_reference(client, admin, crop_id="crop_tomato", price_per_kg=42)
    listing = _listing(client, farmer_account, crop_id="crop_tomato")
    response = _plan_and_estimate(
        client,
        farmer_account,
        listing["id"],
        {"retail_price_reference_id": reference["id"]},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["retail_price_per_kg"] == 42
    assert body["price_provenance"] == "VERIFIED_REFERENCE"
    assert body["reference_id"] == reference["id"]
    assert body["reference_source_name"] == "Field survey, Kolar market"
    assert body["reference_observed_on"] == "2026-11-10"
    assert "Field survey, Kolar market" in body["price_source_label"]


def test_estimate_labels_user_entered_price(client, farmer_account):
    listing = _listing(client, farmer_account)
    response = _plan_and_estimate(
        client,
        farmer_account,
        listing["id"],
        {"expected_retail_price_per_kg": 33},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["price_provenance"] == "USER_ENTERED"
    assert body["reference_id"] is None
    assert body["price_source_label"] == "Your declared retail price"


def test_estimate_reports_loss_as_negative(client, farmer_account):
    listing = _listing(client, farmer_account, quantity=5)
    response = _plan_and_estimate(
        client,
        farmer_account,
        listing["id"],
        {
            "expected_retail_price_per_kg": 10,
            "transport_cost_total": 500,
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["gross_revenue"] == 50
    assert body["net_return"] == -450
    assert any("loss" in item.lower() for item in body["assumptions"])


def test_estimate_carries_estimate_provenance_and_assumptions(client, farmer_account):
    listing = _listing(client, farmer_account)
    response = _plan_and_estimate(
        client,
        farmer_account,
        listing["id"],
        {"expected_retail_price_per_kg": 30, "wastage_pct": 5},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["provenance"] == "ESTIMATE"
    assert body["disclaimer"]
    assert len(body["assumptions"]) >= 6
    assert body["channel_label"] == "Direct to consumers"


def test_estimate_commission_reduces_net_return(client, farmer_account):
    listing = _listing(client, farmer_account, quantity=10)
    without = _plan_and_estimate(
        client,
        farmer_account,
        listing["id"],
        {"expected_retail_price_per_kg": 100, "commission_pct": 0},
    )
    assert without.status_code == 200
    with_commission = client.post(
        f"/api/v1/b2c/plans/{listing['id']}/estimate",
        json={"commission_pct": 10},
        headers=farmer_account["headers"],
    )
    assert with_commission.status_code == 200
    assert with_commission.json()["commission_amount"] == 100
    assert with_commission.json()["net_return"] == without.json()["net_return"] - 100


# --------------------------------------------------------------------------- #
# Catalogue
# --------------------------------------------------------------------------- #
def test_catalogue_lists_only_own_listings(client, farmer_account):
    mine = _listing(client, farmer_account, crop_id="crop_tomato")

    stranger = client.post(
        "/api/v1/auth/register/farmer",
        json={
            "email": f"farmer_{uuid.uuid4().hex[:8]}@example.com",
            "password": "FarmerPass1",
            "full_name": "Stranger",
            "state": "Karnataka",
            "district": "Kolar",
            "crop_ids": ["crop_tomato"],
        },
    )
    assert stranger.status_code == 201
    stranger_headers = {"Authorization": f"Bearer {stranger.json()['access_token']}"}
    theirs = _listing(client, {"headers": stranger_headers}, crop_id="crop_tomato")

    response = client.get("/api/v1/b2c/catalogue", headers=farmer_account["headers"])
    assert response.status_code == 200, response.text
    body = response.json()
    ids = [item["listing_id"] for item in body["items"]]
    assert mine["id"] in ids
    assert theirs["id"] not in ids
    assert body["total"] == len(body["items"])


def test_catalogue_entry_returns_references_and_plan(client, db, farmer_account):
    admin = _admin(client, db)
    reference = _created_reference(client, admin, crop_id="crop_tomato")
    listing = _listing(client, farmer_account, crop_id="crop_tomato")
    client.put(
        f"/api/v1/b2c/plans/{listing['id']}",
        json={"expected_retail_price_per_kg": 40},
        headers=farmer_account["headers"],
    )
    response = client.get(
        f"/api/v1/b2c/catalogue/{listing['id']}", headers=farmer_account["headers"]
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["listing_code"] == listing["listing_code"]
    assert body["plan"]["expected_retail_price_per_kg"] == 40
    assert reference["id"] in [item["id"] for item in body["references"]]
    assert body["note"] is None


def test_catalogue_notes_missing_references(client, farmer_account):
    listing = _listing(client, farmer_account, crop_id="crop_ragi", grade="B")
    response = client.get(
        f"/api/v1/b2c/catalogue/{listing['id']}", headers=farmer_account["headers"]
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["references"] == []
    assert "does not generate or estimate retail prices" in body["note"]


def test_catalogue_entry_for_other_farmer_is_404(client, farmer_account):
    response = client.get(
        "/api/v1/b2c/catalogue/999999", headers=farmer_account["headers"]
    )
    assert response.status_code == 404, response.text
