"""
Password hashing and JWT issuing/validation.

Password hashing uses ONLY the Python standard library (`hashlib.scrypt`) so there is no
binary-wheel/CLI friction on Windows while remaining a memory-hard, salted KDF.

Hash format: ``scrypt$<n>$<r>$<p>$<base64 salt>$<base64 derived key>``
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt

from backend.app.config import settings

# scrypt cost parameters (N=2**14 => ~16 MB, ~50-100 ms on a modern CPU)
_SCRYPT_N = 2 ** 14
_SCRYPT_R = 8
_SCRYPT_P = 1
_SCRYPT_DKLEN = 32
_SALT_BYTES = 16


# --------------------------------------------------------------------------- #
# Password hashing
# --------------------------------------------------------------------------- #
def hash_password(password: str) -> str:
    """Return a salted scrypt hash string for the given plaintext password."""
    if not password or len(password) < 8:
        raise ValueError("Password must contain at least 8 characters.")
    salt = secrets.token_bytes(_SALT_BYTES)
    derived = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=_SCRYPT_N,
        r=_SCRYPT_R,
        p=_SCRYPT_P,
        dklen=_SCRYPT_DKLEN,
    )
    return "scrypt${}${}${}${}${}".format(
        _SCRYPT_N,
        _SCRYPT_R,
        _SCRYPT_P,
        base64.b64encode(salt).decode("ascii"),
        base64.b64encode(derived).decode("ascii"),
    )


def verify_password(password: str, stored_hash: str) -> bool:
    """Constant-time verification of a plaintext password against a stored scrypt hash."""
    if not password or not stored_hash:
        return False
    try:
        scheme, n_s, r_s, p_s, salt_b64, hash_b64 = stored_hash.split("$")
        if scheme != "scrypt":
            return False
        salt = base64.b64decode(salt_b64)
        expected = base64.b64decode(hash_b64)
        candidate = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=int(n_s),
            r=int(r_s),
            p=int(p_s),
            dklen=len(expected),
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(candidate, expected)


# --------------------------------------------------------------------------- #
# JWT
# --------------------------------------------------------------------------- #
class TokenError(Exception):
    """Raised when a token is missing, malformed, expired or revoked."""


def _now() -> datetime:
    return datetime.now(timezone.utc)


def create_access_token(*, subject: str, role: str, extra: dict[str, Any] | None = None) -> str:
    """Issue a short-lived access token."""
    issued = _now()
    payload: dict[str, Any] = {
        "sub": str(subject),
        "role": role,
        "iss": settings.JWT_ISSUER,
        "iat": int(issued.timestamp()),
        "exp": int((issued + timedelta(minutes=settings.ACCESS_TOKEN_TTL_MINUTES)).timestamp()),
        "type": "access",
        "jti": uuid.uuid4().hex,
    }
    if extra:
        payload.update(extra)
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def new_refresh_family_id() -> str:
    """Return a cryptographically random, opaque refresh-token family identifier."""
    return f"fam_{secrets.token_hex(16)}"


def create_refresh_token(
    *, subject: str, family_id: str, jti: str | None = None
) -> tuple[str, str, datetime]:
    """Issue a refresh token. Returns (token, jti, expires_at).

    ``family_id`` is bound into the signed JWT and must match the stored registry row, so a token
    cannot be transplanted into another session family.
    """
    issued = _now()
    token_jti = jti or uuid.uuid4().hex
    expires = issued + timedelta(days=settings.REFRESH_TOKEN_TTL_DAYS)
    payload: dict[str, Any] = {
        "sub": str(subject),
        "iss": settings.JWT_ISSUER,
        "iat": int(issued.timestamp()),
        "exp": int(expires.timestamp()),
        "type": "refresh",
        "jti": token_jti,
        "fam": family_id,
    }
    token = jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    return token, token_jti, expires


def decode_token(token: str, *, expected_type: str = "access") -> dict[str, Any]:
    """Decode and validate a JWT, enforcing issuer and token type."""
    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
            issuer=settings.JWT_ISSUER,
            options={"require": ["exp", "sub", "iss"]},
        )
    except jwt.ExpiredSignatureError as exc:  # pragma: no cover - trivial branch
        raise TokenError("Token has expired.") from exc
    except jwt.InvalidTokenError as exc:
        raise TokenError("Token is invalid.") from exc

    if payload.get("type") != expected_type:
        raise TokenError(f"Expected a {expected_type} token.")
    return payload


def token_hash(token: str) -> str:
    """Stable fingerprint of a refresh token for storage (never store raw tokens)."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
