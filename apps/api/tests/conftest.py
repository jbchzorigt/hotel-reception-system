"""Shared test fixtures: in-memory DB, app client, and a user factory."""
from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.core.security import hash_password
from app.dependencies.auth import CurrentUser
import app.models.registry  # noqa: F401  (registers models on Base.metadata)
from app.main import app
from app.models.user import User
from app.rbac.permissions import permissions_for
from app.rbac.roles import Role, realm_for

DEFAULT_PASSWORD = "Passw0rd!secure"


@pytest.fixture()
def _engine():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture()
def _SessionLocal(_engine):
    return sessionmaker(bind=_engine, autoflush=False, autocommit=False, future=True)


@pytest.fixture()
def db(_SessionLocal):
    session = _SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(_SessionLocal):
    def _override_get_db():
        session = _SessionLocal()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def make_user(db):
    def _make(
        role: Role,
        email: str,
        *,
        password: str = DEFAULT_PASSWORD,
        tenant_id: uuid.UUID | None = None,
        is_active: bool = True,
    ) -> User:
        user = User(
            email=email.lower(),
            full_name=email,
            hashed_password=hash_password(password),
            role=role,
            tenant_id=tenant_id,
            is_active=is_active,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user

    return _make


def current_user_from(user: User) -> CurrentUser:
    """Build a CurrentUser (as get_current_user would) for unit-level tests."""
    return CurrentUser(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        realm=realm_for(user.role),
        tenant_id=user.tenant_id,
        permissions=permissions_for(user.role),
    )


def login(client: TestClient, email: str, password: str = DEFAULT_PASSWORD):
    return client.post(
        "/api/v1/auth/login", json={"email": email, "password": password}
    )


def auth_headers(client: TestClient, email: str, password: str = DEFAULT_PASSWORD) -> dict:
    token = login(client, email, password).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
