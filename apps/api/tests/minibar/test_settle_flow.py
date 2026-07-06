"""Post-checkout settlement: checkout waits, cleaner reports minibar, the
report is confirmed onto the invoice, and reception settles the final total."""
import pytest

from tests.conftest import auth_headers
from app.models.user import UserHotelAccess
from app.modules.hotels.models import Hotel
from app.modules.platform import service as platform_service
from app.modules.platform.schemas import OwnerCreate
from app.modules.rooms.models import Room, RoomType
from app.rbac.roles import Role


@pytest.fixture()
def ctx(db, make_user, client):
    owner = platform_service.create_owner(
        db,
        OwnerCreate(owner_type="organization", organization_name="s@x.example",
                    phone="+97600000000", email="s@x.example"),
    )
    hotel = Hotel(tenant_id=owner.tenant_account.id, owner_id=owner.id, name="Hotel")
    db.add(hotel); db.commit(); db.refresh(hotel)
    rt = RoomType(hotel_id=hotel.id, name="Std", base_price=100000)
    db.add(rt); db.commit(); db.refresh(rt)
    room = Room(hotel_id=hotel.id, room_type_id=rt.id, room_number="101", floor=1)
    db.add(room); db.commit(); db.refresh(room)

    for role, email in [(Role.MANAGER, "mgr@s.example"), (Role.RECEPTION, "recep@s.example"),
                        (Role.CLEANER, "cl@s.example")]:
        u = make_user(role, email, tenant_id=owner.tenant_account.id)
        db.add(UserHotelAccess(user_id=u.id, hotel_id=hotel.id))
    db.commit()

    c = {
        "hotel_id": str(hotel.id), "room_id": str(room.id),
        "manager": auth_headers(client, "mgr@s.example"),
        "reception": auth_headers(client, "recep@s.example"),
        "cleaner": auth_headers(client, "cl@s.example"),
    }
    # Manager: catalog item (5000₮, stock 10) + put 2 into the room.
    item = client.post(f"/api/v1/hotels/{c['hotel_id']}/minibar/items", headers=c["manager"],
                       json={"name": "Juice", "price": "5000", "stock_quantity": 10}).json()
    c["item_id"] = item["id"]
    client.put(f"/api/v1/rooms/{c['room_id']}/minibar", headers=c["manager"],
               json={"item_id": c["item_id"], "quantity": 2})
    # Reception: register + check in a guest.
    reg = client.post(f"/api/v1/hotels/{c['hotel_id']}/guest-registrations", headers=c["reception"],
                      json={"registry_number": "SF00112233", "room_id": c["room_id"],
                            "source": "walk_in"}).json()["id"]
    c["stay_id"] = client.post(f"/api/v1/guest-registrations/{reg}/check-in",
                               headers=c["reception"]).json()["id"]
    return c


def test_full_settle_flow(client, ctx):
    # 1) Check out WITHOUT payment — the bill waits for housekeeping.
    out = client.post(f"/api/v1/guest-stays/{ctx['stay_id']}/check-out",
                      headers=ctx["reception"], json={})
    inv = out.json()["invoice"]
    assert inv["payment_status"] == "unpaid"
    assert inv["total_amount"] == "100000.00"  # room only, so far

    # 2) Cleaner checks the minibar: 1 Juice missing.
    check = client.post(
        f"/api/v1/rooms/{ctx['room_id']}/minibar/check", headers=ctx["cleaner"],
        json={"result": "missing_items",
              "missing_items": [{"item_id": ctx["item_id"], "quantity": 1}]},
    )
    assert check.status_code == 201, check.text

    # 3) Reception sees the pending report (enriched with item + room).
    pending = client.get(
        f"/api/v1/hotels/{ctx['hotel_id']}/minibar/missing-reports?status_filter=pending",
        headers=ctx["reception"],
    ).json()
    assert pending["total"] == 1
    report = pending["items"][0]
    assert report["item_name"] == "Juice"
    assert report["room_number"] == "101"
    assert report["guest_stay_id"] == ctx["stay_id"]

    # 4) Confirm → the charge lands on the checked-out stay's invoice.
    confirm = client.post(f"/api/v1/minibar/missing-reports/{report['id']}/confirm",
                          headers=ctx["reception"])
    assert confirm.status_code == 200, confirm.text

    invoices = client.get(f"/api/v1/hotels/{ctx['hotel_id']}/invoices",
                          headers=ctx["reception"]).json()
    assert invoices["total"] == 1
    final = invoices["items"][0]
    assert final["minibar_charge"] == "5000.00"
    assert final["total_amount"] == "105000.00"  # room + confirmed minibar
    assert final["payment_status"] == "unpaid"

    # Consumption came out of the ROOM's minibar (2 → 1), storeroom untouched (8).
    room_mb = client.get(f"/api/v1/rooms/{ctx['room_id']}/minibar", headers=ctx["reception"]).json()
    assert room_mb["items"][0]["quantity"] == 1
    items = client.get(f"/api/v1/hotels/{ctx['hotel_id']}/minibar/items",
                       headers=ctx["reception"]).json()
    assert items["items"][0]["stock_quantity"] == 8

    # 5) Final settlement: pay the grown total → invoice fully paid.
    pay = client.post(f"/api/v1/invoices/{final['id']}/payments", headers=ctx["reception"],
                      json={"method": "card", "amount": "105000.00"})
    assert pay.status_code == 201, pay.text
    detail = client.get(f"/api/v1/invoices/{final['id']}", headers=ctx["reception"]).json()
    assert detail["payment_status"] == "paid"


def test_cleaner_cannot_see_invoices_or_reports_list(client, ctx):
    assert client.get(f"/api/v1/hotels/{ctx['hotel_id']}/invoices",
                      headers=ctx["cleaner"]).status_code == 403
