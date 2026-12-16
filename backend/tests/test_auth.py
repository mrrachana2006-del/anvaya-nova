"""
Authentication, authorisation and account-lifecycle tests.
"""
from __future__ import annotations

import uuid

import pytest


def _unique_email(prefix: str = "user") -> str:
    return f"{prefix}_{uuid.uuid4().hex[:10]}@example.com"


# --------------------------------------------------------------------------- #
# Registration
# --------------------------------------------------------------------------- #
def test_register_farmer_returns_tokens_and_profile(client):
    email = _unique_email("farmerreg")
    response = client.post(
        "/api/v1/auth/register/farmer",
        json={
            "email": email,
            "password": "StrongPass1",
            "full_name": "Lakshmi Devi",
            "state": "Karnataka",
            "district": "Kolar",
            "pin_code": "563101",
            "land_area_acres": 3.5,
            "crop_ids": ["crop_tomato"],
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["refresh_token"]
    assert body["user"]["role"] == "farmer"
    assert body["user"]["email"] == email.lower()

    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"})
    assert me.status_code == 200
    profile = me.json()
    assert profile["farmer_profile"]["farmer_code"].startswith("ANVF-")
    assert profile["farmer_profile"]["district"] == "Kolar"
    assert "listing:create" in profile["permissions"]
    assert profile["buyer_profile"] is None


def test_register_rejects_duplicate_email(client):
    email = _unique_email("dupe")
    payload = {"email": email, "password": "StrongPass1", "full_name": "First User"}
    assert client.post("/api/v1/auth/register/farmer", json=payload).status_code == 201
    second = client.post("/api/v1/auth/register/farmer", json=payload)
    assert second.status_code == 409
    assert second.json()["detail"]["code"] == "email_taken"


@pytest.mark.parametrize(
    "password,reason",
    [
        ("short1", "too short"),
        ("alllettersonly", "no digit"),
        ("12345678", "no letter"),
    ],
)
def test_register_enforces_password_policy(client, password, reason):
    response = client.post(
        "/api/v1/auth/register/farmer",
        json={"email": _unique_email("weak"), "password": password, "full_name": "Weak Pass"},
    )
    assert response.status_code == 422, reason


def test_register_rejects_invalid_email_and_phone(client):
    bad_email = client.post(
        "/api/v1/auth/register/farmer",
        json={"email": "not-an-email", "password": "StrongPass1", "full_name": "Bad Email"},
    )
    assert bad_email.status_code == 422

    bad_phone = client.post(
        "/api/v1/auth/register/farmer",
        json={
            "email": _unique_email("badphone"),
            "password": "StrongPass1",
            "full_name": "Bad Phone",
            "phone": "12345",
        },
    )
    assert bad_phone.status_code == 422


def test_register_rejects_unknown_crop(client):
    response = client.post(
        "/api/v1/auth/register/farmer",
        json={
            "email": _unique_email("badcrop"),
            "password": "StrongPass1",
            "full_name": "Bad Crop",
            "crop_ids": ["crop_dragonfruit"],
        },
    )
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "unknown_crop"


def test_register_buyer_is_pending_approval(client):
    email = _unique_email("buyerreg")
    response = client.post(
        "/api/v1/auth/register/buyer",
        json={
            "email": email,
            "password": "BuyerPass1",
            "full_name": "Anita Rao",
            "organization_name": "Sample Agro Processing Pvt Ltd",
            "industry_name": "Sample Kolar Unit",
            "category": "pulp_and_puree",
            "state": "Karnataka",
            "district": "Kolar",
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["user"]["role"] == "buyer"

    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"})
    assert me.status_code == 200
    profile = me.json()["buyer_profile"]
    assert profile["is_approved"] is False
    assert profile["verification"] == "pending"
    assert profile["buyer_code"].startswith("ANVB-")


def test_buyer_registration_rejects_bad_gstin(client):
    response = client.post(
        "/api/v1/auth/register/buyer",
        json={
            "email": _unique_email("badgstin"),
            "password": "BuyerPass1",
            "full_name": "GST Tester",
            "organization_name": "GST Test Pvt Ltd",
            "industry_name": "GST Test Unit",
            "category": "retail_buyer",
            "gstin": "INVALIDGSTIN123",
        },
    )
    assert response.status_code == 422


# --------------------------------------------------------------------------- #
# Login / tokens
# --------------------------------------------------------------------------- #
def test_login_and_wrong_password(client, farmer_account):
    ok = client.post(
        "/api/v1/auth/login",
        json={"email": farmer_account["email"], "password": farmer_account["password"]},
    )
    assert ok.status_code == 200
    assert ok.json()["user"]["id"] == farmer_account["user"]["id"]

    bad = client.post(
        "/api/v1/auth/login",
        json={"email": farmer_account["email"], "password": "WrongPass1"},
    )
    assert bad.status_code == 401
    assert bad.json()["detail"]["code"] == "invalid_credentials"

    unknown = client.post(
        "/api/v1/auth/login",
        json={"email": _unique_email("ghost"), "password": "WrongPass1"},
    )
    assert unknown.status_code == 401
    # Identical message for unknown user and wrong password (no account enumeration).
    assert unknown.json()["detail"]["message"] == bad.json()["detail"]["message"]


def test_me_requires_token(client):
    assert client.get("/api/v1/auth/me").status_code == 401
    assert (
        client.get("/api/v1/auth/me", headers={"Authorization": "Bearer not-a-token"}).status_code
        == 401
    )


def test_refresh_rotates_and_revokes_old_token(client, farmer_account):
    first = client.post(
        "/api/v1/auth/refresh", json={"refresh_token": farmer_account["refresh"]}
    )
    assert first.status_code == 200, first.text
    new_refresh = first.json()["refresh_token"]
    assert new_refresh != farmer_account["refresh"]

    reuse = client.post(
        "/api/v1/auth/refresh", json={"refresh_token": farmer_account["refresh"]}
    )
    assert reuse.status_code == 401
    assert reuse.json()["detail"]["code"] == "refresh_replay"

    # Replay revokes the whole family, so the descendant issued above is no longer usable either.
    descendant = client.post("/api/v1/auth/refresh", json={"refresh_token": new_refresh})
    assert descendant.status_code == 401
    assert descendant.json()["detail"]["code"] == "refresh_replay"


def test_logout_revokes_sessions(client):
    email = _unique_email("logout")
    reg = client.post(
        "/api/v1/auth/register/farmer",
        json={"email": email, "password": "StrongPass1", "full_name": "Logout User"},
    )
    tokens = reg.json()
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    out = client.post(
        "/api/v1/auth/logout",
        headers=headers,
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert out.status_code == 200

    refresh_after = client.post(
        "/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]}
    )
    assert refresh_after.status_code == 401


def test_change_password_invalidates_old_password(client):
    email = _unique_email("pwchange")
    reg = client.post(
        "/api/v1/auth/register/farmer",
        json={"email": email, "password": "StrongPass1", "full_name": "Password User"},
    ).json()
    headers = {"Authorization": f"Bearer {reg['access_token']}"}

    wrong_current = client.patch(
        "/api/v1/auth/me/password",
        headers=headers,
        json={"current_password": "NotMyPass1", "new_password": "NewStrongPass2"},
    )
    assert wrong_current.status_code == 400
    assert wrong_current.json()["detail"]["code"] == "invalid_current_password"

    changed = client.patch(
        "/api/v1/auth/me/password",
        headers=headers,
        json={"current_password": "StrongPass1", "new_password": "NewStrongPass2"},
    )
    assert changed.status_code == 200

    assert (
        client.post(
            "/api/v1/auth/login", json={"email": email, "password": "StrongPass1"}
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/api/v1/auth/login", json={"email": email, "password": "NewStrongPass2"}
        ).status_code
        == 200
    )


def test_password_hash_is_never_returned(client, farmer_account):
    me = client.get("/api/v1/auth/me", headers=farmer_account["headers"]).json()
    serialized = str(me)
    assert "password" not in serialized.lower()
    assert "scrypt$" not in serialized


def test_role_guard_blocks_wrong_role(client):
    """A farmer must not be able to reach buyer-only endpoints."""
    # /buyers/me/profile is buyer-only and implemented in the buyer module.
    email = _unique_email("guard")
    reg = client.post(
        "/api/v1/auth/register/farmer",
        json={"email": email, "password": "StrongPass1", "full_name": "Guard Farmer"},
    ).json()
    headers = {"Authorization": f"Bearer {reg['access_token']}"}
    response = client.get("/api/v1/buyers/me/profile", headers=headers)
    assert response.status_code in (403, 404), response.text
    if response.status_code == 403:
        assert response.json()["detail"]["code"] == "insufficient_role"


def test_cors_preflight_allows_patch(client):
    """The browser must be allowed to send PATCH (password change, profile edits)."""
    response = client.options(
        "/api/v1/auth/me/password",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "PATCH",
            "Access-Control-Request-Headers": "authorization,content-type",
        },
    )
    assert response.status_code == 200, response.text
    allowed = response.headers.get("access-control-allow-methods", "")
    assert "PATCH" in allowed
    assert response.headers.get("access-control-allow-origin") == "http://localhost:3000"
