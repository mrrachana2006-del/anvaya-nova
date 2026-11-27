"""
Comprehensive Read-Only SQLite Database Verification Script
Audits anvaya_nova.db schema, tables, records, provenance, and API consistency.
"""
import sqlite3
import json
import os
from pathlib import Path

DB_PATH = Path(r"c:\Users\Dell\New project folder\backend\anvaya_nova.db").resolve()

def inspect_db():
    if not DB_PATH.exists():
        print(f"ERROR: Database file not found at {DB_PATH}")
        return

    print("=" * 70)
    print("1. DATABASE LOCATION & METRICS")
    print("=" * 70)
    print(f"Path: {DB_PATH}")
    print(f"Size: {DB_PATH.stat().st_size} bytes")
    print(f"Read-Only Check: Exists and accessible.")

    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    print("\n" + "=" * 70)
    print("2. TABLES & DDL SCHEMAS")
    print("=" * 70)
    cursor.execute("SELECT name, sql FROM sqlite_master WHERE type='table' ORDER BY name;")
    tables = cursor.fetchall()
    table_names = [t["name"] for t in tables]
    print(f"Total Tables: {len(table_names)}")
    print(f"Table Names: {table_names}")
    for t in tables:
        print(f"\n--- DDL for table: {t['name']} ---")
        print(t["sql"])

    print("\n" + "=" * 70)
    print("3. RECORD COUNTS")
    print("=" * 70)
    counts = {}
    for t_name in ["crops", "grading_standards", "market_records", "data_source_metadata"]:
        cursor.execute(f"SELECT COUNT(*) as cnt FROM {t_name}")
        c = cursor.fetchone()["cnt"]
        counts[t_name] = c
        print(f"  - {t_name}: {c} records")

    print("\n" + "=" * 70)
    print("4. CROP RECORDS AUDIT (All 9 Crops)")
    print("=" * 70)
    cursor.execute("SELECT * FROM crops ORDER BY id;")
    crops = cursor.fetchall()
    for c in crops:
        print(f"[{c['id']}] {c['crop_id']}: {c['common_name']} ({c['scientific_name']})")
        print(f"     Botanical: {c['botanical_classification']} | Commercial: {c['commercial_classification']}")
        print(f"     Agronomic: {c['agronomic_group']} | Family: {c['family']}")
        print(f"     Provenance: {c['provenance_type']} | Verification: {c['verification_status']}")
        print(f"     Source: {c['source_name']} ({c['source_url']})")

    # Check for duplicates or missing from expected list
    expected_crops = ["crop_tomato", "crop_rice", "crop_wheat", "crop_maize", "crop_apple", "crop_banana", "crop_mango", "crop_potato", "crop_onion"]
    db_crop_ids = [c["crop_id"] for c in crops]
    print(f"\nExpected count: {len(expected_crops)}, Found: {len(db_crop_ids)}")
    print(f"Missing crops: {set(expected_crops) - set(db_crop_ids)}")
    print(f"Duplicate crops: {len(db_crop_ids) - len(set(db_crop_ids))}")

    print("\n" + "=" * 70)
    print("5. TOMATO CROP IN-DEPTH AUDIT")
    print("=" * 70)
    cursor.execute("SELECT * FROM crops WHERE crop_id='crop_tomato';")
    tomato = cursor.fetchone()
    if tomato:
        for k in tomato.keys():
            print(f"  {k}: {tomato[k]}")
    else:
        print("ERROR: Tomato record missing!")

    print("\n" + "=" * 70)
    print("6. GRADING REFERENCES (Tomato)")
    print("=" * 70)
    cursor.execute("SELECT * FROM grading_standards WHERE crop_id='crop_tomato' ORDER BY id;")
    grading_recs = cursor.fetchall()
    print(f"Total grading standards for tomato: {len(grading_recs)}")
    for g in grading_recs:
        print(f"\n[{g['id']}] Standard ID: {g['standard_id']}")
        print(f"     Standard Name: {g['standard_name']}")
        print(f"     Type: {g['standard_type']} | Governing Body: {g['governing_body']}")
        print(f"     Gazette/Protocol Ref: {g['gazette_or_protocol_reference']}")
        print(f"     Legal Applicability: {g['legal_applicability']}")
        print(f"     Provenance: {g['provenance_type']} | Verification: {g['verification_status']}")
        print(f"     Source: {g['source_name']} ({g['source_url']})")

    print("\n" + "=" * 70)
    print("7. MARKET RECORDS GUARDRAIL AUDIT")
    print("=" * 70)
    cursor.execute("SELECT COUNT(*) as cnt FROM market_records;")
    m_count = cursor.fetchone()["cnt"]
    print(f"market_records count: {m_count}")
    if m_count == 0:
        print("CONFIRMED: Guardrail intact. Zero synthetic or fabricated market prices present in SQLite database.")
    else:
        print(f"WARNING: market_records contains {m_count} rows! Inspecting rows...")
        cursor.execute("SELECT * FROM market_records LIMIT 5;")
        for m in cursor.fetchall():
            print(dict(m))

    print("\n" + "=" * 70)
    print("8. DATA SOURCE METADATA & PROVENANCE INSPECTION")
    print("=" * 70)
    cursor.execute("SELECT * FROM data_source_metadata;")
    meta_rows = cursor.fetchall()
    for m in meta_rows:
        for k in m.keys():
            print(f"  {k}: {m[k]}")

    print("\n" + "=" * 70)
    print("9. COMPARISON WITH RUNTIME API RESPONSES")
    print("=" * 70)
    results_path = Path(r"c:\Users\Dell\New project folder\backend_runtime_test_results.json")
    if results_path.exists():
        with open(results_path, "r", encoding="utf-8") as f:
            api_data = json.load(f)
        print(f"Loaded runtime API test results from: {results_path}")
        
        # Check /api/v1/health
        health_api = api_data.get("/api/v1/health", {}).get("body", {})
        print(f"  [Health] Status: {health_api.get('status')} | DB connectivity: {health_api.get('database')}")

        # Check /api/v1/crops count vs DB
        crops_api = api_data.get("/api/v1/crops", {}).get("body", {})
        print(f"  [Crops List] API Total: {crops_api.get('total_crops')} vs DB Crops Count: {counts['crops']}")
        
        # Check /api/v1/crops/tomato vs DB
        tomato_api = api_data.get("/api/v1/crops/tomato", {}).get("body", {})
        print(f"  [Tomato] Common Name: '{tomato_api.get('common_name')}' vs DB: '{tomato['common_name']}'")
        print(f"  [Tomato] Scientific Name: '{tomato_api.get('scientific_name')}' vs DB: '{tomato['scientific_name']}'")
        print(f"  [Tomato] Botanical: '{tomato_api.get('crop_category', {}).get('botanical_classification')}' vs DB: '{tomato['botanical_classification']}'")
        print(f"  [Tomato] Commercial: '{tomato_api.get('crop_category', {}).get('commercial_classification')}' vs DB: '{tomato['commercial_classification']}'")
        print(f"  [Tomato] Provenance: '{tomato_api.get('provenance_type')}' vs DB: '{tomato['provenance_type']}'")
        print(f"  [Tomato] Verification: '{tomato_api.get('verification_status')}' vs DB: '{tomato['verification_status']}'")

        # Check /api/v1/grading/tomato vs DB
        grading_api = api_data.get("/api/v1/grading/tomato", {}).get("body", {})
        print(f"  [Grading] API Standards Count: {grading_api.get('total_standards')} vs DB Grading Count: {len(grading_recs)}")
        api_std_ids = [s.get("standard_id") for s in grading_api.get("standards", [])]
        db_std_ids = [g["standard_id"] for g in grading_recs]
        print(f"  [Grading] API Standard IDs: {api_std_ids}")
        print(f"  [Grading] DB Standard IDs:  {db_std_ids}")
        assert api_std_ids == db_std_ids, "Grading standard IDs mismatch!"
        
        # Check /api/v1/market/status vs DB
        m_status_api = api_data.get("/api/v1/market/status", {}).get("body", {})
        meta_first = meta_rows[0] if meta_rows else {}
        print(f"  [Market Status] API Resource ID: '{m_status_api.get('resource_id')}' vs DB: '{meta_first['resource_id']}'")
        print(f"  [Market Status] API Provenance: '{m_status_api.get('provenance_type')}' vs DB: '{meta_first['provenance_type']}'")
        print(f"  [Market Status] API Verification: '{m_status_api.get('verification_status')}' vs DB: '{meta_first['verification_status']}'")

        # Check /api/v1/market/prices vs DB
        m_prices_api = api_data.get("/api/v1/market/prices", {}).get("body", {})
        print(f"  [Market Prices] API Total Records: {m_prices_api.get('total_records')} vs DB market_records Count: {counts['market_records']}")
        print(f"  [Market Prices] API Empty Data: {m_prices_api.get('data') == []}")
        print(f"  [Market Prices] Guardrail Message: '{m_prices_api.get('notice')}'")
    else:
        print("Runtime API test results file not found.")

    conn.close()

if __name__ == "__main__":
    inspect_db()
