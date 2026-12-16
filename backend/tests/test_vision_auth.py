"""
SEC-01: vision inference authentication and request protection.

Anonymous callers must receive 401, buyers/admins 403, and farmers the unchanged inference
response. Oversized and non-image payloads must be rejected without running detection.
"""
from __future__ import annotations

import io
import uuid
from types import SimpleNamespace

import pytest
from fastapi import HTTPException, UploadFile
from PIL import Image

from backend.app.core.security import hash_password
from backend.app.database.domain.enums import UserRole
from backend.app.database.domain.identity import User
from backend.app.routes.vision import run_vision_inference
from backend.app.services.vision_service import MAX_IMAGE_BYTES

VISION_URL = "/api/v1/vision/inference"


def _jpeg(width: int = 400, height: int = 400, color: tuple = (128, 128, 128)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (width, height), color=color).save(buf, format="JPEG", quality=90)
    return buf.getvalue()


def _post(client, content: bytes, headers: dict | None = None, content_type: str = "image/jpeg"):
    return client.post(
        VISION_URL,
        files={"file": ("harvest.jpg", content, content_type)},
        data={
            "crop_id": "crop_tomato",
            "grading_standard_id": "agmark_tomato_2008",
            "confidence_threshold": "0.40",
        },
        headers=headers or {},
    )


def _upload(content: bytes | None = None) -> UploadFile:
    return UploadFile(
        file=io.BytesIO(content if content is not None else _jpeg()),
        filename="harvest.jpg",
    )


@pytest.fixture()
def admin_account(db, client):
    admin = User(
        email=f"vision_admin_{uuid.uuid4().hex[:8]}@example.com",
        password_hash=hash_password("AdminPass1"),
        role=UserRole.ADMIN,
        full_name="Vision Admin",
        is_active=True,
        is_verified=True,
    )
    db.add(admin)
    db.commit()
    db.refresh(admin)

    response = client.post(
        "/api/v1/auth/login",
        json={"email": admin.email, "password": "AdminPass1"},
    )
    assert response.status_code == 200, response.text
    token = response.json()["access_token"]
    return {"user": admin, "headers": {"Authorization": f"Bearer {token}"}}


def test_vision_inference_requires_auth(client):
    """Anonymous requests are rejected before any inference work."""
    response = _post(client, _jpeg())
    assert response.status_code == 401


def test_vision_inference_rejects_buyer(client, buyer_account):
    response = _post(client, _jpeg(), headers=buyer_account["headers"])
    assert response.status_code == 403


def test_vision_inference_rejects_admin(client, admin_account):
    response = _post(client, _jpeg(), headers=admin_account["headers"])
    assert response.status_code == 403


def test_vision_inference_allows_farmer(client, farmer_account):
    """A farmer receives the existing successful response shape."""
    response = _post(client, _jpeg(), headers=farmer_account["headers"])
    assert response.status_code == 200, response.text

    body = response.json()
    assert body["status"] == "success"
    assert body["batch_summary"]["total_detected"] == 0
    assert body["specimens"] == []
    assert set(body) == {
        "status",
        "pipeline_version",
        "provenance",
        "image_metadata",
        "batch_summary",
        "specimens",
        "disclaimers",
    }


def test_vision_oversized_upload_rejected_before_inference(client, farmer_account, monkeypatch):
    """The configured limit rejects the upload before the pipeline is even resolved."""
    invoked = {"pipeline": False}

    def _pipeline_must_not_run():
        invoked["pipeline"] = True
        raise AssertionError("inference pipeline must not be invoked for an oversized upload")

    monkeypatch.setattr("backend.app.routes.vision.get_vision_pipeline", _pipeline_must_not_run)

    oversized = b"0" * (MAX_IMAGE_BYTES + 1)
    response = _post(client, oversized, headers=farmer_account["headers"])

    # PERF-06: the ASGI middleware rejects the declared oversized body with 413 before
    # multipart parsing, so the route-level 400 fallback is not reached over HTTP.
    assert response.status_code == 413
    assert "maximum allowed size" in response.json()["detail"]["message"].lower()
    assert invoked["pipeline"] is False


def test_vision_invalid_content_type_rejected(client, farmer_account):
    """Non-image payloads declaring a non-image content type are rejected."""
    response = _post(
        client,
        b"this is not an image",
        headers=farmer_account["headers"],
        content_type="text/plain",
    )
    assert response.status_code == 400
    assert "not a valid or readable image" in response.json()["detail"].lower()


def test_vision_direct_invocation_requires_authenticated_farmer():
    """Direct calls without a principal fail closed instead of running inference."""
    with pytest.raises(HTTPException) as exc_info:
        run_vision_inference(user=None, file=_upload())

    assert exc_info.value.status_code == 401


def test_vision_direct_invocation_has_no_default_principal():
    """The endpoint signature must not regain a fail-open ``user=None`` default."""
    with pytest.raises(TypeError):
        run_vision_inference(file=_upload())


@pytest.mark.parametrize("role", [UserRole.BUYER, UserRole.ADMIN])
def test_vision_direct_invocation_rejects_non_farmer(role):
    with pytest.raises(HTTPException) as exc_info:
        run_vision_inference(
            user=SimpleNamespace(role=role, is_active=True),
            file=_upload(),
        )

    assert exc_info.value.status_code == 403


def test_vision_direct_invocation_rejects_inactive_farmer():
    with pytest.raises(HTTPException) as exc_info:
        run_vision_inference(
            user=SimpleNamespace(role=UserRole.FARMER, is_active=False),
            file=_upload(),
        )

    assert exc_info.value.status_code == 403


def test_vision_direct_invocation_allows_authenticated_farmer(monkeypatch):
    """An explicit authenticated farmer can still use the direct-call path."""
    class _Pipeline:
        def analyze_image(self, **kwargs):
            return {"status": "success"}

    monkeypatch.setattr("backend.app.routes.vision.get_vision_pipeline", lambda: _Pipeline())

    result = run_vision_inference(
        user=SimpleNamespace(role=UserRole.FARMER, is_active=True),
        file=_upload(),
    )

    assert result == {"status": "success"}
