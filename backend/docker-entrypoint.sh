#!/usr/bin/env bash
# Backend Docker entrypoint — runs bootstrap (fresh DB) or upgrade (existing DB), then starts uvicorn.
# Runs from repo root (/app) so `python -m backend.scripts.manage_db` resolves correctly.
# Uses pure-Python DB readiness check (no pg_isready dependency).

set -euo pipefail

echo "=== ANVAYA NOVA backend entrypoint ==="
echo "DATABASE_URL: ${DATABASE_URL}"
echo "DEBUG: ${DEBUG}"

# Wait for database to be ready (pure Python, works for both Postgres and SQLite)
python <<'PYEOF'
import os
import sys
import time
import urllib.parse

db_url = os.getenv("DATABASE_URL", "")
print(f"Waiting for database: {db_url}")

if db_url.startswith("postgresql"):
    # Parse postgresql+psycopg://user:pass@host:port/db
    parsed = urllib.parse.urlparse(db_url)
    host = parsed.hostname or "localhost"
    port = parsed.port or 5432
    user = parsed.username or "postgres"
    password = parsed.password or ""
    database = parsed.path.lstrip("/") or "postgres"

    import psycopg
    for i in range(60):  # 60 * 2s = 120s max wait
        try:
            conn = psycopg.connect(
                host=host, port=port, user=user, password=password, dbname=database,
                connect_timeout=3
            )
            conn.close()
            print("PostgreSQL is ready.")
            break
        except Exception as e:
            print(f"  ... waiting for {host}:{port} ({i+1}/60)")
            time.sleep(2)
    else:
        print(f"ERROR: PostgreSQL not ready after 120s", file=sys.stderr)
        sys.exit(1)

elif db_url.startswith("sqlite"):
    # For SQLite, just ensure the directory exists
    db_path = db_url.replace("sqlite:///", "")
    db_dir = os.path.dirname(db_path)
    if db_dir:
        os.makedirs(db_dir, exist_ok=True)
    print(f"SQLite directory ready: {db_dir}")

PYEOF

# Check database status: exits 0 if at head and healthy, 1 otherwise
# On a fresh DB, current_revision is None and schema_drift reports missing tables → status=1
echo "Checking database schema status..."
if python -m backend.scripts.manage_db status; then
    echo "Database is at head and healthy. Running upgrade (no-op if already current)..."
    python -m backend.scripts.manage_db upgrade
else
    echo "Database needs initialisation (empty or not at head). Running bootstrap..."
    python -m backend.scripts.manage_db bootstrap
fi

# Start the application
echo "Starting uvicorn..."
exec uvicorn backend.app.main:app --host 0.0.0.0 --port 8000