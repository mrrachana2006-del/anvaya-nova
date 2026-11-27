"""Phase 1 â€” data provenance framework."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import uuid
import pytest


@pytest.fixture
def admin_headers(client, db):
    from backend.app.core.security import hash_password
    from backend.app.database.domain.enums import UserRole
    from backend.app.database.domain.identity import User

    email = f"prov_admin_{uuid.uuid4().hex[:8]}@example.com"
    user = User(
        email=email,
        password_hash=hash_password("AdminPass1"),
        role=UserRole.ADMIN,
        full_name="Provenance Admin",
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    login = client.post(
        "/api/v1/auth/login", json={"email": email, "password": "AdminPass1"}
    )
    assert login.status_code == 200, login.text
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_statuses_endpoint(client):
    response = client.get("/api/v1/provenance/statuses")
    assert response.status_code == 200
    values = {s["value"] for s in response.json()["statuses"]}
    expected = {
        "VERIFIED_OFFICIAL", "VERIFIED_RESEARCH", "REAL_TIME", "LATEST_AVAILABLE",
        "FARMER_ENTERED", "USER_ENTERED", "EXPERT_VERIFIED", "ESTIMATE",
        "DEMONSTRATION", "PENDING_VERIFICATION", "STALE",
    }
    assert expected.issubset(values)


def test_invalid_status_rejected(client, admin_headers):
    response = client.post(
        "/api/v1/provenance/metadata",
        json={"entity_type": "market", "entity_id": "1", "verification_status": "MADE_UP"},
        headers=admin_headers,
    )
    assert response.status_code == 422


def test_farmer_cannot_write_provenance(client, farmer_account):
    response = client.post(
        "/api/v1/provenance/metadata",
        json={"entity_type": "market", "entity_id": "1", "verification_status": "STALE"},
        headers=farmer_account["headers"],
    )
    assert response.status_code == 403


def test_admin_upsert_and_read(client, admin_headers, farmer_account):
    payload = {
        "entity_type": "market",
        "entity_id": "phase1-test",
        "source_name": "Agmarknet",
        "source_url": "https://api.data.gov.in/resource/test",
        "observed_at": "2026-11-18T00:00:00",
        "verification_status": "LATEST_AVAILABLE",
        "data_origin": "official_api",
    }
    created = client.post(
        "/api/v1/provenance/metadata", json=payload, headers=admin_headers
    )
    assert created.status_code == 200, created.text
    assert created.json()["verification_status"] == "LATEST_AVAILABLE"

    read = client.get(
        "/api/v1/provenance/metadata/market/phase1-test", headers=farmer_account["headers"]
    )
    assert read.status_code == 200
    assert read.json()["source_name"] == "Agmarknet"

    # update same entity
    payload["verification_status"] = "STALE"
    updated = client.post(
        "/api/v1/provenance/metadata", json=payload, headers=admin_headers
    )
    assert updated.status_code == 200
    assert updated.json()["id"] == created.json()["id"]


def test_missing_metadata_returns_404(client, farmer_account):
    response = client.get(
        "/api/v1/provenance/metadata/market/does-not-exist", headers=farmer_account["headers"]
    )
    assert response.status_code == 404


def test_freshness_classification():
    from backend.app.services.provenance_service import classify_freshness

    now = datetime(2026, 11, 18, tzinfo=timezone.utc)
    assert classify_freshness(None, "market", now) == "PENDING_VERIFICATION"
    assert classify_freshness(now - timedelta(days=2), "market", now) == "LATEST_AVAILABLE"
    assert classify_freshness(now - timedelta(days=30), "market", now) == "STALE"


def test_unauthenticated_read_rejected(client):
    response = client.get("/api/v1/provenance/metadata/market/1")
    assert response.status_code in (401, 403)
