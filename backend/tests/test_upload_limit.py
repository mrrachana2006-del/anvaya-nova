"""PERF-06: upload resource protection.

Covers the pure-ASGI size-limit middleware, the shared ``MAX_UPLOAD_BYTES`` limit on both
upload endpoints, rejection before inference/persistence, and CORS/ordinary request safety.
"""
from __future__ import annotations

import base64
import io
import json

from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse
from fastapi.testclient import TestClient
from PIL import Image

from backend.app.config import settings
from backend.app.database.domain.agriculture import QualityAnalysis
from backend.app.middleware import UploadSizeLimitMiddleware

VISION_URL = "/api/v1/vision/inference"
QUALITY_URL = "/api/v1/quality/analyses"
BOUNDARY = "----anvaya-perf06-boundary"


def _jpeg(width: int = 400, height: int = 400, color: tuple = (128, 128, 128)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (width, height), color=color).save(buf, format="JPEG", quality=90)
    return buf.getvalue()


def _tiny_png() -> bytes:
    # 1x1 white PNG; quality persistence does not enforce the vision 224x224 minimum.
    return base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+ip1sAAAAASUVORK5CYII="
    )


def _quality_payload() -> dict:
    return {
        "crop_id": "crop_tomato",
        "grading_standard_id": "agmark_tomato_2008",
        "vision_result": {
            "status": "success",
            "batch_summary": {},
            "specimens": [],
            "provenance": {},
            "image_metadata": {},
            "disclaimers": {},
        },
    }


def _oversized_bytes() -> bytes:
    return b"0" * (settings.MAX_UPLOAD_BYTES + 1024)


def _media_snapshot() -> set[str]:
    root = settings.MEDIA_DIR
    if not root.exists():
        return set()
    return {str(path) for path in root.rglob("*") if path.is_file()}


def _chunked_multipart(payload: dict, total_file_bytes: int, chunk_size: int = 512 * 1024):
    """Yield a valid multipart body in chunks without materialising the whole body."""
    head = (
        f"--{BOUNDARY}\r\n"
        'Content-Disposition: form-data; name="payload"\r\n'
        "Content-Type: application/json\r\n\r\n"
        f"{json.dumps(payload)}\r\n"
        f"--{BOUNDARY}\r\n"
        'Content-Disposition: form-data; name="file"; filename="big.png"\r\n'
        "Content-Type: image/png\r\n\r\n"
    ).encode()
    yield head
    chunk = b"0" * chunk_size
    sent = 0
    while sent < total_file_bytes:
        yield chunk
        sent += len(chunk)
    yield f"\r\n--{BOUNDARY}--\r\n".encode()


def _chunked_headers(extra: dict | None = None) -> dict:
    headers = {"Content-Type": f"multipart/form-data; boundary={BOUNDARY}"}
    if extra:
        headers.update(extra)
    return headers


def _local_app(limit: int) -> FastAPI:
    app = FastAPI()
    app.add_middleware(UploadSizeLimitMiddleware, max_upload_bytes=limit)
    app.state.received_chunks = []

    @app.post("/echo")
    async def echo(request: Request):
        async for chunk in request.stream():
            app.state.received_chunks.append(len(chunk))
        return {
            "received": sum(app.state.received_chunks),
            "chunks": len(app.state.received_chunks),
        }

    @app.get("/stream")
    def stream():
        return StreamingResponse(iter([b"a", b"b", b"c"]), media_type="text/plain")

    return app


# ---------------------------------------------------------------------------
# Middleware unit behaviour
# ---------------------------------------------------------------------------

def test_middleware_rejects_declared_content_length():
    app = _local_app(16)
    with TestClient(app) as client:
        response = client.post("/echo", content=b"x" * 17)

    assert response.status_code == 413
    assert response.json()["detail"]["code"] == "payload_too_large"
    assert app.state.received_chunks == []


def test_middleware_allows_body_within_limit():
    app = _local_app(16)
    with TestClient(app) as client:
        response = client.post("/echo", content=b"x" * 16)

    assert response.status_code == 200
    body = response.json()
    assert body["received"] == 16
    assert body["chunks"] >= 1


def test_middleware_rejects_streamed_body_without_buffering_it_all():
    app = _local_app(16)
    chunks = [b"x" * 8] * 100

    with TestClient(app) as client:
        response = client.post("/echo", content=iter(chunks))

    assert response.status_code == 413
    assert sum(app.state.received_chunks) <= 16


def test_middleware_preserves_streaming_responses():
    app = _local_app(1024)
    with TestClient(app) as client:
        response = client.get("/stream")

    assert response.status_code == 200
    assert response.text == "abc"


# ---------------------------------------------------------------------------
# Endpoint-level protection
# ---------------------------------------------------------------------------

def test_vision_oversized_content_length_is_rejected_before_parsing(
    client, farmer_account, monkeypatch
):
    from starlette.formparsers import MultiPartParser

    parsed = {"called": False}
    original_parse = MultiPartParser.parse

    async def _spy(self):
        parsed["called"] = True
        return await original_parse(self)

    monkeypatch.setattr(MultiPartParser, "parse", _spy)

    response = client.post(
        VISION_URL,
        files={"file": ("big.jpg", _oversized_bytes(), "image/jpeg")},
        headers=farmer_account["headers"],
    )

    assert response.status_code == 413
    assert response.json()["detail"]["code"] == "payload_too_large"
    assert parsed["called"] is False


def test_vision_oversized_chunked_request_is_rejected(client, farmer_account, monkeypatch):
    invoked = {"pipeline": False}

    def _pipeline_must_not_run():
        invoked["pipeline"] = True
        raise AssertionError("inference pipeline must not run for an oversized upload")

    monkeypatch.setattr("backend.app.routes.vision.get_vision_pipeline", _pipeline_must_not_run)

    body = _chunked_multipart(
        {"crop_id": "crop_tomato"},
        total_file_bytes=settings.MAX_UPLOAD_BYTES + 1024,
    )
    response = client.post(
        VISION_URL,
        content=body,
        headers=_chunked_headers(farmer_account["headers"]),
    )

    assert response.status_code == 413
    assert response.json()["detail"]["code"] == "payload_too_large"
    assert invoked["pipeline"] is False


def test_quality_oversized_content_length_writes_nothing(client, farmer_account, db):
    before_count = db.query(QualityAnalysis).count()
    before_files = _media_snapshot()

    response = client.post(
        QUALITY_URL,
        data={"payload": json.dumps(_quality_payload())},
        files={"file": ("big.png", _oversized_bytes(), "image/png")},
        headers=farmer_account["headers"],
    )

    assert response.status_code == 413
    db.rollback()
    assert db.query(QualityAnalysis).count() == before_count
    assert _media_snapshot() == before_files


def test_quality_oversized_chunked_request_writes_nothing(client, farmer_account, db):
    before_count = db.query(QualityAnalysis).count()
    before_files = _media_snapshot()

    body = _chunked_multipart(
        _quality_payload(),
        total_file_bytes=settings.MAX_UPLOAD_BYTES + 1024,
    )
    response = client.post(
        QUALITY_URL,
        content=body,
        headers=_chunked_headers(farmer_account["headers"]),
    )

    assert response.status_code == 413
    db.rollback()
    assert db.query(QualityAnalysis).count() == before_count
    assert _media_snapshot() == before_files


def test_valid_uploads_within_limit_still_work(client, farmer_account):
    vision = client.post(
        VISION_URL,
        files={"file": ("ok.jpg", _jpeg(), "image/jpeg")},
        headers=farmer_account["headers"],
    )
    assert vision.status_code == 200, vision.text

    quality = client.post(
        QUALITY_URL,
        data={"payload": json.dumps(_quality_payload())},
        files={"file": ("ok.png", _tiny_png(), "image/png")},
        headers=farmer_account["headers"],
    )
    assert quality.status_code == 201, quality.text


def test_invalid_image_and_dimension_validation_remain(client, farmer_account):
    invalid = client.post(
        VISION_URL,
        files={"file": ("bad.jpg", b"not an image", "image/jpeg")},
        headers=farmer_account["headers"],
    )
    assert invalid.status_code == 400
    assert "not a valid or readable image" in invalid.json()["detail"].lower()

    undersized = client.post(
        VISION_URL,
        files={"file": ("small.jpg", _jpeg(100, 100), "image/jpeg")},
        headers=farmer_account["headers"],
    )
    assert undersized.status_code == 400
    assert "too low" in undersized.json()["detail"].lower()


def test_ordinary_requests_and_cors_still_work(client, farmer_account):
    health = client.get("/api/v1/health")
    assert health.status_code == 200

    preflight = client.options(
        VISION_URL,
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert preflight.status_code in (200, 204)
    assert preflight.headers.get("access-control-allow-origin") == "http://localhost:5173"

    oversized = client.post(
        VISION_URL,
        files={"file": ("big.jpg", _oversized_bytes(), "image/jpeg")},
        headers={**farmer_account["headers"], "Origin": "http://localhost:5173"},
    )
    assert oversized.status_code == 413
    assert oversized.headers.get("access-control-allow-origin") == "http://localhost:5173"
