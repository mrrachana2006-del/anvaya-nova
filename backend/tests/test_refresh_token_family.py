"""
SEC-04: refresh-token family identification, atomic rotation, replay detection and migration.
"""
from __future__ import annotations

import logging
import os
import sqlite3
import subprocess
import sys
import threading
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jwt
from fastapi import HTTPException

from backend.app.config import settings
from backend.app.core.security import decode_token, token_hash
from backend.app.database.domain.identity import RefreshToken
from backend.app.database.domain.platform import AuditLog
from backend.app.services import auth_service

BACKEND_DIR = Path(__file__).resolve().parents[1]


def _unique_email(prefix: str = "fam") -> str:
    return f"{prefix}_{uuid.uuid4().hex[:10]}@example.com"


def _register(client, prefix: str = "fam") -> dict:
    response = client.post(
        "/api/v1/auth/register/farmer",
        json={
            "email": _unique_email(prefix),
            "password": "StrongPass1",
            "full_name": "Family Tester",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def _refresh(client, token: str):
    return client.post("/api/v1/auth/refresh", json={"refresh_token": token})


def _claim(token: str) -> dict:
    return decode_token(token, expected_type="refresh")


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _make_legacy_token(db, user_id: int, *, family_id: str | None = None, revoked: bool = False):
    """Create a pre-SEC-04 style token: a DB row plus a JWT with no ``fam`` claim."""
    issued = datetime.now(timezone.utc)
    expires = issued + timedelta(days=7)
    jti = uuid.uuid4().hex
    payload = {
        "sub": str(user_id),
        "iss": settings.JWT_ISSUER,
        "iat": int(issued.timestamp()),
        "exp": int(expires.timestamp()),
        "type": "refresh",
        "jti": jti,
    }
    token = jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    family = family_id or f"legacy-{user_id}-{uuid.uuid4().hex}"
    row = RefreshToken(
        user_id=user_id,
        family_id=family,
        jti=jti,
        token_fingerprint=token_hash(token),
        expires_at=expires.replace(tzinfo=None),
        revoked_at=_now() if revoked else None,
    )
    db.add(row)
    db.commit()
    return token, family


def _family_rows(db, family_id: str):
    return db.query(RefreshToken).filter(RefreshToken.family_id == family_id).all()


# --------------------------------------------------------------------------- #
# Token family creation
# --------------------------------------------------------------------------- #
def test_login_creates_family_matching_signed_claim(client, db):
    body = _register(client)
    claim = _claim(body["refresh_token"])

    assert claim["fam"].startswith("fam_")
    row = db.query(RefreshToken).filter(RefreshToken.jti == claim["jti"]).one()
    assert row.family_id == claim["fam"]


def test_independent_logins_receive_independent_families(client, db):
    body = _register(client)
    email = body["user"]["email"]

    login = client.post(
        "/api/v1/auth/login", json={"email": email, "password": "StrongPass1"}
    )
    assert login.status_code == 200

    first = _claim(body["refresh_token"])["fam"]
    second = _claim(login.json()["refresh_token"])["fam"]
    assert first != second
    assert db.query(RefreshToken).filter(RefreshToken.family_id == first).count() == 1
    assert db.query(RefreshToken).filter(RefreshToken.family_id == second).count() == 1


# --------------------------------------------------------------------------- #
# Normal rotation
# --------------------------------------------------------------------------- #
def test_rotation_keeps_family_and_consumes_old_token(client, db):
    body = _register(client)
    original = _claim(body["refresh_token"])["fam"]

    rotated = _refresh(client, body["refresh_token"])
    assert rotated.status_code == 200, rotated.text
    replacement = rotated.json()["refresh_token"]
    replacement_claim = _claim(replacement)

    assert replacement_claim["fam"] == original
    old_row = db.query(RefreshToken).filter(RefreshToken.jti == _claim(body["refresh_token"])["jti"]).one()
    new_row = db.query(RefreshToken).filter(RefreshToken.jti == replacement_claim["jti"]).one()
    assert old_row.revoked_at is not None
    assert new_row.revoked_at is None
    assert new_row.family_id == original


# --------------------------------------------------------------------------- #
# Replay detection
# --------------------------------------------------------------------------- #
def test_replay_revokes_family_and_is_audited(client, db, caplog):
    caplog.set_level(logging.INFO)
    body = _register(client)
    family = _claim(body["refresh_token"])["fam"]

    rotated = _refresh(client, body["refresh_token"])
    assert rotated.status_code == 200

    replay = _refresh(client, body["refresh_token"])
    assert replay.status_code == 401
    assert replay.json()["detail"]["code"] == "refresh_replay"
    assert "access_token" not in replay.json()

    successors = _refresh(client, rotated.json()["refresh_token"])
    assert successors.status_code == 401

    active = (
        db.query(RefreshToken)
        .filter(RefreshToken.family_id == family, RefreshToken.revoked_at.is_(None))
        .all()
    )
    assert active == []

    audit = (
        db.query(AuditLog)
        .filter(AuditLog.action == "auth.refresh.replay", AuditLog.entity_id == family)
        .first()
    )
    assert audit is not None
    assert audit.user_id == body["user"]["id"]

    # Neither rotation nor replay audit rows may contain raw credentials or the signing secret.
    for row in db.query(AuditLog).filter(AuditLog.action.like("auth.refresh.%")).all():
        payload = row.metadata_json or ""
        assert "refresh_token" not in payload
        assert body["refresh_token"] not in payload
        assert rotated.json()["refresh_token"] not in payload
        assert settings.SECRET_KEY not in payload

    for log_record in caplog.records:
        message = log_record.getMessage()
        assert body["refresh_token"] not in message
        assert rotated.json()["refresh_token"] not in message
        assert settings.SECRET_KEY not in message


def test_replay_does_not_revoke_another_family(client, db):
    body = _register(client)
    email = body["user"]["email"]
    family_one = _claim(body["refresh_token"])["fam"]

    second_login = client.post(
        "/api/v1/auth/login", json={"email": email, "password": "StrongPass1"}
    ).json()
    family_two = _claim(second_login["refresh_token"])["fam"]
    assert family_one != family_two

    rotated = _refresh(client, body["refresh_token"])
    assert rotated.status_code == 200

    assert _refresh(client, body["refresh_token"]).status_code == 401
    survivor = _refresh(client, second_login["refresh_token"])
    assert survivor.status_code == 200, survivor.text
    assert _claim(survivor.json()["refresh_token"])["fam"] == family_two


# --------------------------------------------------------------------------- #
# Legacy compatibility
# --------------------------------------------------------------------------- #
def test_legacy_token_rotates_within_its_legacy_family(client, db):
    body = _register(client)
    legacy_token, family = _make_legacy_token(db, body["user"]["id"])

    rotated = _refresh(client, legacy_token)
    assert rotated.status_code == 200, rotated.text
    assert _claim(rotated.json()["refresh_token"])["fam"] == family

    replay = _refresh(client, legacy_token)
    assert replay.status_code == 401
    assert replay.json()["detail"]["code"] == "refresh_replay"

    # Replay of a legacy ancestor revokes the newly issued descendant in the same legacy family.
    assert _refresh(client, rotated.json()["refresh_token"]).status_code == 401


def test_legacy_replay_does_not_affect_another_user(client, db):
    first = _register(client, "legacya")
    second = _register(client, "legacyb")

    revoked_legacy, first_family = _make_legacy_token(
        db, first["user"]["id"], revoked=True
    )
    active_legacy, second_family = _make_legacy_token(db, second["user"]["id"])

    assert first_family != second_family
    assert _refresh(client, revoked_legacy).status_code == 401

    survivor = _refresh(client, active_legacy)
    assert survivor.status_code == 200, survivor.text
    assert _claim(survivor.json()["refresh_token"])["fam"] == second_family


# --------------------------------------------------------------------------- #
# Validation and security
# --------------------------------------------------------------------------- #
def test_refresh_rejects_tampered_family_claim(client, db):
    body = _register(client)
    user_id = body["user"]["id"]

    issued = datetime.now(timezone.utc)
    expires = issued + timedelta(days=7)
    jti = uuid.uuid4().hex
    payload = {
        "sub": str(user_id),
        "iss": settings.JWT_ISSUER,
        "iat": int(issued.timestamp()),
        "exp": int(expires.timestamp()),
        "type": "refresh",
        "jti": jti,
        "fam": "fam_attacker_controlled",
    }
    tampered = jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    db.add(
        RefreshToken(
            user_id=user_id,
            family_id=f"fam_{uuid.uuid4().hex}",
            jti=jti,
            token_fingerprint=token_hash(tampered),
            expires_at=expires.replace(tzinfo=None),
        )
    )
    db.commit()

    response = _refresh(client, tampered)
    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "refresh_family_mismatch"


def test_missing_family_claim_on_new_token_is_rejected(client, db):
    body = _register(client)
    user_id = body["user"]["id"]

    issued = datetime.now(timezone.utc)
    expires = issued + timedelta(days=7)
    jti = uuid.uuid4().hex
    payload = {
        "sub": str(user_id),
        "iss": settings.JWT_ISSUER,
        "iat": int(issued.timestamp()),
        "exp": int(expires.timestamp()),
        "type": "refresh",
        "jti": jti,
    }
    token = jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    db.add(
        RefreshToken(
            user_id=user_id,
            family_id=f"fam_{uuid.uuid4().hex}",  # new-format family, so no claim is malformed
            jti=jti,
            token_fingerprint=token_hash(token),
            expires_at=expires.replace(tzinfo=None),
        )
    )
    db.commit()

    response = _refresh(client, token)
    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "refresh_family_mismatch"


def test_legacy_family_naming_another_user_is_rejected_not_repaired(client, db):
    body = _register(client)
    user_id = body["user"]["id"]
    # Structurally well formed but owned by a different user: it must not be trusted.
    foreign_family = f"legacy-{user_id + 999}-{uuid.uuid4().hex}"
    token, family = _make_legacy_token(db, user_id, family_id=foreign_family)
    jti = _claim(token)["jti"]

    try:
        response = _refresh(client, token)
        assert response.status_code == 401
        assert response.json()["detail"]["code"] == "refresh_family_mismatch"

        # The stored value is never replaced with a fabricated identity.
        db.expire_all()
        row = db.query(RefreshToken).filter(RefreshToken.jti == jti).one()
        assert row.family_id == family
        assert row.revoked_at is None
    finally:
        # The session-scoped test database is shared by every test module, and
        # later startup-verification tests assert the 0019 family invariant on
        # it. Never leave the deliberately-invalid identifier behind.
        db.rollback()
        db.query(RefreshToken).filter(RefreshToken.jti == jti).delete()
        db.commit()


def test_malformed_legacy_family_is_rejected_not_repaired(client, db):
    body = _register(client)
    user_id = body["user"]["id"]
    token, family = _make_legacy_token(db, user_id, family_id="legacy-bogus")
    jti = _claim(token)["jti"]

    try:
        response = _refresh(client, token)
        assert response.status_code == 401
        assert response.json()["detail"]["code"] == "refresh_family_mismatch"

        db.expire_all()
        row = db.query(RefreshToken).filter(RefreshToken.jti == jti).one()
        assert row.family_id == family
        assert row.revoked_at is None
    finally:
        # See above: purge the invalid identifier from the shared test database.
        db.rollback()
        db.query(RefreshToken).filter(RefreshToken.jti == jti).delete()
        db.commit()


def test_invalid_expired_and_wrong_type_tokens_are_rejected(client):
    assert (
        _refresh(client, "not-a-valid-jwt-token").json()["detail"]["code"]
        == "invalid_refresh_token"
    )

    expired = jwt.encode(
        {
            "sub": "1",
            "iss": settings.JWT_ISSUER,
            "iat": int((datetime.now(timezone.utc) - timedelta(days=2)).timestamp()),
            "exp": int((datetime.now(timezone.utc) - timedelta(days=1)).timestamp()),
            "type": "refresh",
            "jti": uuid.uuid4().hex,
            "fam": "fam_x",
        },
        settings.SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )
    assert _refresh(client, expired).json()["detail"]["code"] == "invalid_refresh_token"

    body = _register(client, "accesstype")
    access_as_refresh = _refresh(client, body["access_token"])
    assert access_as_refresh.status_code == 401
    assert access_as_refresh.json()["detail"]["code"] == "invalid_refresh_token"


# --------------------------------------------------------------------------- #
# Atomicity and concurrency
# --------------------------------------------------------------------------- #
def test_two_simultaneous_refreshes_only_one_succeeds(client, db, session_factory):
    body = _register(client)
    family = _claim(body["refresh_token"])["fam"]
    token = body["refresh_token"]

    barrier = threading.Barrier(2)
    outcomes: list[str] = []
    lock = threading.Lock()

    def worker():
        session = session_factory()
        try:
            barrier.wait(timeout=10)
            try:
                auth_service.refresh_session(session, token)
                outcome = "ok"
            except HTTPException as exc:
                outcome = str(exc.detail.get("code"))
        finally:
            session.close()
        with lock:
            outcomes.append(outcome)

    threads = [threading.Thread(target=worker) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)

    assert sorted(outcomes).count("ok") == 1
    assert len(outcomes) == 2

    rows = _family_rows(db, family)
    # One original + exactly one replacement: a losing request never leaves a partial token behind.
    assert len(rows) == 2
    assert sum(1 for row in rows if row.revoked_at is None) <= 1


# --------------------------------------------------------------------------- #
# Migration 0019 (isolated SQLite database)
# --------------------------------------------------------------------------- #
def _run_alembic(db_path: Path, *args: str) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env.update(
        {
            "DATABASE_URL": f"sqlite:///{db_path.as_posix()}",
            "DEBUG": "true",
            "SECRET_KEY": "migration-test-secret-key-with-enough-entropy",
        }
    )
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "-c", "alembic.ini", *args],
        cwd=str(BACKEND_DIR),
        env=env,
        capture_output=True,
        text=True,
        timeout=180,
    )
    assert result.returncode == 0, f"alembic {' '.join(args)} failed:\n{result.stdout}\n{result.stderr}"
    return result


def test_migration_backfills_one_legacy_family_per_user_and_preserves_state(tmp_path):
    db_path = tmp_path / "legacy_refresh.db"
    conn = sqlite3.connect(db_path)
    conn.executescript(
        """
        CREATE TABLE users (id INTEGER PRIMARY KEY);
        CREATE TABLE refresh_tokens (
            id INTEGER NOT NULL PRIMARY KEY,
            user_id INTEGER NOT NULL,
            jti VARCHAR(64) NOT NULL UNIQUE,
            token_fingerprint VARCHAR(64) NOT NULL,
            issued_at DATETIME NOT NULL,
            expires_at DATETIME NOT NULL,
            revoked_at DATETIME,
            user_agent VARCHAR(255),
            ip_address VARCHAR(64)
        );
        CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL PRIMARY KEY);
        INSERT INTO alembic_version VALUES ('0018_market_ingestion_enhancements');
        INSERT INTO users (id) VALUES (1), (2);
        INSERT INTO refresh_tokens
            (id, user_id, jti, token_fingerprint, issued_at, expires_at, revoked_at)
        VALUES
            (1, 1, 'jti-a1', 'fp-a1', '2026-01-01 00:00:00', '2026-12-01 00:00:00', NULL),
            (2, 1, 'jti-a2', 'fp-a2', '2026-01-01 00:00:00', '2026-01-02 00:00:00', '2026-01-03 00:00:00'),
            (3, 1, 'jti-a3', 'fp-a3', '2026-01-01 00:00:00', '2027-01-01 00:00:00', NULL),
            (4, 2, 'jti-b1', 'fp-b1', '2026-01-01 00:00:00', '2027-01-01 00:00:00', NULL);
        """
    )
    conn.commit()
    conn.close()

    # 0019 is the migration under test. 0020 is intentionally forward-only, so
    # pin the target to 0019 to exercise this migration's own reversibility.
    _run_alembic(db_path, "upgrade", "0019_refresh_token_family")

    conn = sqlite3.connect(db_path)
    try:
        columns = {row[1]: row for row in conn.execute("PRAGMA table_info(refresh_tokens)")}
        assert "family_id" in columns
        assert columns["family_id"][3] == 1  # NOT NULL

        rows = conn.execute(
            "SELECT id, user_id, family_id, expires_at, revoked_at "
            "FROM refresh_tokens ORDER BY id"
        ).fetchall()
        assert len(rows) == 4

        user_one_families = {row[2] for row in rows if row[1] == 1}
        user_two_families = {row[2] for row in rows if row[1] == 2}
        assert len(user_one_families) == 1
        assert len(user_two_families) == 1
        assert next(iter(user_one_families)).startswith("legacy-1-")
        assert next(iter(user_two_families)).startswith("legacy-2-")
        assert user_one_families != user_two_families

        # Active/revoked/expired state and expiry timestamps are untouched.
        by_id = {row[0]: row for row in rows}
        assert by_id[1][4] is None
        assert by_id[2][4] == "2026-01-03 00:00:00"
        assert by_id[3][4] is None
        assert by_id[2][3] == "2026-01-02 00:00:00"

        indexes = {row[1] for row in conn.execute("PRAGMA index_list(refresh_tokens)")}
        assert "ix_refresh_tokens_family_id" in indexes
    finally:
        conn.close()

    # Downgrade is reversible and keeps every row (only family traceability is dropped).
    _run_alembic(db_path, "downgrade", "0018_market_ingestion_enhancements")
    conn = sqlite3.connect(db_path)
    try:
        columns = {row[1] for row in conn.execute("PRAGMA table_info(refresh_tokens)")}
        assert "family_id" not in columns
        assert conn.execute("SELECT COUNT(*) FROM refresh_tokens").fetchone()[0] == 4
    finally:
        conn.close()

    # Re-upgrade works on the downgraded schema and re-establishes one family per user.
    _run_alembic(db_path, "upgrade", "0019_refresh_token_family")
    conn = sqlite3.connect(db_path)
    try:
        rows = conn.execute("SELECT user_id, family_id FROM refresh_tokens").fetchall()
        assert len({row[1] for row in rows if row[0] == 1}) == 1
        assert len({row[1] for row in rows if row[0] == 2}) == 1
    finally:
        conn.close()
