"""Tenant user management tests."""
import uuid

import pytest

from tests.conftest import auth_headers
from app.modules.hotels.models import Hotel
from app.modules.platform import service as platform_service
from app.modules.platform.schemas import OwnerCreate
from app.rbac.roles import Role

USERS = "/api/v1/tenant/users"


def _make_tenant(db, email):
    owner = platform_service.create_owner(
        db,
        OwnerCreate(
            owner_type="organization",
            organization_name=email,
            phone="+97600000000",
            email=email,
        ),
    )
    return {"tenant_id": owner.tenant_account.id, "owner_id": owner.id}


def _hotel(db, tenant, name="Hotel"):
    h = Hotel(tenant_id=tenant["tenant_id"], owner_id=tenant["owner_id"], name=name)
    db.add(h)
    db.commit()
    db.refresh(h)
    return h


@pytest.fixture()
def tenant_a(db):
    return _make_tenant(db, "tenant-a@example.com")


@pytest.fixture()
def tenant_b(db):
    return _make_tenant(db, "tenant-b@example.com")


@pytest.fixture()
def tsa(client, make_user, tenant_a):
    make_user(Role.TENANT_SUPER_ADMIN, "tsa@example.com", tenant_id=tenant_a["tenant_id"])
    return auth_headers(client, "tsa@example.com")


def _create(client, headers, role, email, **kw):
    return client.post(
        USERS,
        headers=headers,
        json={"email": email, "full_name": email, "role": role, **kw},
    )


def test_create_manager(client, tsa, tenant_a):
    res = _create(client, tsa, "manager", "mgr@example.com")
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["user"]["role"] == "manager"
    assert body["user"]["tenant_id"] == str(tenant_a["tenant_id"])
    assert body["user"]["is_active"] is True
    assert body["temporary_password"]


def test_create_reception(client, tsa):
    res = _create(client, tsa, "reception", "recep@example.com")
    assert res.status_code == 201
    assert res.json()["user"]["role"] == "reception"


def test_create_cleaner(client, tsa):
    res = _create(client, tsa, "cleaner", "cleaner@example.com")
    assert res.status_code == 201
    assert res.json()["user"]["role"] == "cleaner"


def test_cannot_create_police_user(client, tsa):
    assert _create(client, tsa, "police_admin", "pa@example.com").status_code == 403
    assert _create(client, tsa, "police_officer", "po@example.com").status_code == 403


def test_cannot_create_platform_admin(client, tsa):
    assert _create(client, tsa, "platform_admin", "pa2@example.com").status_code == 403
    assert _create(client, tsa, "system_admin", "sa@example.com").status_code == 403


def test_cannot_create_another_super_admin(client, tsa):
    assert _create(client, tsa, "tenant_super_admin", "tsa2@example.com").status_code == 403


def test_non_super_admin_cannot_create_users(client, make_user, tenant_a):
    make_user(Role.MANAGER, "mgr2@example.com", tenant_id=tenant_a["tenant_id"])
    res = _create(client, auth_headers(client, "mgr2@example.com"), "reception", "r@example.com")
    assert res.status_code == 403


def test_assign_user_to_hotel(client, db, tsa, tenant_a):
    user_id = _create(client, tsa, "manager", "mgr@example.com").json()["user"]["id"]
    hotel = _hotel(db, tenant_a, "Main Hotel")
    res = client.post(
        f"{USERS}/{user_id}/assign-hotels",
        headers=tsa,
        json={"assignments": [{"hotel_id": str(hotel.id), "role_in_hotel": "manager"}]},
    )
    assert res.status_code == 200, res.text
    access = res.json()["hotel_access"]
    assert len(access) == 1
    assert access[0]["hotel_id"] == str(hotel.id)
    assert access[0]["role_in_hotel"] == "manager"


def test_assign_user_to_multiple_hotels(client, db, tsa, tenant_a):
    user_id = _create(client, tsa, "reception", "recep@example.com").json()["user"]["id"]
    h1 = _hotel(db, tenant_a, "H1")
    h2 = _hotel(db, tenant_a, "H2")
    res = client.post(
        f"{USERS}/{user_id}/assign-hotels",
        headers=tsa,
        json={"assignments": [{"hotel_id": str(h1.id)}, {"hotel_id": str(h2.id)}]},
    )
    assert res.status_code == 200
    assert {a["hotel_id"] for a in res.json()["hotel_access"]} == {str(h1.id), str(h2.id)}


def test_block_assigning_to_another_tenants_hotel(client, db, tsa, tenant_a, tenant_b):
    user_id = _create(client, tsa, "manager", "mgr@example.com").json()["user"]["id"]
    other_hotel = _hotel(db, tenant_b, "Other Tenant Hotel")
    res = client.post(
        f"{USERS}/{user_id}/assign-hotels",
        headers=tsa,
        json={"assignments": [{"hotel_id": str(other_hotel.id)}]},
    )
    assert res.status_code == 400


def test_create_with_other_tenant_hotel_rejected(client, db, tsa, tenant_b):
    other_hotel = _hotel(db, tenant_b, "Other Tenant Hotel")
    res = _create(
        client, tsa, "manager", "mgr@example.com", hotel_ids=[str(other_hotel.id)]
    )
    assert res.status_code == 400


def test_list_update_deactivate(client, tsa):
    user_id = _create(client, tsa, "manager", "mgr@example.com").json()["user"]["id"]

    listing = client.get(USERS, headers=tsa).json()
    assert any(u["id"] == user_id for u in listing["items"])

    upd = client.patch(f"{USERS}/{user_id}", headers=tsa, json={"full_name": "New Name"})
    assert upd.status_code == 200 and upd.json()["full_name"] == "New Name"

    deac = client.post(f"{USERS}/{user_id}/deactivate", headers=tsa)
    assert deac.status_code == 200 and deac.json()["is_active"] is False


def test_cannot_manage_user_from_another_tenant(client, db, make_user, tenant_a, tenant_b):
    make_user(Role.TENANT_SUPER_ADMIN, "tsa_a@example.com", tenant_id=tenant_a["tenant_id"])
    ha = auth_headers(client, "tsa_a@example.com")
    # a user in tenant B
    other = make_user(Role.MANAGER, "b-mgr@example.com", tenant_id=tenant_b["tenant_id"])
    res = client.patch(f"{USERS}/{other.id}", headers=ha, json={"full_name": "x"})
    assert res.status_code == 404
