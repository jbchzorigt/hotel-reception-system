"""Room management tests."""
import uuid

import pytest

from tests.conftest import auth_headers
from app.models.user import UserHotelAccess
from app.modules.hotels.models import Hotel
from app.modules.platform import service as platform_service
from app.modules.platform.schemas import OwnerCreate
from app.rbac.roles import Role


def _tenant_with_hotel(db, email):
    owner = platform_service.create_owner(
        db,
        OwnerCreate(
            owner_type="organization",
            organization_name=email,
            phone="+97600000000",
            email=email,
        ),
    )
    tenant_id = owner.tenant_account.id
    hotel = Hotel(tenant_id=tenant_id, owner_id=owner.id, name="Hotel")
    db.add(hotel)
    db.commit()
    db.refresh(hotel)
    return {"tenant_id": tenant_id, "owner_id": owner.id, "hotel_id": hotel.id}


@pytest.fixture()
def ctx(db, make_user, client):
    c = _tenant_with_hotel(db, "tenant-a@example.com")
    make_user(Role.TENANT_SUPER_ADMIN, "tsa@example.com", tenant_id=c["tenant_id"])
    c["tsa"] = auth_headers(client, "tsa@example.com")
    return c


def _assign(db, make_user, role, email, tenant_id, hotel_id=None):
    u = make_user(role, email, tenant_id=tenant_id)
    if hotel_id is not None:
        db.add(UserHotelAccess(user_id=u.id, hotel_id=hotel_id))
        db.commit()
    return u


def _create_rt(client, headers, hotel_id, name="Deluxe", base_price=100000):
    return client.post(
        f"/api/v1/hotels/{hotel_id}/room-types",
        headers=headers,
        json={"name": name, "base_price": base_price, "bed_type": "queen"},
    )


def _create_room(client, headers, hotel_id, room_type_id, number="101"):
    return client.post(
        f"/api/v1/hotels/{hotel_id}/rooms",
        headers=headers,
        json={"room_type_id": str(room_type_id), "room_number": number, "floor": 1},
    )


def test_manager_creates_room_type(client, db, make_user, ctx):
    _assign(db, make_user, Role.MANAGER, "mgr@example.com", ctx["tenant_id"], ctx["hotel_id"])
    res = _create_rt(client, auth_headers(client, "mgr@example.com"), ctx["hotel_id"])
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["name"] == "Deluxe"
    assert body["bed_type"] == "queen"
    assert body["hotel_id"] == str(ctx["hotel_id"])


def test_manager_creates_room(client, db, make_user, ctx):
    _assign(db, make_user, Role.MANAGER, "mgr@example.com", ctx["tenant_id"], ctx["hotel_id"])
    hm = auth_headers(client, "mgr@example.com")
    rt_id = _create_rt(client, hm, ctx["hotel_id"]).json()["id"]
    res = _create_room(client, hm, ctx["hotel_id"], rt_id, "101")
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["room_number"] == "101"
    assert body["occupancy_status"] == "vacant"
    assert body["cleaning_status"] == "clean"
    assert body["minibar_status"] == "unchecked"
    assert body["operational_status"] == "active"
    # not ready yet: minibar unchecked
    assert body["is_ready"] is False


def test_reception_cannot_create_room(client, db, make_user, ctx):
    rt_id = _create_rt(client, ctx["tsa"], ctx["hotel_id"]).json()["id"]
    _assign(db, make_user, Role.RECEPTION, "recep@example.com", ctx["tenant_id"], ctx["hotel_id"])
    res = _create_room(
        client, auth_headers(client, "recep@example.com"), ctx["hotel_id"], rt_id
    )
    assert res.status_code == 403


def test_cleaner_cannot_create_room(client, db, make_user, ctx):
    rt_id = _create_rt(client, ctx["tsa"], ctx["hotel_id"]).json()["id"]
    _assign(db, make_user, Role.CLEANER, "cleaner@example.com", ctx["tenant_id"], ctx["hotel_id"])
    res = _create_room(
        client, auth_headers(client, "cleaner@example.com"), ctx["hotel_id"], rt_id
    )
    assert res.status_code == 403


def test_another_tenant_cannot_access_room(client, db, make_user, ctx):
    # room in tenant A
    rt_id = _create_rt(client, ctx["tsa"], ctx["hotel_id"]).json()["id"]
    room_id = _create_room(client, ctx["tsa"], ctx["hotel_id"], rt_id).json()["id"]
    # a TSA in a different tenant
    other = _tenant_with_hotel(db, "tenant-b@example.com")
    make_user(Role.TENANT_SUPER_ADMIN, "tsa_b@example.com", tenant_id=other["tenant_id"])
    hb = auth_headers(client, "tsa_b@example.com")
    # cannot list tenant A's hotel rooms
    assert client.get(f"/api/v1/hotels/{ctx['hotel_id']}/rooms", headers=hb).status_code == 404
    # cannot patch tenant A's room
    assert client.patch(
        f"/api/v1/rooms/{room_id}", headers=hb, json={"floor": 9}
    ).status_code == 404


def test_tsa_can_create_without_assignment(client, ctx):
    # TSA is tenant-wide; needs no per-hotel assignment
    rt = _create_rt(client, ctx["tsa"], ctx["hotel_id"])
    assert rt.status_code == 201
    room = _create_room(client, ctx["tsa"], ctx["hotel_id"], rt.json()["id"])
    assert room.status_code == 201


def test_manager_not_assigned_cannot_create(client, db, make_user, ctx):
    rt_id = _create_rt(client, ctx["tsa"], ctx["hotel_id"]).json()["id"]
    _assign(db, make_user, Role.MANAGER, "mgr2@example.com", ctx["tenant_id"])  # unassigned
    res = _create_room(
        client, auth_headers(client, "mgr2@example.com"), ctx["hotel_id"], rt_id
    )
    assert res.status_code == 403


def test_reception_can_view_rooms(client, db, make_user, ctx):
    rt_id = _create_rt(client, ctx["tsa"], ctx["hotel_id"]).json()["id"]
    _create_room(client, ctx["tsa"], ctx["hotel_id"], rt_id)
    _assign(db, make_user, Role.RECEPTION, "recep@example.com", ctx["tenant_id"], ctx["hotel_id"])
    res = client.get(
        f"/api/v1/hotels/{ctx['hotel_id']}/rooms",
        headers=auth_headers(client, "recep@example.com"),
    )
    assert res.status_code == 200
    assert res.json()["total"] == 1


def test_room_ready_after_all_statuses_set(client, ctx):
    rt_id = _create_rt(client, ctx["tsa"], ctx["hotel_id"]).json()["id"]
    room_id = _create_room(client, ctx["tsa"], ctx["hotel_id"], rt_id).json()["id"]
    res = client.patch(
        f"/api/v1/rooms/{room_id}",
        headers=ctx["tsa"],
        json={
            "occupancy_status": "vacant",
            "cleaning_status": "clean",
            "minibar_status": "full",
            "operational_status": "active",
        },
    )
    assert res.status_code == 200
    assert res.json()["is_ready"] is True


def test_duplicate_room_number_conflicts(client, ctx):
    rt_id = _create_rt(client, ctx["tsa"], ctx["hotel_id"]).json()["id"]
    assert _create_room(client, ctx["tsa"], ctx["hotel_id"], rt_id, "201").status_code == 201
    assert _create_room(client, ctx["tsa"], ctx["hotel_id"], rt_id, "201").status_code == 409


def test_room_type_from_other_hotel_rejected(client, db, make_user, ctx):
    # room type in a second hotel of the same tenant
    hotel2 = Hotel(tenant_id=ctx["tenant_id"], owner_id=ctx["owner_id"], name="Hotel 2")
    db.add(hotel2)
    db.commit()
    db.refresh(hotel2)
    rt_other = _create_rt(client, ctx["tsa"], hotel2.id).json()["id"]
    res = _create_room(client, ctx["tsa"], ctx["hotel_id"], rt_other)
    assert res.status_code == 400


def test_police_cannot_access_rooms(client, make_user, ctx):
    make_user(Role.POLICE_OFFICER, "officer@example.com")
    res = client.get(
        f"/api/v1/hotels/{ctx['hotel_id']}/rooms",
        headers=auth_headers(client, "officer@example.com"),
    )
    assert res.status_code == 403
