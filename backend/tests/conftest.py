"""Pytest fixtures providing isolated SQLite test database and FastAPI TestClient."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.auth.security import hash_password  # noqa: E402
from app.database.session import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models.models import Building, User  # noqa: E402


@pytest.fixture(scope="function")
def db_session(tmp_path):
    db_file = tmp_path / "test_assetguard.db"
    engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture(scope="function")
def client(db_session):
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture(scope="function")
def seeded_users_and_building(db_session):
    admin = User(
        name="Test Admin",
        email="admin@test.local",
        password_hash=hash_password("AdminPass123!"),
        role="ADMIN",
        is_active=True,
    )
    manager = User(
        name="Test Manager",
        email="manager@test.local",
        password_hash=hash_password("ManagerPass123!"),
        role="MAINTENANCE_MANAGER",
        is_active=True,
    )
    tech1 = User(
        name="Test Tech One",
        email="tech1@test.local",
        password_hash=hash_password("TechPass123!"),
        role="TECHNICIAN",
        is_active=True,
    )
    tech2 = User(
        name="Test Tech Two",
        email="tech2@test.local",
        password_hash=hash_password("TechPass123!"),
        role="TECHNICIAN",
        is_active=True,
    )
    building = Building(
        name="Test Tower",
        code="TST-01",
        address="100 Test Way",
        city="Austin",
        floors=10,
    )
    db_session.add_all([admin, manager, tech1, tech2, building])
    db_session.commit()
    for obj in (admin, manager, tech1, tech2, building):
        db_session.refresh(obj)

    return {
        "admin": admin,
        "manager": manager,
        "tech1": tech1,
        "tech2": tech2,
        "building": building,
    }


def login_headers(client: TestClient, email: str, password: str) -> dict[str, str]:
    resp = client.post("/api/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
