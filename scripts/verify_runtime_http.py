"""
Runtime Verification Script for ANVAYA NOVA FastAPI Backend.
Starts Uvicorn server as a subprocess, sends HTTP requests to all core endpoints,
records status codes and response payloads, and shuts down cleanly.
"""
import sys
import os
import time
import json
import urllib.request
import urllib.error
import subprocess
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PORT = 8000
BASE_URL = f"http://127.0.0.1:{PORT}"

ENDPOINTS = [
    "/api/v1/health",
    "/api/v1/crops",
    "/api/v1/crops/tomato",
    "/api/v1/grading/tomato",
    "/api/v1/market/status",
    "/api/v1/market/prices"
]

def run_verification():
    print(f"Starting Uvicorn server subprocess on {BASE_URL}...")
    env = os.environ.copy()
    env["PYTHONPATH"] = str(PROJECT_ROOT)
    
    # Launch uvicorn as separate subprocess
    cmd = [
        sys.executable, "-m", "uvicorn",
        "backend.app.main:app",
        "--host", "127.0.0.1",
        "--port", str(PORT),
        "--log-level", "warning"
    ]
    
    proc = subprocess.Popen(
        cmd,
        cwd=str(PROJECT_ROOT),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )
    
    results = {}
    
    try:
        # Wait up to 10 seconds for server to be responsive
        server_ready = False
        health_url = f"{BASE_URL}/api/v1/health"
        
        for attempt in range(20):
            time.sleep(0.5)
            # Check if process terminated prematurely
            if proc.poll() is not None:
                stdout, stderr = proc.communicate()
                print("Server process exited prematurely!")
                print("STDOUT:", stdout.decode(errors="ignore"))
                print("STDERR:", stderr.decode(errors="ignore"))
                return False, results
                
            try:
                with urllib.request.urlopen(health_url, timeout=1.0) as resp:
                    if resp.status == 200:
                        server_ready = True
                        print("Server is responsive and ready.")
                        break
            except Exception:
                continue
                
        if not server_ready:
            print("Server failed to respond within timeout.")
            return False, results
            
        # Probe all target endpoints
        print("-" * 70)
        for ep in ENDPOINTS:
            target_url = f"{BASE_URL}{ep}"
            print(f"Testing: GET {ep}")
            try:
                with urllib.request.urlopen(target_url, timeout=3.0) as resp:
                    status_code = resp.status
                    body_bytes = resp.read()
                    try:
                        body_json = json.loads(body_bytes.decode("utf-8"))
                    except Exception:
                        body_json = body_bytes.decode("utf-8")
                    results[ep] = {
                        "status_code": status_code,
                        "success": True,
                        "body": body_json
                    }
                    print(f"  -> Status {status_code} OK")
            except urllib.error.HTTPError as e:
                err_body = e.read().decode("utf-8", errors="ignore")
                try:
                    err_json = json.loads(err_body)
                except Exception:
                    err_json = err_body
                results[ep] = {
                    "status_code": e.code,
                    "success": False,
                    "body": err_json
                }
                print(f"  -> HTTP Error {e.code}")
            except Exception as ex:
                results[ep] = {
                    "status_code": None,
                    "success": False,
                    "error": str(ex)
                }
                print(f"  -> Exception: {ex}")
        print("-" * 70)
        return True, results
        
    finally:
        print("Terminating Uvicorn server process...")
        proc.terminate()
        try:
            proc.wait(timeout=3.0)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        print("Server process shut down cleanly.")

if __name__ == "__main__":
    success, results = run_verification()
    output_path = PROJECT_ROOT / "backend_runtime_test_results.json"
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    print(f"Results recorded in {output_path}")
    if not success:
        sys.exit(1)

