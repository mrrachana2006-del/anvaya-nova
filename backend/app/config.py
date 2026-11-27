"""
Application Configuration Settings

All secrets are read from environment variables (optionally via a .env file placed in the
project root). No secret is ever hardcoded and none is ever exposed to the frontend bundle.
"""
import os
from pathlib import Path
from pydantic import BaseModel


def _load_dotenv() -> None:
    """Minimal .env loader (no external dependency). Existing environment wins."""
    root = Path(__file__).resolve().parent.parent.parent
    env_file = root / ".env"
    if not env_file.exists():
        return
    try:
        for raw_line in env_file.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = value
    except OSError:
        pass


_load_dotenv()

_PACKAGE_DIR = Path(__file__).resolve().parent
_PROJECT_ROOT = _PACKAGE_DIR.parent.parent


class Settings(BaseModel):
    PROJECT_NAME: str = "ANVAYA NOVA — Bio-Quality AI Core"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"
    
    # Base directory paths
    BASE_DIR: Path = _PROJECT_ROOT
    DATA_DIR: Path = _PROJECT_ROOT / "data"
    MEDIA_DIR: Path = _PACKAGE_DIR.parent / "media"
    
    # SQLite Database URL (Postgres-ready: swap with postgresql+psycopg://...)
    DATABASE_URL: str = os.getenv("DATABASE_URL", f"sqlite:///{_PACKAGE_DIR.parent / 'anvaya_nova.db'}")
    
    # CORS Origins
    CORS_ORIGINS: list[str] = [
        "http://localhost:3000",
        "http://localhost:3001",
        "http://localhost:5173",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:3001",
        "http://127.0.0.1:5173"
    ]
    
    # Environmental configurations
    DEBUG: bool = os.getenv("DEBUG", "False").lower() in ("true", "1", "t")

    # --- Authentication -----------------------------------------------------
    # A random development key is generated per process when SECRET_KEY is not set.
    # Production deployments MUST set SECRET_KEY in the environment.
    SECRET_KEY: str = os.getenv("SECRET_KEY", "")
    ACCESS_TOKEN_TTL_MINUTES: int = int(os.getenv("ACCESS_TOKEN_TTL_MINUTES", "120"))
    REFRESH_TOKEN_TTL_DAYS: int = int(os.getenv("REFRESH_TOKEN_TTL_DAYS", "14"))
    JWT_ALGORITHM: str = "HS256"
    JWT_ISSUER: str = "anvaya-nova"

    # --- Uploads ------------------------------------------------------------
    MAX_UPLOAD_BYTES: int = int(os.getenv("MAX_UPLOAD_BYTES", str(8 * 1024 * 1024)))
    ALLOWED_IMAGE_TYPES: tuple[str, ...] = ("image/jpeg", "image/png", "image/webp")

    # --- External data providers -------------------------------------------
    # Free registration at https://api.data.gov.in — leave empty to disable live ingestion.
    OGD_API_KEY: str = os.getenv("OGD_API_KEY", "")
    OGD_RESOURCE_ID: str = os.getenv("OGD_RESOURCE_ID", "9ef84268-d588-465a-a308-a864a43d0070")
    OGD_BASE_URL: str = os.getenv("OGD_BASE_URL", "https://api.data.gov.in/resource")

    # Allow the clearly-watermarked DEMONSTRATION market dataset to be loaded.
    ALLOW_DEMO_DATA: bool = os.getenv("ALLOW_DEMO_DATA", "true").lower() in ("true", "1", "t")

    # --- Notifications ------------------------------------------------------
    NOTIFICATION_POLL_SECONDS: int = int(os.getenv("NOTIFICATION_POLL_SECONDS", "60"))


settings = Settings()

# Derive a stable development secret if none was configured (never used in production).
if not settings.SECRET_KEY:
    _dev_key_file = _PACKAGE_DIR.parent / ".dev_secret"
    if _dev_key_file.exists():
        settings.SECRET_KEY = _dev_key_file.read_text(encoding="utf-8").strip()
    else:
        import secrets

        _generated = secrets.token_urlsafe(48)
        try:
            _dev_key_file.write_text(_generated, encoding="utf-8")
        except OSError:
            pass
        settings.SECRET_KEY = _generated

