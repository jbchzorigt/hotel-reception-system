"""Per-room minibar setup: stocking rooms from the storeroom."""
import pytest

from tests.conftest import auth_headers
from app.models.user import UserHotelAccess
from app.modules.audit.models import AuditLog
from app.modules.hotels.models import Hotel
from app.modules.platform import service as platform_service
from app.modules.platform.schemas import OwnerCreate
from app.modules.rooms.models import Room, RoomType
from app.rbac.roles import Role


@pytest.fixture()
def ctx(db, make_user, client):
    owner = platform_service.create_owner(
        db,
        OwnerCreate(owner_type="organization", organization_name="t@x.example",
                    phone="+97600000000", email="t@x.example"),
    )
    hotel = Hotel(tenant_id=owner.tenant_account.id, owner_id=owner.id, name="Hotel")
    db.add(hotel); db.commit(); db.refresh(hotel)
    rt = RoomType(hotel_id=hotel.id, name="Std", base_price=100000)
    db.add(rt); db.commit(); db.refresh(rt)
    room = Room(hotel_id=hotel.id, room_type_id=rt.id, room_number="101", floor=1)
    db.add(room); db.commit(); db.refresh(room)

    mgr = make_user(Role.MANAGER, "mgr@x.example", tenant_id=owner.tenant_account.id)
    recep = make_user(Role.RECEPTION, "recep@x.example", tenant_id=owner.tenant_account.id)
    db.add(UserHotelAccess(user_id=mgr.id, hotel_id=hotel.id))
    db.add(UserHotelAccess(user_id=recep.id, hotel_id=hotel.id))
    db.commit()

    manager = auth_headers(client, "mgr@x.example")
    # Manager creates a catalog item with 10 in the storeroom.
    item = client.post(
        f"/api/v1/hotels/{hotel.id}/minibar/items", headers=manager,
        json={"name": "Cola", "price": "4500", "stock_quantity": 10},
    ).json()
    return {
        "hotel_id": str(hotel.id), "room_id": str(room.id), "item_id": item["id"],
        "manager": manager, "reception": auth_headers(client, "recep@x.example"),
    }


def _stock(client, ctx) -> int:
    items = client.get(f"/api/v1/hotels/{ctx['hotel_id']}/minibar/items", headers=ctx["manager"]).json()
    return next(i["stock_quantity"] for i in items["items"] if i["id"] == ctx["item_id"])


def _set(client, ctx, qty, who="manager"):
    return client.put(
        f"/api/v1/rooms/{ctx['room_id']}/minibar", headers=ctx[who],
        json={"item_id": ctx["item_id"], "quantity": qty},
    )


def test_stocking_a_room_moves_stock(client, db, ctx):
    res = _set(client, ctx, 4)
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["items"] == [
        {"item_id": ctx["item_id"], "name": "Cola", "price": "4500.00", "quantity": 4}
    ]
    assert _stock(client, ctx) == 6  # 10 - 4 moved into the room
    assert db.query(AuditLog).filter(AuditLog.action == "minibar.room_setup").count() == 1


def test_reducing_returns_stock_and_zero_removes(client, ctx):
    _set(client, ctx, 4)
    _set(client, ctx, 1)  # return 3 to the storeroom
    assert _stock(client, ctx) == 9
    res = _set(client, ctx, 0)  # remove entirely
    assert res.json()["items"] == []
    assert _stock(client, ctx) == 10


def test_insufficient_stock_rejected(client, ctx):
    res = _set(client, ctx, 11)  # only 10 in the storeroom
    assert res.status_code == 400
    assert "Not enough stock" in res.text
    assert _stock(client, ctx) == 10  # unchanged


def test_reception_can_view_but_not_manage(client, ctx):
    _set(client, ctx, 2)
    view = client.get(f"/api/v1/rooms/{ctx['room_id']}/minibar", headers=ctx["reception"])
    assert view.status_code == 200
    assert view.json()["items"][0]["quantity"] == 2
    assert _set(client, ctx, 5, who="reception").status_code == 403  # no MINIBAR_MANAGE
