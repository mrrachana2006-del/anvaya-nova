"""
Application Configuration Settings

All secrets are read from environment variables (optionally via a .env file placed in the
project root). No secret is ever hardcoded and none is ever exposed to the frontend bundle.
"""
import os
from pathlib import Path

from pydantic import BaseModel


class ConfigurationError(RuntimeError):
    """Raised when required environment configuration is invalid or missing."""


_TRUE_VALUES = frozenset({"true", "1", "yes", "on"})
_FALSE_VALUES = frozenset({"false", "0", "no", "off", ""})


def parse_bool_env(name: str, default: str = "") -> bool:
    """Parse an environment variable as an explicit boolean.

    Accepts (case-insensitively, with surrounding whitespace ignored):
    true values ``true``, ``1``, ``yes``, ``on``; false values ``false``,
    ``0``, ``no``, ``off`` and empty/unset. Any other non-empty value is a
    configuration error so a typo can never silently enable a mode.
    """
    raw = os.getenv(name, default)
    value = raw.strip().lower() if raw is not None else ""
    if value in _TRUE_VALUES:
        return True
    if value in _FALSE_VALUES:
        return False
    raise ConfigurationError(
        f"{name} has an unrecognised boolean value. "
        "Accepted true values: true, 1, yes, on. "
        "Accepted false values: false, 0, no, off, or an empty value."
    )


def parse_int_env(name: str, default: str, *, minimum: int | None = None) -> int:
    """Parse an environment variable as an integer with an optional lower bound.

    A non-integer or out-of-range value raises ``ConfigurationError`` so a typo
    can never silently weaken a concurrency safeguard.
    """
    raw = os.getenv(name, default)
    value = raw.strip() if raw is not None else ""
    try:
        parsed = int(value)
    except ValueError as exc:
        raise ConfigurationError(f"{name} must be an integer, got {raw!r}.") from exc
    if minimum is not None and parsed < minimum:
        raise ConfigurationError(f"{name} must be at least {minimum}, got {parsed}.")
    return parsed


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


def _read_dev_secret(path: Path) -> str | None:
    """Return a usable development secret from ``path``, or None if absent/blank."""
    try:
        if not path.is_file():
            return None
        value = path.read_text(encoding="utf-8").strip()
        return value or None
    except OSError:
        return None


def _harden_secret_file(path: Path) -> None:
    """Restrict permissions on a secret file where the platform supports it."""
    try:
        path.chmod(0o600)
    except (OSError, NotImplementedError):
        pass


def resolve_secret_key(*, debug: bool, package_dir: Path) -> str:
    """Resolve the JWT signing key from the environment or the dev fallback.

    A configured non-blank SECRET_KEY always wins. In development mode only,
    a missing key is read from (or generated and persisted to) ``.dev_secret``.
    In production mode a missing key is a fatal configuration error.
    """
    configured = os.getenv("SECRET_KEY", "")
    if configured and configured.strip():
        return configured

    if debug:
        dev_key_file = package_dir.parent / ".dev_secret"
        existing = _read_dev_secret(dev_key_file)
        if existing:
            _harden_secret_file(dev_key_file)
            return existing

        import secrets

        generated = secrets.token_urlsafe(48)
        try:
            # Exclusive creation makes concurrent starts converge on one secret.
            with dev_key_file.open("x", encoding="utf-8") as handle:
                handle.write(generated)
            _harden_secret_file(dev_key_file)
        except FileExistsError:
            # Another process created the file between the check and the write.
            existing = _read_dev_secret(dev_key_file)
            if existing:
                _harden_secret_file(dev_key_file)
                return existing
            # An existing but blank/unusable file is safe to replace.
            try:
                dev_key_file.write_text(generated, encoding="utf-8")
                _harden_secret_file(dev_key_file)
            except OSError:
                pass
        except OSError:
            pass
        return generated

    raise ConfigurationError(
        "SECRET_KEY is missing. Production requires an explicitly configured SECRET_KEY; "
        "the development .dev_secret fallback is disabled when DEBUG is false."
    )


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

    # SQLite concurrency: WAL journal mode plus a lock wait before SQLite raises
    # "database is locked". Ignored for non-SQLite DATABASE_URL values.
    SQLITE_BUSY_TIMEOUT_MS: int = parse_int_env("SQLITE_BUSY_TIMEOUT_MS", "5000", minimum=0)

    # CORS Origins
    CORS_ORIGINS: list[str] = [
        "http://localhost:3000",
        "http://localhost:3001",
        "http://localhost:5173",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:3001",
        "http://127.0.0.1:5173"
    ]

    # Environmental configurations. Strict boolean parsing (no truthiness on strings).
    DEBUG: bool = parse_bool_env("DEBUG", "False")

    # --- Authentication -----------------------------------------------------
    # Resolved after Settings() is built so the production guard can fail fast
    # before any JWT is issued or validated.
    SECRET_KEY: str = ""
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

# Fail fast on invalid production configuration during module import, before
# any authentication module can issue or validate a JWT.
settings.SECRET_KEY = resolve_secret_key(debug=settings.DEBUG, package_dir=_PACKAGE_DIR)
