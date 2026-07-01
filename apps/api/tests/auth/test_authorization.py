"""Role, permission, realm-boundary, and hotel-access enforcement tests."""
import uuid

import pytest
from fastapi import HTTPException

from tests.conftest import current_user_from, login
from app.dependencies.auth import (
    require_permission,
    require_role,
    user_can_access_hotel,
)
from app.models.user import UserHotelAccess
from app.rbac.permissions import Permission
from app.rbac.roles import Role


# ---- require_role -------------------------------------------------------- #
def test_require_role_blocks_wrong_role(make_user):
    reception = current_user_from(
        make_user(Role.RECEPTION, "r@example.com", tenant_id=uuid.uuid4())
    )
    guard = require_role(Role.PLATFORM_ADMIN)
    with pytest.raises(HTTPException) as exc:
        guard(reception)
    assert exc.value.status_code == 403


def test_require_role_allows_right_role(make_user):
    admin = current_user_from(make_user(Role.PLATFORM_ADMIN, "p@example.com"))
    guard = require_role(Role.PLATFORM_ADMIN)
    assert guard(admin) is admin


# ---- require_permission -------------------------------------------------- #
def test_require_permission_blocks_missing_permission(make_user):
    cleaner = current_user_from(
        make_user(Role.CLEANER, "c@example.com", tenant_id=uuid.uuid4())
    )
    guard = require_permission(Permission.PAYMENT_RECEIVE)
    with pytest.raises(HTTPException) as exc:
        guard(cleaner)
    assert exc.value.status_code == 403


def test_require_permission_allows_granted_permission(make_user):
    reception = current_user_from(
        make_user(Role.RECEPTION, "r@example.com", tenant_id=uuid.uuid4())
    )
    guard = require_permission(Permission.PAYMENT_RECEIVE)
    assert guard(reception) is reception


# ---- realm boundary (HTTP) ----------------------------------------------- #
def test_hotel_user_cannot_access_police_route(client, make_user):
    make_user(Role.RECEPTION, "recep@example.com", tenant_id=uuid.uuid4())
    token = login(client, "recep@example.com").json()["access_token"]
    res = client.get(
        "/api/v1/police/ping", headers={"Authorization": f"Bearer {token}"}
    )
    assert res.status_code == 403


def test_police_user_cannot_access_hotel_route(client, make_user):
    make_user(Role.POLICE_OFFICER, "officer@example.com")
    token = login(client, "officer@example.com").json()["access_token"]
    res = client.get(
        "/api/v1/hotel/ping", headers={"Authorization": f"Bearer {token}"}
    )
    assert res.status_code == 403


def test_realm_positive_controls(client, make_user):
    make_user(Role.RECEPTION, "recep@example.com", tenant_id=uuid.uuid4())
    make_user(Role.POLICE_OFFICER, "officer@example.com")
    hotel_token = login(client, "recep@example.com").json()["access_token"]
    police_token = login(client, "officer@example.com").json()["access_token"]
    assert client.get(
        "/api/v1/hotel/ping", headers={"Authorization": f"Bearer {hotel_token}"}
    ).status_code == 200
    assert client.get(
        "/api/v1/police/ping", headers={"Authorization": f"Bearer {police_token}"}
    ).status_code == 200


def test_platform_user_cannot_access_hotel_or_police(client, make_user):
    make_user(Role.PLATFORM_ADMIN, "p@example.com")
    token = login(client, "p@example.com").json()["access_token"]
    h = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/v1/hotel/ping", headers=h).status_code == 403
    assert client.get("/api/v1/police/ping", headers=h).status_code == 403


# ---- hotel access helper ------------------------------------------------- #
def test_hotel_access_requires_assignment(db, make_user):
    recep = make_user(Role.RECEPTION, "recep@example.com", tenant_id=uuid.uuid4())
    cu = current_user_from(recep)
    hotel_a, hotel_b = uuid.uuid4(), uuid.uuid4()
    db.add(UserHotelAccess(user_id=recep.id, hotel_id=hotel_a))
    db.commit()
    assert user_can_access_hotel(db, cu, hotel_a) is True
    assert user_can_access_hotel(db, cu, hotel_b) is False


def test_tenant_wide_role_accesses_any_hotel(db, make_user):
    sa = make_user(Role.TENANT_SUPER_ADMIN, "sa@example.com", tenant_id=uuid.uuid4())
    cu = current_user_from(sa)
    assert user_can_access_hotel(db, cu, uuid.uuid4()) is True


def test_police_role_has_no_hotel_access(db, make_user):
    officer = make_user(Role.POLICE_OFFICER, "officer@example.com")
    cu = current_user_from(officer)
    assert user_can_access_hotel(db, cu, uuid.uuid4()) is False
