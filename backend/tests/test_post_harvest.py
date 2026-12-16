"""Phase E â€” crop-specific post-harvest management."""
from __future__ import annotations

import pytest

CROPS = [
    "crop_wheat", "crop_rice", "crop_maize", "crop_ragi", "crop_tomato",
    "crop_potato", "crop_onion", "crop_ginger", "crop_mango", "crop_banana",
    "crop_apple",
]


def test_all_eleven_crops_have_storage_guidance(client):
    for crop in CROPS:
        response = client.get(f"/api/v1/post-harvest/{crop}/storage-index")
        assert response.status_code == 200, (crop, response.text)
        body = response.json()
        assert body["crop_id"] == crop
        assert body["harvest_maturity_indicators"]
        assert body["storage_temperature"]


def test_tomato_is_verified_others_pending(client):
    tomato = client.get("/api/v1/post-harvest/crop_tomato/storage-index").json()
    assert tomato["verified_protocol_available"] is True
    assert tomato["verification_status"] == "VERIFIED_RESEARCH"
    wheat = client.get("/api/v1/post-harvest/crop_wheat/storage-index").json()
    assert wheat["verified_protocol_available"] is False
    assert wheat["verification_status"] == "PENDING_VERIFICATION"


def test_unknown_crop_returns_404(client):
    response = client.get("/api/v1/post-harvest/crop_does_not_exist/storage-index")
    assert response.status_code == 404


def test_list_supported_crops(client):
    response = client.get("/api/v1/post-harvest/crops")
    assert response.status_code == 200
    assert len(response.json()) == 11


def test_storage_decision_requires_authentication(client):
    response = client.post(
        "/api/v1/post-harvest/storage-decision",
        json={"quantity_kg": 10, "current_price_per_kg": 30},
    )
    assert response.status_code in (401, 403)


def test_storage_decision_arithmetic(client, farmer_account):
    body = {
        "quantity_kg": 100,
        "current_price_per_kg": 30,
        "storage_duration_days": 7,
        "storage_cost_per_day": 50,
        "wastage_pct": 5,
        "expected_future_price_per_kg": 40,
        "transport_cost": 100,
        "handling_cost": 50,
    }
    response = client.post(
        "/api/v1/post-harvest/storage-decision", json=body, headers=farmer_account["headers"]
    )
    assert response.status_code == 200, response.text
    out = response.json()
    assert out["current_gross_revenue"] == 3000
    assert out["storage_expenses"] == 500
    assert out["saleable_quantity_kg"] == 95
    assert out["expected_future_gross_revenue"] == 3800
    assert out["estimated_net_return"] == 3300
    assert out["provenance"] == "ESTIMATE"


def test_storage_decision_without_future_price(client, farmer_account):
    body = {"quantity_kg": 10, "current_price_per_kg": 30}
    response = client.post(
        "/api/v1/post-harvest/storage-decision", json=body, headers=farmer_account["headers"]
    )
    assert response.status_code == 200, response.text
    out = response.json()
    assert out["expected_future_gross_revenue"] is None
    assert out["estimated_net_return"] is None


def test_storage_decision_rejects_invalid_wastage(client, farmer_account):
    body = {"quantity_kg": 10, "current_price_per_kg": 30, "wastage_pct": 100}
    response = client.post(
        "/api/v1/post-harvest/storage-decision", json=body, headers=farmer_account["headers"]
    )
    assert response.status_code == 422

def test_storage_record_create_and_list(client, farmer_account):
    body = {
        "crop_id": "crop_tomato",
        "quantity_kg": 50,
        "storage_start_date": "2026-11-18",
        "storage_facility": "Cold room",
    }
    response = client.post(
        "/api/v1/post-harvest/storage-records", json=body, headers=farmer_account["headers"]
    )
    assert response.status_code == 201, response.text
    rec = response.json()
    assert rec["crop_id"] == "crop_tomato"
    assert rec["quantity_kg"] == 50

    listing = client.get(
        "/api/v1/post-harvest/storage-records", headers=farmer_account["headers"]
    )
    assert listing.status_code == 200
    body = listing.json()
    assert body["total"] >= 1
    assert any(r["id"] == rec["id"] for r in body["items"])


def test_storage_record_requires_authentication(client):
    response = client.post(
        "/api/v1/post-harvest/storage-records",
        json={"crop_id": "crop_tomato", "quantity_kg": 10, "storage_start_date": "2026-11-18"},
    )
    assert response.status_code in (401, 403)


def test_storage_record_cross_farmer_isolated(client, farmer_account):
    # create as farmer_account
    body = {"crop_id": "crop_tomato", "quantity_kg": 10, "storage_start_date": "2026-11-18"}
    created = client.post(
        "/api/v1/post-harvest/storage-records", json=body, headers=farmer_account["headers"]
    ).json()

    # register another farmer
    import uuid
    email = f"farmer_{uuid.uuid4().hex[:8]}@example.com"
    reg = client.post(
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
    assert reg.status_code == 201, reg.text
    other_headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    # other farmer cannot see the record
    resp = client.get(
        f"/api/v1/post-harvest/storage-records/{created['id']}", headers=other_headers
    )
    assert resp.status_code == 404


def test_storage_inspection(client, farmer_account):
    body = {"crop_id": "crop_tomato", "quantity_kg": 10, "storage_start_date": "2026-11-18"}
    rec = client.post(
        "/api/v1/post-harvest/storage-records", json=body, headers=farmer_account["headers"]
    ).json()
    insp_body = {
        "inspection_date": "2026-11-19",
        "observed_quality": "Good",
        "remaining_quantity_kg": 9,
    }
    resp = client.post(
        f"/api/v1/post-harvest/storage-records/{rec['id']}/inspections",
        json=insp_body,
        headers=farmer_account["headers"],
    )
    assert resp.status_code == 201, resp.text
    assert resp.json()["observed_quality"] == "Good"
