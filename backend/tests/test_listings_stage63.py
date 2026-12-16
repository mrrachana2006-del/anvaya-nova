"""Stage 6.3 farmer produce listing lifecycle, validation and discovery tests."""
from __future__ import annotations

import base64
import json
import uuid
from datetime import date, timedelta

import pytest

from backend.app.database.domain.agriculture import ProduceListing, QualityAnalysis
from backend.app.database.domain.enums import AnalysisSource, AnalysisStatus
from backend.app.database.domain.identity import FarmerProfile


def _tiny_png() -> bytes:
    return base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+ip1sAAAAASUVORK5CYII="
    )


def _register_farmer(client):
    email = f"farmer_{uuid.uuid4().hex[:8]}@example.com"
    response = client.post(
        "/api/v1/auth/register/farmer",
        json={
            "email": email,
            "password": "FarmerPass1",
            "full_name": "Listing Farmer",
            "phone": None,
            "state": "Karnataka",
            "district": "Kolar",
            "crop_ids": ["crop_tomato"],
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    return {
        "token": body["access_token"],
        "user": body["user"],
        "headers": {"Authorization": f"Bearer {body['access_token']}"},
    }


def _listing_payload(**overrides):
    payload = {
        "title": "Fresh tomato lot",
        "crop_id": "crop_tomato",
        "variety": "Roma",
        "quantity": 2,
        "unit": "quintal",
        "grade": "A",
        "freshness": "Fresh",
        "harvest_date": (date.today() - timedelta(days=2)).isoformat(),
        "available_from": date.today().isoformat(),
        "available_until": (date.today() + timedelta(days=10)).isoformat(),
        "price_original": 2800,
        "price_unit": "INR_per_quintal",
        "state": "Karnataka",
        "district": "Kolar",
        "village": "Vemgal",
        "collection_location": "Farm gate, Vemgal",
        "description": "Hand-picked, graded at the farm.",
    }
    payload.update(overrides)
    return payload


def _create(client, headers, **overrides):
    response = client.post("/api/v1/listings", json=_listing_payload(**overrides), headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def _create_draft(client, headers, **overrides):
    overrides.setdefault("status", "draft")
    payload = _listing_payload(**overrides)
    payload["status"] = "draft"
    response = client.post("/api/v1/listings/drafts", json=payload, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def _quality_analysis(db, user_id: int, crop_id: str = "crop_tomato", code: str | None = None) -> QualityAnalysis:
    farmer = db.query(FarmerProfile).filter(FarmerProfile.user_id == user_id).first()
    assert farmer is not None
    analysis = QualityAnalysis(
        analysis_code=code or f"QA-{uuid.uuid4().hex[:12].upper()}",
        farmer_id=farmer.id,
        crop_id=crop_id,
        source=AnalysisSource.AI_TOMATO,
        status=AnalysisStatus.COMPLETED,
        detection_count=2,
        grade_a_count=2,
        grade_b_count=0,
        grade_c_count=0,
        reject_count=0,
        freshness_index=95.0,
        payload_json=json.dumps(
            {
                "batch_summary": {
                    "total_detected": 2,
                    "fresh_count": 2,
                    "rotten_count": 0,
                    "grade_a_count": 2,
                    "marketable_recovery_percentage": 95.0,
                }
            }
        ),
    )
    db.add(analysis)
    db.commit()
    db.refresh(analysis)
    return analysis


# --------------------------------------------------------------------------- #
# Creation, drafts and price/quantity units
# --------------------------------------------------------------------------- #
def test_create_published_listing_normalises_units_and_price(client, farmer_account):
    body = _create(client, farmer_account["headers"])
    assert body["status"] == "published"
    assert body["quantity_kg"] == 200.0
    assert body["quantity"] == 2
    assert body["unit"] == "quintal"
    assert body["price_original"] == 2800
    assert body["price_unit"] == "INR_per_quintal"
    assert body["asking_price_per_kg"] == 28.0
    assert body["published_at"]
    assert body["version"] == 1
    assert body["is_expired"] is False


def test_save_and_edit_draft(client, farmer_account):
    draft = _create_draft(client, farmer_account["headers"])
    assert draft["status"] == "draft"
    assert draft["published_at"] is None

    response = client.patch(
        f"/api/v1/listings/mine/{draft['id']}",
        json={
            "quantity": 3,
            "unit": "tonne",
            "price_original": 25000,
            "price_unit": "INR_per_tonne",
            "version": 1,
        },
        headers=farmer_account["headers"],
    )
    assert response.status_code == 200, response.text
    updated = response.json()
    assert updated["quantity_kg"] == 3000.0
    assert updated["asking_price_per_kg"] == 25.0
    assert updated["version"] == 2

    mine = client.get("/api/v1/listings/mine", headers=farmer_account["headers"]).json()
    assert any(item["id"] == draft["id"] and item["status"] == "draft" for item in mine["items"])


def test_quantity_price_and_date_validation(client, farmer_account):
    headers = farmer_account["headers"]
    # Pydantic-level quantity and price constraints.
    assert client.post(
        "/api/v1/listings",
        json=_listing_payload(quantity=0),
        headers=headers,
    ).status_code == 422
    assert client.post(
        "/api/v1/listings",
        json=_listing_payload(price_original=-1),
        headers=headers,
    ).status_code == 422

    # Explicit unit and INR precision.
    invalid_unit = client.post(
        "/api/v1/listings", json=_listing_payload(unit="bushel"), headers=headers
    )
    assert invalid_unit.status_code == 400
    bad_precision = client.post(
        "/api/v1/listings", json=_listing_payload(price_original=10.999), headers=headers
    )
    assert bad_precision.status_code == 400
    bad_price_unit = client.post(
        "/api/v1/listings", json=_listing_payload(price_unit="USD_per_lb"), headers=headers
    )
    assert bad_price_unit.status_code == 400

    # Dates.
    future_harvest = client.post(
        "/api/v1/listings",
        json=_listing_payload(harvest_date=(date.today() + timedelta(days=3)).isoformat()),
        headers=headers,
    )
    assert future_harvest.status_code == 400
    reversed_dates = client.post(
        "/api/v1/listings",
        json=_listing_payload(
            available_from=(date.today() + timedelta(days=5)).isoformat(),
            available_until=(date.today() + timedelta(days=2)).isoformat(),
        ),
        headers=headers,
    )
    assert reversed_dates.status_code == 400
    past_window = client.post(
        "/api/v1/listings",
        json=_listing_payload(
            available_from=(date.today() - timedelta(days=5)).isoformat(),
            available_until=(date.today() - timedelta(days=1)).isoformat(),
        ),
        headers=headers,
    )
    assert past_window.status_code == 400

    # Unknown commodity.
    unknown_crop = client.post(
        "/api/v1/listings", json=_listing_payload(crop_id="crop_not_registered"), headers=headers
    )
    assert unknown_crop.status_code == 400


# --------------------------------------------------------------------------- #
# Lifecycle, withdrawal and expiry
# --------------------------------------------------------------------------- #
def test_publish_withdraw_and_history(client, farmer_account):
    headers = farmer_account["headers"]
    draft = _create_draft(client, headers)

    published = client.post(
        f"/api/v1/listings/mine/{draft['id']}/publish",
        json={"version": 1, "reason": "Ready for buyers"},
        headers=headers,
    )
    assert published.status_code == 200, published.text
    assert published.json()["status"] == "published"

    # Publishing twice is an invalid transition.
    assert client.post(
        f"/api/v1/listings/mine/{draft['id']}/publish", json={}, headers=headers
    ).status_code == 400

    history = client.get(
        f"/api/v1/listings/mine/{draft['id']}/history", headers=headers
    ).json()
    actions = [event["action"] for event in history["events"]]
    assert actions == ["created", "published"]

    withdrawn = client.post(
        f"/api/v1/listings/mine/{draft['id']}/withdraw",
        json={"version": 2, "reason": "Sold locally"},
        headers=headers,
    )
    assert withdrawn.status_code == 200, withdrawn.text
    assert withdrawn.json()["status"] == "withdrawn"
    assert withdrawn.json()["withdrawn_at"]

    # Withdrawing twice is invalid, and a draft cannot be withdrawn.
    assert client.post(
        f"/api/v1/listings/mine/{draft['id']}/withdraw", json={}, headers=headers
    ).status_code == 400
    another = _create_draft(client, headers)
    assert client.post(
        f"/api/v1/listings/mine/{another['id']}/withdraw", json={}, headers=headers
    ).status_code == 400


def test_expired_listing_leaves_public_discovery(client, farmer_account, db):
    headers = farmer_account["headers"]
    listing = _create(client, headers)
    assert client.get("/api/v1/listings/public").json()["total"] >= 1

    # Simulate the clock moving past the availability window without a scheduler.
    row = db.query(ProduceListing).filter(ProduceListing.id == listing["id"]).first()
    row.available_until = date.today() - timedelta(days=1)
    db.commit()

    public = client.get("/api/v1/listings/public").json()
    assert all(item["id"] != listing["id"] for item in public["items"])
    detail = client.get(f"/api/v1/listings/mine/{listing['id']}", headers=headers).json()
    assert detail["status"] == "expired"
    assert detail["is_expired"] is True
    assert detail["expired_at"]


# --------------------------------------------------------------------------- #
# Public discovery and privacy
# --------------------------------------------------------------------------- #
def test_public_discovery_only_published_and_hides_private_farmer_data(client, farmer_account):
    headers = farmer_account["headers"]
    draft = _create_draft(client, headers)
    published = _create(client, headers)

    response = client.get("/api/v1/listings/public")
    assert response.status_code == 200
    body = response.json()
    ids = [item["id"] for item in body["items"]]
    assert published["id"] in ids
    assert draft["id"] not in ids
    item = next(item for item in body["items"] if item["id"] == published["id"])
    assert "farmer_id" not in item
    assert "listing_code" in item
    assert item["village"] == "Vemgal"
    assert item["available_now"] is True

    # Details endpoint follows the same rule.
    assert client.get(f"/api/v1/listings/public/{published['id']}").status_code == 200
    assert client.get(f"/api/v1/listings/public/{draft['id']}").status_code == 404


# --------------------------------------------------------------------------- #
# Ownership and authentication
# --------------------------------------------------------------------------- #
def test_ownership_and_authentication(client, farmer_account):
    other = _register_farmer(client)
    listing = _create_draft(client, farmer_account["headers"])
    listing_id = listing["id"]

    for method, path in (
        ("get", f"/api/v1/listings/mine/{listing_id}"),
        ("get", f"/api/v1/listings/mine/{listing_id}/history"),
        ("patch", f"/api/v1/listings/mine/{listing_id}"),
        ("post", f"/api/v1/listings/mine/{listing_id}/publish"),
        ("post", f"/api/v1/listings/mine/{listing_id}/withdraw"),
    ):
        if method == "patch":
            response = client.patch(path, json={"quantity": 9}, headers=other["headers"])
        elif method == "post":
            response = client.post(path, json={}, headers=other["headers"])
        else:
            response = client.get(path, headers=other["headers"])
        assert response.status_code == 404, (path, response.text)

    image = client.post(
        f"/api/v1/listings/mine/{listing_id}/images",
        files={"file": ("lot.png", _tiny_png(), "image/png")},
        headers=other["headers"],
    )
    assert image.status_code == 404

    # Unauthenticated writes are rejected; public reads are not.
    assert client.post("/api/v1/listings", json=_listing_payload()).status_code == 401
    assert client.get("/api/v1/listings/mine").status_code == 401
    assert client.get("/api/v1/listings/public").status_code == 200


def test_buyer_cannot_use_farmer_listing_endpoints(client, farmer_account, buyer_account):
    assert client.post(
        "/api/v1/listings", json=_listing_payload(), headers=buyer_account["headers"]
    ).status_code == 403
    assert client.get(
        "/api/v1/listings/mine", headers=buyer_account["headers"]
    ).status_code == 403


# --------------------------------------------------------------------------- #
# Images
# --------------------------------------------------------------------------- #
def test_listing_image_upload_and_removal(client, farmer_account):
    headers = farmer_account["headers"]
    draft = _create_draft(client, headers)

    uploaded = client.post(
        f"/api/v1/listings/mine/{draft['id']}/images",
        files={"file": ("lot.png", _tiny_png(), "image/png")},
        headers=headers,
    )
    assert uploaded.status_code == 200, uploaded.text
    body = uploaded.json()
    assert len(body["image_paths"]) == 1
    assert body["version"] == 2

    invalid = client.post(
        f"/api/v1/listings/mine/{draft['id']}/images",
        files={"file": ("notes.txt", b"hello", "text/plain")},
        headers=headers,
    )
    assert invalid.status_code == 400

    removed = client.delete(
        f"/api/v1/listings/mine/{draft['id']}/images/0", headers=headers
    )
    assert removed.status_code == 200, removed.text
    assert removed.json()["image_paths"] == []
    assert client.delete(
        f"/api/v1/listings/mine/{draft['id']}/images/0", headers=headers
    ).status_code == 400


# --------------------------------------------------------------------------- #
# Quality analysis references
# --------------------------------------------------------------------------- #
def test_quality_reference_must_be_owned_and_match_crop(client, farmer_account, db):
    headers = farmer_account["headers"]
    analysis = _quality_analysis(db, farmer_account["user"]["id"])
    draft = _create_draft(client, headers)

    attached = client.patch(
        f"/api/v1/listings/mine/{draft['id']}",
        json={"quality_analysis_id": analysis.id, "version": 1},
        headers=headers,
    )
    assert attached.status_code == 200, attached.text
    quality = attached.json()["quality"]
    assert quality["analysis_id"] == analysis.id
    assert quality["independently_verified"] is False
    assert "not an independent laboratory" in quality["disclaimer"]
    assert quality["freshness"] == "fresh"

    other = _register_farmer(client)
    other_analysis = _quality_analysis(db, other["user"]["id"], code="QA-OTHER-1")
    other_draft = _create_draft(client, other["headers"])
    rejected = client.patch(
        f"/api/v1/listings/mine/{other_draft['id']}",
        json={"quality_analysis_id": analysis.id, "version": 1},
        headers=other["headers"],
    )
    assert rejected.status_code == 400

    wrong_crop = _quality_analysis(
        db, farmer_account["user"]["id"], crop_id="crop_ragi", code="QA-RAGI-1"
    )
    mismatch = client.patch(
        f"/api/v1/listings/mine/{draft['id']}",
        json={"quality_analysis_id": wrong_crop.id, "version": 2},
        headers=headers,
    )
    assert mismatch.status_code == 400


def test_listing_without_quality_analysis_is_valid(client, farmer_account):
    body = _create(client, farmer_account["headers"], quality_analysis_id=None)
    assert body["quality"] is None
    assert body["quality_analysis_id"] is None


# --------------------------------------------------------------------------- #
# Concurrent edits
# --------------------------------------------------------------------------- #
def test_stale_version_is_rejected(client, farmer_account):
    headers = farmer_account["headers"]
    draft = _create_draft(client, headers)

    first = client.patch(
        f"/api/v1/listings/mine/{draft['id']}",
        json={"description": "First edit", "version": 1},
        headers=headers,
    )
    assert first.status_code == 200, first.text
    assert first.json()["version"] == 2

    stale = client.patch(
        f"/api/v1/listings/mine/{draft['id']}",
        json={"description": "Concurrent edit", "version": 1},
        headers=headers,
    )
    assert stale.status_code == 409
    assert stale.json()["detail"]["code"] == "listing_conflict"

    current = client.get(
        f"/api/v1/listings/mine/{draft['id']}", headers=headers
    ).json()
    assert current["notes"] == "First edit"

    publish = client.post(
        f"/api/v1/listings/mine/{draft['id']}/publish",
        json={"version": 2},
        headers=headers,
    )
    assert publish.status_code == 200, publish.text
