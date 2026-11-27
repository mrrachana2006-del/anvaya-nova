"""
SQLite Database Inspection Utility for ANVAYA NOVA Backend.
"""
import sqlite3
from pathlib import Path

def inspect_database():
    db_path = Path(__file__).resolve().parent.parent / "backend" / "anvaya_nova.db"
    print("=" * 70)
    print("SQLITE DATABASE VERIFICATION AUDIT")
    print("=" * 70)
    print(f"Database File: {db_path}")
    print(f"Exists: {db_path.exists()}")
    if not db_path.exists():
        print("ERROR: Database file does not exist.")
        return
        
    print(f"Size: {db_path.stat().st_size} bytes")
    
    conn = sqlite3.connect(str(db_path))
    cursor = conn.cursor()
    
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name;")
    tables = [row[0] for row in cursor.fetchall()]
    print(f"Total Tables: {len(tables)}")
    print(f"Tables List: {tables}")
    print("-" * 70)
    
    for t in tables:
        if t == "sqlite_sequence":
            continue
        cursor.execute(f"SELECT count(*) FROM {t};")
        cnt = cursor.fetchone()[0]
        print(f"Table: {t:24} | Total Records: {cnt}")
        
        cursor.execute(f"PRAGMA table_info({t});")
        columns = [col[1] for col in cursor.fetchall()]
        print(f"  Columns: {', '.join(columns)}")
        
        if "provenance_type" in columns and "verification_status" in columns:
            cursor.execute(f"SELECT provenance_type, verification_status, count(*) FROM {t} GROUP BY provenance_type, verification_status;")
            breakdown = cursor.fetchall()
            for p, v, c in breakdown:
                print(f"    * Provenance: {p:16} | Status: {v:22} | Rows: {c}")
                
        # If data_source_metadata, print key attributes
        if t == "data_source_metadata":
            cursor.execute("SELECT resource_id, title, license, api_endpoint FROM data_source_metadata;")
            rows = cursor.fetchall()
            for r in rows:
                print(f"    * Resource ID: {r[0]}")
                print(f"      Title: {r[1]}")
                print(f"      License: {r[2]}")
                print(f"      Endpoint: {r[3]}")
                
    conn.close()
    print("=" * 70)

if __name__ == "__main__":
    inspect_database()

