"""Phase 3 â€” crop knowledge base tests."""
import pytest

CROPS = [
    "crop_wheat", "crop_rice", "crop_maize", "crop_ragi", "crop_tomato",
    "crop_potato", "crop_onion", "crop_ginger", "crop_mango", "crop_banana", "crop_apple",
]
SECTIONS = ["crop_information", "harvesting", "quality_assessment", "sorting_grading",
            "post_harvest_handling", "storage", "value_addition"]


def test_all_crop_knowledge_records_exist(client):
    for cid in CROPS:
        resp = client.get(f"/api/v1/crops/knowledge/{cid}")
        assert resp.status_code == 200, (cid, resp.text)
        body = resp.json()
        assert body["crop_id"] == cid
        for s in SECTIONS:
            assert s in body
            assert body[s]["verification_status"]


def test_unknown_crop_returns_404(client):
    resp = client.get("/api/v1/crops/knowledge/crop_unknown")
    assert resp.status_code == 404


def test_coverage_endpoint(client):
    resp = client.get("/api/v1/crops/knowledge/coverage")
    assert resp.status_code == 200
    body = resp.json()
    assert len(body) == 11
    for item in body:
        assert len(item["sections"]) == 7


def test_no_fabricated_numerical_storage_for_non_tomato(client):
    for cid in [c for c in CROPS if c != "crop_tomato"]:
        resp = client.get(f"/api/v1/crops/knowledge/{cid}").json()
        storage = resp["storage"]
        assert storage["temperature_c"] is None
        assert storage["relative_humidity_pct"] is None
        assert storage["storage_duration_days"] is None
        assert storage["verification_status"] == "PENDING_VERIFICATION"


def test_tomato_storage_has_provenance(client):
    resp = client.get("/api/v1/crops/knowledge/crop_tomato").json()
    assert resp["storage"]["verification_status"] in ("VERIFIED_RESEARCH", "VERIFIED_OFFICIAL")
    assert resp["storage"]["numerical_parameters"]
    for p in resp["storage"]["numerical_parameters"]:
        assert p["source"]
        assert p["unit"]


def test_grade_distinction_present(client):
    for cid in CROPS:
        body = client.get(f"/api/v1/crops/knowledge/{cid}").json()
        gd = body["sorting_grading"]["grade_distinction"]
        assert "experimental_ai" in gd
        assert "officially_certified" in gd
        assert "AGMARK" in gd["officially_certified"]
