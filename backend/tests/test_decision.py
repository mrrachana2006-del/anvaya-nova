"""Phase F â€” integrated farmer decision support."""
from __future__ import annotations

import pytest


def test_evaluate_scenarios_single_definition():
    import inspect
    from backend.app.services import decision_service
    source = inspect.getsource(decision_service)
    assert source.count("def evaluate_scenarios(") == 1


def test_integrated_requires_authentication(client):
    response = client.post(
        "/api/v1/decision/integrated",
        json={"crop": "Tomato", "quantity_kg": 10},
    )
    assert response.status_code in (401, 403)


def test_integrated_returns_five_options(client, farmer_account):
    body = {
        "crop": "Tomato",
        "quantity_kg": 100,
        "grade": "A",
        "current_market_price": 28,
        "storage_duration_days": 7,
        "storage_cost_per_day": 50,
        "transport_cost": 100,
        "handling_cost": 50,
        "processing_cost_per_kg": 5,
        "processing_conversion_ratio": 0.35,
        "processing_selling_price_per_kg": 80,
        "buyer_offer_price": 30,
        "b2c_price_per_kg": 40,
        "b2c_wastage_pct": 10,
        "b2c_packaging_cost_per_kg": 4,
        "b2c_transport_cost_total": 100,
        "b2c_commission_pct": 5,
        "expected_future_price_per_kg": 35,
    }
    response = client.post(
        "/api/v1/decision/integrated", json=body, headers=farmer_account["headers"]
    )
    assert response.status_code == 200, response.text
    out = response.json()
    assert len(out["options"]) == 5
    options = {o["option"]: o for o in out["options"]}
    assert options["mandi"]["data_status"] == "available"
    assert options["b2c"]["data_status"] == "available"
    assert options["b2b"]["data_status"] == "available"
    assert options["storage"]["data_status"] == "available"
    assert options["value_addition"]["data_status"] == "available"
    assert out["recommendation"] in {o["option"] for o in out["options"]}
    assert out["provenance"] == "ESTIMATE"


def test_integrated_marks_missing_data(client, farmer_account):
    body = {"crop": "Tomato", "quantity_kg": 10, "grade": "A"}
    response = client.post(
        "/api/v1/decision/integrated", json=body, headers=farmer_account["headers"]
    )
    assert response.status_code == 200, response.text
    out = response.json()
    statuses = {o["option"]: o["data_status"] for o in out["options"]}
    assert statuses["mandi"] == "not_enough_data"
    assert statuses["b2c"] == "not_enough_data"
    assert statuses["b2b"] == "not_enough_data"
    assert statuses["storage"] == "not_enough_data"
    assert statuses["value_addition"] == "not_enough_data"
    assert out["recommendation"] == "none"
    assert len(out["missing_data"]) > 0


def test_integrated_no_fabricated_appreciation(client, farmer_account):
    body = {
        "crop": "Tomato",
        "quantity_kg": 10,
        "grade": "A",
        "current_market_price": 20,
        "transport_cost": 5,
    }
    response = client.post(
        "/api/v1/decision/integrated", json=body, headers=farmer_account["headers"]
    )
    assert response.status_code == 200, response.text
    out = response.json()
    mandi = next(o for o in out["options"] if o["option"] == "mandi")
    assert mandi["net_return"] == 10 * 20 - 5
