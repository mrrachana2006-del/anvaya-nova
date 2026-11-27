"""Tests for quality analysis persistence."""
from __future__ import annotations

import io
import json

from fastapi.testclient import TestClient


def _tiny_png() -> bytes:
    # 1x1 white PNG
    import base64
    return base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+ip1sAAAAASUVORK5CYII="
    )


def test_save_and_list_analysis(client: TestClient, farmer_account):
    headers = farmer_account["headers"]
    vision_result = {
        "status": "success",
        "pipeline_version": "1.0.0",
        "batch_summary": {
            "total_detected": 2,
            "fresh_count": 2,
            "rotten_count": 0,
            "grade_a_count": 2,
            "grade_b_count": 0,
            "grade_c_count": 0,
            "reject_count": 0,
            "marketable_recovery_percentage": 100.0,
            "cull_percentage": 0.0,
        },
        "specimens": [
            {
                "specimen_id": 1,
                "bbox": [1, 2, 10, 12],
                "detection_confidence": 0.9,
                "freshness": "fresh",
                "freshness_confidence": 0.95,
                "grade": "A",
                "grade_confidence": 0.9,
                "grade_distribution": {"A": 0.9, "B": 0.05, "C": 0.05},
                "defect_type": "none",
            }
        ],
        "provenance": {"detector_model": "YOLO11n", "grading_standard_id": "std_agmark_official_2004"},
        "image_metadata": {"original_width": 100, "original_height": 100, "format": "PNG", "file_size_kb": 1},
        "disclaimers": {"note": "experimental"},
    }
    payload = {
        "crop_id": "crop_tomato",
        "grading_standard_id": "std_agmark_official_2004",
        "vision_result": vision_result,
    }
    files = {"file": ("t.png", _tiny_png(), "image/png")}
    data = {"payload": json.dumps(payload)}
    resp = client.post("/api/v1/quality/analyses", data=data, files=files, headers=headers)
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["detected_count"] == 2
    assert body["grade_a_count"] == 2
    assert len(body["specimens"]) == 1

    # list
    resp2 = client.get("/api/v1/quality/analyses", headers=headers)
    assert resp2.status_code == 200
    assert resp2.json()["total"] >= 1

    # detail
    aid = body["id"]
    resp3 = client.get(f"/api/v1/quality/analyses/{aid}", headers=headers)
    assert resp3.status_code == 200
    assert resp3.json()["analysis_code"] == body["analysis_code"]


def test_quality_requires_farmer(client: TestClient, buyer_account):
    headers = buyer_account["headers"]
    payload = {"crop_id": "crop_tomato", "grading_standard_id": "x", "vision_result": {"batch_summary": {}}}
    data = {"payload": json.dumps(payload)}
    files = {"file": ("t.png", _tiny_png(), "image/png")}
    resp = client.post("/api/v1/quality/analyses", data=data, files=files, headers=headers)
    assert resp.status_code == 403


def test_invalid_image_type_rejected(client: TestClient, farmer_account):
    headers = farmer_account["headers"]
    payload = {"crop_id": "crop_tomato", "grading_standard_id": "x", "vision_result": {"batch_summary": {}}}
    data = {"payload": json.dumps(payload)}
    files = {"file": ("t.txt", b"hello", "text/plain")}
    resp = client.post("/api/v1/quality/analyses", data=data, files=files, headers=headers)
    assert resp.status_code == 400


def test_cross_farmer_access_denied(client: TestClient, farmer_account):
    headers = farmer_account["headers"]
    vision_result = {"status": "success", "batch_summary": {"total_detected": 1, "fresh_count": 1, "rotten_count": 0,
        "grade_a_count": 1, "grade_b_count": 0, "grade_c_count": 0, "reject_count": 0,
        "marketable_recovery_percentage": 100.0, "cull_percentage": 0.0}, "specimens": [], "provenance": {},
        "image_metadata": {}, "disclaimers": {}}
    payload = {"crop_id": "crop_tomato", "grading_standard_id": "x", "vision_result": vision_result}
    files = {"file": ("t.png", _tiny_png(), "image/png")}
    data = {"payload": json.dumps(payload)}
    resp = client.post("/api/v1/quality/analyses", data=data, files=files, headers=headers)
    assert resp.status_code == 201
    aid = resp.json()["id"]

    import uuid
    email2 = f"farmer2_{uuid.uuid4().hex[:8]}@example.com"
    r2 = client.post("/api/v1/auth/register/farmer", json={"email": email2, "password": "FarmerPass1",
        "full_name": "F2", "state": "Karnataka", "district": "Kolar", "crop_ids": ["crop_tomato"]})
    assert r2.status_code == 201
    headers2 = {"Authorization": f"Bearer {r2.json()['access_token']}"}

    assert client.get(f"/api/v1/quality/analyses/{aid}", headers=headers2).status_code == 404
    assert client.get(f"/api/v1/quality/analyses/{aid}/report.pdf", headers=headers2).status_code == 404


def test_unauthenticated_report_blocked(client: TestClient):
    r = client.get("/api/v1/quality/analyses/1/report.pdf")
    assert r.status_code in (401, 403)