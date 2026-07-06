"""Room board tests: ready_status logic, limited cleaner view, tenant isolation."""
import uuid

import pytest

from tests.conftest import auth_headers
from app.models.user import UserHotelAccess
from app.modules.hotels.models import Hotel
from app.modules.platform import service as platform_service
from app.modules.platform.schemas import OwnerCreate
from app.rbac.roles import Role


def _tenant_hotel(db, email):
    owner = platform_service.create_owner(
        db,
        OwnerCreate(
            owner_type="organization",
            organization_name=email,
            phone="+97600000000",
            email=email,
        ),
    )
    hotel = Hotel(tenant_id=owner.tenant_account.id, owner_id=owner.id, name="Hotel")
    db.add(hotel)
    db.commit()
    db.refresh(hotel)
    return {"tenant_id": owner.tenant_account.id, "owner_id": owner.id, "hotel_id": hotel.id}


@pytest.fixture()
def ctx(db, make_user, client):
    c = _tenant_hotel(db, "tenant-a@example.com")
    make_user(Role.TENANT_SUPER_ADMIN, "tsa@example.com", tenant_id=c["tenant_id"])
    c["tsa"] = auth_headers(client, "tsa@example.com")
    # one room type + one room to work with
    rt = client.post(
        f"/api/v1/hotels/{c['hotel_id']}/room-types",
        headers=c["tsa"],
        json={"name": "Std", "base_price": 100000},
    ).json()
    room = client.post(
        f"/api/v1/hotels/{c['hotel_id']}/rooms",
        headers=c["tsa"],
        json={"room_type_id": rt["id"], "room_number": "101", "floor": 1},
    ).json()
    c["room_id"] = room["id"]
    return c


BOARD = "/api/v1/hotels/{hid}/room-board"


def _set(client, ctx, **statuses):
    return client.patch(f"/api/v1/rooms/{ctx['room_id']}", headers=ctx["tsa"], json=statuses)


def _board(client, ctx, headers=None):
    return client.get(BOARD.format(hid=ctx["hotel_id"]), headers=headers or ctx["tsa"])


def test_ready_status_true_when_all_conditions_match(client, ctx):
    _set(
        client,
        ctx,
        occupancy_status="vacant",
        cleaning_status="clean",
        minibar_status="full",
        operational_status="active",
    )
    board = _board(client, ctx).json()
    room = board["rooms"][0]
    assert room["ready_status"] is True
    assert board["summary"]["ready"] == 1


def test_ready_status_false_when_dirty(client, ctx):
    _set(
        client,
        ctx,
        occupancy_status="vacant",
        cleaning_status="dirty",
        minibar_status="full",
        operational_status="active",
    )
    board = _board(client, ctx).json()
    assert board["rooms"][0]["ready_status"] is False
    assert board["summary"]["dirty"] == 1


def test_ready_status_false_when_minibar_missing(client, ctx):
    _set(
        client,
        ctx,
        occupancy_status="vacant",
        cleaning_status="clean",
        minibar_status="missing_items",
        operational_status="active",
    )
    board = _board(client, ctx).json()
    assert board["rooms"][0]["ready_status"] is False
    assert board["summary"]["minibar_missing"] == 1


def test_tenant_isolation(client, db, make_user, ctx):
    other = _tenant_hotel(db, "tenant-b@example.com")
    make_user(Role.TENANT_SUPER_ADMIN, "tsa_b@example.com", tenant_id=other["tenant_id"])
    res = client.get(
        BOARD.format(hid=ctx["hotel_id"]),
        headers=auth_headers(client, "tsa_b@example.com"),
    )
    assert res.status_code == 404


def test_reception_manager_admin_can_view(client, db, make_user, ctx):
    make_user(Role.ADMIN, "admin@example.com", tenant_id=ctx["tenant_id"])
    recep = make_user(Role.RECEPTION, "recep@example.com", tenant_id=ctx["tenant_id"])
    mgr = make_user(Role.MANAGER, "mgr@example.com", tenant_id=ctx["tenant_id"])
    db.add_all(
        [
            UserHotelAccess(user_id=recep.id, hotel_id=ctx["hotel_id"]),
            UserHotelAccess(user_id=mgr.id, hotel_id=ctx["hotel_id"]),
        ]
    )
    db.commit()
    # admin is tenant-wide (no assignment needed)
    assert _board(client, ctx, auth_headers(client, "admin@example.com")).status_code == 200
    assert _board(client, ctx, auth_headers(client, "recep@example.com")).status_code == 200
    assert _board(client, ctx, auth_headers(client, "mgr@example.com")).status_code == 200


def test_cleaner_gets_limited_board(client, db, make_user, ctx):
    cleaner = make_user(Role.CLEANER, "cleaner@example.com", tenant_id=ctx["tenant_id"])
    db.add(UserHotelAccess(user_id=cleaner.id, hotel_id=ctx["hotel_id"]))
    db.commit()
    board = _board(client, ctx, auth_headers(client, "cleaner@example.com")).json()
    assert board["limited"] is True
    # occupancy hidden on the limited board
    assert board["rooms"][0]["occupancy_status"] is None
    assert board["summary"]["occupied"] is None
    assert board["summary"]["vacant"] is None
    # housekeeping statuses still present
    assert board["rooms"][0]["cleaning_status"] is not None


def test_police_cannot_view_board(client, make_user, ctx):
    make_user(Role.POLICE_OFFICER, "officer@example.com")
    res = _board(client, ctx, auth_headers(client, "officer@example.com"))
    assert res.status_code == 403
