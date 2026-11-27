"""
Shared fixtures for the platform test-suite.

Every test runs against an isolated temporary SQLite database so the development database
(``backend/anvaya_nova.db``) is never mutated by tests.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

import backend.app.database.domain  # noqa: E402,F401  (register all tables)
from backend.app.database.session import Base, get_db  # noqa: E402
from backend.app.database.seed.reference import seed_reference_data  # noqa: E402


@pytest.fixture(scope="session")
def temp_engine(tmp_path_factory):
    db_path = tmp_path_factory.mktemp("anvaya_db") / "test_platform.db"
    engine = create_engine(
        f"sqlite:///{db_path}", connect_args={"check_same_thread": False, "timeout": 30}
    )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = Session()
    try:
        seed_reference_data(session)
    finally:
        session.close()
    yield engine
    engine.dispose()


@pytest.fixture(scope="session")
def session_factory(temp_engine):
    return sessionmaker(autocommit=False, autoflush=False, bind=temp_engine)


@pytest.fixture()
def db(session_factory):
    session = session_factory()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


@pytest.fixture(scope="session")
def client(temp_engine, session_factory):
    from backend.app.main import app

    def _override_get_db():
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def farmer_account(client):
    """A freshly registered farmer, returning headers + identity."""
    import uuid

    email = f"farmer_{uuid.uuid4().hex[:8]}@example.com"
    payload = {
        "email": email,
        "password": "FarmerPass1",
        "full_name": "Test Farmer",
        "phone": None,
        "state": "Karnataka",
        "district": "Kolar",
        "crop_ids": ["crop_tomato", "crop_ragi"],
    }
    response = client.post("/api/v1/auth/register/farmer", json=payload)
    assert response.status_code == 201, response.text
    body = response.json()
    return {
        "email": email,
        "password": payload["password"],
        "token": body["access_token"],
        "refresh": body["refresh_token"],
        "user": body["user"],
        "headers": {"Authorization": f"Bearer {body['access_token']}"},
    }


@pytest.fixture()
def buyer_account(client):
    import uuid

    email = f"buyer_{uuid.uuid4().hex[:8]}@example.com"
    payload = {
        "email": email,
        "password": "BuyerPass1",
        "full_name": "Test Buyer",
        "organization_name": "Test Processing Pvt Ltd",
        "industry_name": "Test Processing Unit",
        "category": "food_processing",
        "state": "Karnataka",
        "district": "Kolar",
    }
    response = client.post("/api/v1/auth/register/buyer", json=payload)
    assert response.status_code == 201, response.text
    body = response.json()
    return {
        "email": email,
        "password": payload["password"],
        "token": body["access_token"],
        "user": body["user"],
        "headers": {"Authorization": f"Bearer {body['access_token']}"},
    }
