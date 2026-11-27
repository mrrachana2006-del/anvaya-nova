"""
Milestone 2.5 — Frontend-Backend Integration Test Script
Validates that FastAPI endpoints match TypeScript client schemas and CORS configuration.
"""
import urllib.request
import urllib.error
import json
import subprocess
import time
import sys

BACKEND_URL = "http://127.0.0.1:8000"

def test_integration():
    print("=" * 70)
    print("ANVAYA NOVA — MILESTONE 2.5 INTEGRATION VERIFICATION")
    print("=" * 70)

    # 1. Start uvicorn subprocess if not already running
    print("1. Checking Uvicorn server availability...")
    server_process = None
    try:
        req = urllib.request.Request(f"{BACKEND_URL}/api/v1/health")
        with urllib.request.urlopen(req, timeout=2) as res:
            print("   Backend server is already running.")
    except Exception:
        print("   Starting local Uvicorn process...")
        server_process = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", "8000"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )
        time.sleep(2.5)

    try:
        # Test 1: Health
        print("\nTest 1: GET /api/v1/health")
        req = urllib.request.Request(f"{BACKEND_URL}/api/v1/health", headers={"Origin": "http://localhost:5173"})
        with urllib.request.urlopen(req) as res:
            assert res.status == 200
            cors_hdr = res.headers.get("Access-Control-Allow-Origin")
            body = json.loads(res.read().decode())
            print(f"   Status: {res.status} | CORS: {cors_hdr}")
            print(f"   Service: {body['service']} | Status: {body['status']} | DB: {body['database']}")
            assert body["database"] == "connected"
            assert cors_hdr in ["http://localhost:5173", "*"]

        # Test 2: Crops list
        print("\nTest 2: GET /api/v1/crops")
        req = urllib.request.Request(f"{BACKEND_URL}/api/v1/crops", headers={"Origin": "http://localhost:5173"})
        with urllib.request.urlopen(req) as res:
            assert res.status == 200
            body = json.loads(res.read().decode())
            print(f"   Status: {res.status} | Total Crops: {body['total_crops']}")
            assert body["total_crops"] == 9
            crop_ids = [c["crop_id"] for c in body["crops"]]
            print(f"   Registered Crop IDs: {crop_ids}")

        # Test 3: Crop detail (Tomato)
        print("\nTest 3: GET /api/v1/crops/tomato")
        req = urllib.request.Request(f"{BACKEND_URL}/api/v1/crops/tomato", headers={"Origin": "http://localhost:5173"})
        with urllib.request.urlopen(req) as res:
            assert res.status == 200
            body = json.loads(res.read().decode())
            print(f"   Status: {res.status} | Common Name: {body['common_name']}")
            print(f"   Scientific Name: {body['scientific_name']}")
            print(f"   Botanical: {body['crop_category']['botanical_classification']}")
            print(f"   Commercial: {body['crop_category']['commercial_classification']}")
            assert "Fruit" in body["crop_category"]["botanical_classification"]
            assert "Vegetable" in body["crop_category"]["commercial_classification"]

        # Test 4: Grading standards (Tomato)
        print("\nTest 4: GET /api/v1/grading/tomato")
        req = urllib.request.Request(f"{BACKEND_URL}/api/v1/grading/tomato", headers={"Origin": "http://localhost:5173"})
        with urllib.request.urlopen(req) as res:
            assert res.status == 200
            body = json.loads(res.read().decode())
            print(f"   Status: {res.status} | Total Standards: {body['total_standards']}")
            assert body["total_standards"] >= 3
            types = [s["standard_type"] for s in body["standards"]]
            print(f"   Standard Tiers: {types}")
            assert "OFFICIAL_STATUTORY" in types
            assert "RESEARCH_REFERENCE" in types
            assert "PROJECT_EXPERIMENTAL" in types

        # Test 5: Market status
        print("\nTest 5: GET /api/v1/market/status")
        req = urllib.request.Request(f"{BACKEND_URL}/api/v1/market/status", headers={"Origin": "http://localhost:5173"})
        with urllib.request.urlopen(req) as res:
            assert res.status == 200
            body = json.loads(res.read().decode())
            print(f"   Status: {res.status} | Resource ID: {body['resource_id']}")
            print(f"   License: {body['license']} | Local Records: {body['total_local_records']}")
            assert body["total_local_records"] == 0

        # Test 6: Market prices
        print("\nTest 6: GET /api/v1/market/prices?commodity=Tomato")
        req = urllib.request.Request(f"{BACKEND_URL}/api/v1/market/prices?commodity=Tomato", headers={"Origin": "http://localhost:5173"})
        with urllib.request.urlopen(req) as res:
            assert res.status == 200
            body = json.loads(res.read().decode())
            print(f"   Status: {res.status} | Total Records: {body['total_records']}")
            print(f"   Message: {body['message']}")
            print(f"   Guardrail Notice: {body['notice']}")
            assert body["total_records"] == 0
            assert body["data"] == []

        print("\n" + "=" * 70)
        print("ALL 6 INTEGRATION ENDPOINTS RETURNED HTTP 200 OK & VALIDATED SCHEMAS")
        print("=" * 70)

    finally:
        if server_process:
            print("Cleaning up temporary Uvicorn process...")
            server_process.terminate()
            server_process.wait()

if __name__ == "__main__":
    test_integration()

