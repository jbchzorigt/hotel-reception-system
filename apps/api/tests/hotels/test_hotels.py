"""Hotel module tests: multi-hotel ownership, tenant isolation, edit permissions."""
import uuid

import pytest

from tests.conftest import auth_headers
from app.models.user import UserHotelAccess
from app.modules.platform import service as platform_service
from app.modules.platform.schemas import OwnerCreate
from app.rbac.roles import Role

HOTELS = "/api/v1/hotels"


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


@pytest.fixture()
def tenant_a(db):
    return _make_tenant(db, "tenant-a@example.com")


@pytest.fixture()
def tenant_b(db):
    return _make_tenant(db, "tenant-b@example.com")


def _create_hotel(client, headers, name="Hotel One", **kw):
    return client.post(HOTELS, headers=headers, json={"name": name, **kw})


def test_owner_can_have_multiple_hotels(client, db, make_user, tenant_a):
    make_user(Role.TENANT_SUPER_ADMIN, "tsa@example.com", tenant_id=tenant_a["tenant_id"])
    h = auth_headers(client, "tsa@example.com")
    r1 = _create_hotel(client, h, name="H1")
    r2 = _create_hotel(client, h, name="H2")
    assert r1.status_code == 201 and r2.status_code == 201
    assert r1.json()["owner_id"] == str(tenant_a["owner_id"])
    listing = client.get(HOTELS, headers=h).json()
    assert listing["total"] == 2
    assert {item["owner_id"] for item in listing["items"]} == {str(tenant_a["owner_id"])}


def test_tenant_user_sees_only_own_hotels(client, db, make_user, tenant_a, tenant_b):
    make_user(Role.TENANT_SUPER_ADMIN, "tsa_a@example.com", tenant_id=tenant_a["tenant_id"])
    make_user(Role.TENANT_SUPER_ADMIN, "tsa_b@example.com", tenant_id=tenant_b["tenant_id"])
    ha = auth_headers(client, "tsa_a@example.com")
    hb = auth_headers(client, "tsa_b@example.com")
    _create_hotel(client, ha, name="A-Hotel")
    _create_hotel(client, hb, name="B-Hotel")
    listing_a = client.get(HOTELS, headers=ha).json()
    assert listing_a["total"] == 1
    assert listing_a["items"][0]["name"] == "A-Hotel"


def test_user_from_another_tenant_cannot_access_hotel(
    client, db, make_user, tenant_a, tenant_b
):
    make_user(Role.TENANT_SUPER_ADMIN, "tsa_a@example.com", tenant_id=tenant_a["tenant_id"])
    make_user(Role.TENANT_SUPER_ADMIN, "tsa_b@example.com", tenant_id=tenant_b["tenant_id"])
    ha = auth_headers(client, "tsa_a@example.com")
    hb = auth_headers(client, "tsa_b@example.com")
    hotel_id = _create_hotel(client, ha, name="A-Hotel").json()["id"]
    res = client.get(f"{HOTELS}/{hotel_id}", headers=hb)
    assert res.status_code == 404


def test_reception_cannot_edit_hotel(client, db, make_user, tenant_a):
    make_user(Role.TENANT_SUPER_ADMIN, "tsa@example.com", tenant_id=tenant_a["tenant_id"])
    ha = auth_headers(client, "tsa@example.com")
    hotel_id = _create_hotel(client, ha).json()["id"]
    recep = make_user(Role.RECEPTION, "recep@example.com", tenant_id=tenant_a["tenant_id"])
    db.add(UserHotelAccess(user_id=recep.id, hotel_id=uuid.UUID(hotel_id)))
    db.commit()
    res = client.patch(
        f"{HOTELS}/{hotel_id}",
        headers=auth_headers(client, "recep@example.com"),
        json={"name": "Hacked"},
    )
    assert res.status_code == 403


def test_reception_cannot_create_hotel(client, db, make_user, tenant_a):
    make_user(Role.RECEPTION, "recep@example.com", tenant_id=tenant_a["tenant_id"])
    res = _create_hotel(client, auth_headers(client, "recep@example.com"))
    assert res.status_code == 403


def test_manager_can_edit_assigned_hotel(client, db, make_user, tenant_a):
    make_user(Role.TENANT_SUPER_ADMIN, "tsa@example.com", tenant_id=tenant_a["tenant_id"])
    ha = auth_headers(client, "tsa@example.com")
    hotel_id = _create_hotel(client, ha).json()["id"]
    mgr = make_user(Role.MANAGER, "mgr@example.com", tenant_id=tenant_a["tenant_id"])
    db.add(UserHotelAccess(user_id=mgr.id, hotel_id=uuid.UUID(hotel_id)))
    db.commit()
    res = client.patch(
        f"{HOTELS}/{hotel_id}",
        headers=auth_headers(client, "mgr@example.com"),
        json={"description": "Updated by manager"},
    )
    assert res.status_code == 200
    assert res.json()["description"] == "Updated by manager"


def test_manager_cannot_edit_unassigned_hotel(client, db, make_user, tenant_a):
    make_user(Role.TENANT_SUPER_ADMIN, "tsa@example.com", tenant_id=tenant_a["tenant_id"])
    ha = auth_headers(client, "tsa@example.com")
    hotel_id = _create_hotel(client, ha).json()["id"]
    make_user(Role.MANAGER, "mgr@example.com", tenant_id=tenant_a["tenant_id"])  # unassigned
    res = client.patch(
        f"{HOTELS}/{hotel_id}",
        headers=auth_headers(client, "mgr@example.com"),
        json={"description": "x"},
    )
    assert res.status_code == 403


def test_police_cannot_access_hotels(client, make_user):
    make_user(Role.POLICE_OFFICER, "officer@example.com")
    res = client.get(HOTELS, headers=auth_headers(client, "officer@example.com"))
    assert res.status_code == 403


def test_add_image_and_update_location(client, db, make_user, tenant_a):
    make_user(Role.TENANT_SUPER_ADMIN, "tsa@example.com", tenant_id=tenant_a["tenant_id"])
    ha = auth_headers(client, "tsa@example.com")
    hotel_id = _create_hotel(client, ha).json()["id"]

    img = client.post(
        f"{HOTELS}/{hotel_id}/images",
        headers=ha,
        json={"url": "https://img.example/1.jpg", "is_primary": True},
    )
    assert img.status_code == 201
    assert len(img.json()["images"]) == 1

    loc = client.patch(
        f"{HOTELS}/{hotel_id}/location",
        headers=ha,
        json={"latitude": 47.92, "longitude": 106.92, "city": "Ulaanbaatar", "country": "MN"},
    )
    assert loc.status_code == 200
    assert loc.json()["latitude"] == 47.92
    assert loc.json()["location"]["country"] == "MN"
