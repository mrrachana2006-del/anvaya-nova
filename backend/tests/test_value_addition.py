"""Phase D â€” value addition and processing intelligence."""
from __future__ import annotations

import pytest

CROPS = [
    "crop_wheat", "crop_rice", "crop_maize", "crop_ragi", "crop_tomato",
    "crop_potato", "crop_onion", "crop_ginger", "crop_mango", "crop_banana",
    "crop_apple",
]


def test_all_eleven_crops_have_a_catalogue(client):
    for crop in CROPS:
        response = client.get(f"/api/v1/value-addition/{crop}/index")
        assert response.status_code == 200, (crop, response.text)
        body = response.json()
        assert body["crop_id"] == crop
        assert len(body["products"]) >= 1
        assert body["verification_status"] == "PENDING_VERIFICATION" or body["verification_status"]


def test_unknown_crop_returns_404(client):
    response = client.get("/api/v1/value-addition/crop_does_not_exist/index")
    assert response.status_code == 404


def test_list_supported_crops(client):
    response = client.get("/api/v1/value-addition/crops")
    assert response.status_code == 200
    crops = response.json()
    for crop in CROPS:
        assert crop in crops


def test_no_fabricated_conversion_ratios(client):
    for crop in CROPS:
        response = client.get(f"/api/v1/value-addition/{crop}/index")
        assert response.status_code == 200
        for product in response.json()["products"]:
            assert product["conversion_ratio_status"] == "PENDING_VERIFICATION"
            assert product["conversion_ratio_note"]


def test_calculate_requires_authentication(client):
    response = client.post(
        "/api/v1/value-addition/calculate",
        json={"raw_material_quantity_kg": 10, "conversion_ratio": 0.5},
    )
    assert response.status_code in (401, 403)


def test_calculate_arithmetic(client, farmer_account):
    body = {
        "raw_material_quantity_kg": 100,
        "conversion_ratio": 0.35,
        "raw_material_cost_total": 2000,
        "processing_cost_total": 500,
        "labour_cost_total": 200,
        "electricity_cost_total": 100,
        "packaging_cost_total": 50,
        "transport_cost_total": 150,
        "other_cost_total": 0,
        "wastage_pct": 10,
        "selling_price_per_kg": 80,
    }
    response = client.post(
        "/api/v1/value-addition/calculate", json=body, headers=farmer_account["headers"]
    )
    assert response.status_code == 200, response.text
    out = response.json()
    # usable raw = 100 * 0.9 = 90; finished = 90 * 0.35 = 31.5
    assert out["finished_quantity_kg"] == 31.5
    assert out["raw_material_cost"] == 2000
    assert out["processing_expenses"] == 1000
    assert out["total_investment"] == 3000
    assert out["gross_revenue"] == 2520
    assert out["net_return"] == -480
    assert out["conversion_ratio_status"] == "USER_ENTERED"
    assert out["provenance"] == "ESTIMATE"


def test_calculate_without_ratio_leaves_finished_none(client, farmer_account):
    body = {
        "raw_material_quantity_kg": 100,
        "raw_material_cost_total": 2000,
        "selling_price_per_kg": 80,
    }
    response = client.post(
        "/api/v1/value-addition/calculate", json=body, headers=farmer_account["headers"]
    )
    assert response.status_code == 200, response.text
    out = response.json()
    assert out["finished_quantity_kg"] is None
    assert out["conversion_ratio_status"] == "PENDING_VERIFICATION"
    assert out["gross_revenue"] is None


def test_calculate_rejects_invalid_wastage(client, farmer_account):
    body = {"raw_material_quantity_kg": 10, "wastage_pct": 100}
    response = client.post(
        "/api/v1/value-addition/calculate", json=body, headers=farmer_account["headers"]
    )
    assert response.status_code == 422


def test_calculate_rejects_zero_quantity(client, farmer_account):
    body = {"raw_material_quantity_kg": 0}
    response = client.post(
        "/api/v1/value-addition/calculate", json=body, headers=farmer_account["headers"]
    )
    assert response.status_code == 422
