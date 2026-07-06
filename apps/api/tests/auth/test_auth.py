"""Login, /me, and logout flow tests."""
import uuid

from tests.conftest import DEFAULT_PASSWORD, login
from app.rbac.roles import Role


def test_login_works(client, make_user):
    make_user(Role.RECEPTION, "recep@example.com", tenant_id=uuid.uuid4())
    res = login(client, "recep@example.com")
    assert res.status_code == 200
    body = res.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["expires_in"] > 0


def test_invalid_password_fails(client, make_user):
    make_user(Role.RECEPTION, "recep@example.com", tenant_id=uuid.uuid4())
    res = login(client, "recep@example.com", "wrong-password")
    assert res.status_code == 401
    assert "error" in res.json()


def test_unknown_email_fails(client, make_user):
    make_user(Role.RECEPTION, "recep@example.com", tenant_id=uuid.uuid4())
    res = login(client, "nobody@example.com")
    assert res.status_code == 401


def test_inactive_user_cannot_login(client, make_user):
    make_user(Role.ADMIN, "off@example.com", tenant_id=uuid.uuid4(), is_active=False)
    res = login(client, "off@example.com")
    assert res.status_code == 401


def test_me_returns_current_user(client, make_user):
    make_user(Role.RECEPTION, "recep@example.com", tenant_id=uuid.uuid4())
    token = login(client, "recep@example.com").json()["access_token"]
    res = client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}
    )
    assert res.status_code == 200
    body = res.json()
    assert body["email"] == "recep@example.com"
    assert body["role"] == Role.RECEPTION.value
    assert body["realm"] == "hotel"
    assert "guest:register" in body["permissions"]


def test_me_requires_token(client):
    assert client.get("/api/v1/auth/me").status_code == 401


def test_logout_revokes_token(client, make_user):
    make_user(Role.RECEPTION, "recep@example.com", tenant_id=uuid.uuid4())
    token = login(client, "recep@example.com").json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 200
    assert client.post("/api/v1/auth/logout", headers=headers).status_code == 200
    # token is now revoked
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401
