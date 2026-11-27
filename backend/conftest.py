"""
Pytest configuration and root path resolution for ANVAYA NOVA backend.
Ensures that 'backend' and 'app' packages are always importable regardless of
the working directory from which pytest is invoked.
"""
import sys
from pathlib import Path

# Locate project root (containing 'backend' folder) and backend directory
PROJECT_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = Path(__file__).resolve().parent

# Prepend to sys.path if not already present
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(1, str(BACKEND_DIR))

