"""Minibar tests."""
import pytest

from tests.conftest import auth_headers
from app.models.user import UserHotelAccess
from app.modules.audit.models import AuditLog
from app.modules.hotels.models import Hotel
from app.modules.minibar.models import MinibarStock
from app.modules.platform import service as platform_service
from app.modules.platform.schemas import OwnerCreate
from app.modules.rooms.models import Room, RoomType
from app.rbac.roles import Role


def _tenant_hotel_room(db, email):
    owner = platform_service.create_owner(
        db,
        OwnerCreate(owner_type="organization", organization_name=email, phone="+97600000000", email=email),
    )
    hotel = Hotel(tenant_id=owner.tenant_account.id, owner_id=owner.id, name="Hotel")
    db.add(hotel); db.commit(); db.refresh(hotel)
    rt = RoomType(hotel_id=hotel.id, name="Std", base_price=100000)
    db.add(rt); db.commit(); db.refresh(rt)
    room = Room(hotel_id=hotel.id, room_type_id=rt.id, room_number="101", floor=1)
    db.add(room); db.commit(); db.refresh(room)
    return {"tenant_id": owner.tenant_account.id, "hotel_id": hotel.id, "room_id": room.id}


@pytest.fixture()
def ctx(db, make_user, client):
    c = _tenant_hotel_room(db, "tenant-a@example.com")
    mgr = make_user(Role.MANAGER, "mgr@example.com", tenant_id=c["tenant_id"])
    recep = make_user(Role.RECEPTION, "recep@example.com", tenant_id=c["tenant_id"])
    cleaner = make_user(Role.CLEANER, "cleaner@example.com", tenant_id=c["tenant_id"])
    for u in (mgr, recep, cleaner):
        db.add(UserHotelAccess(user_id=u.id, hotel_id=c["hotel_id"]))
    db.commit()
    c["mgr"] = auth_headers(client, "mgr@example.com")
    c["reception"] = auth_headers(client, "recep@example.com")
    c["cleaner"] = auth_headers(client, "cleaner@example.com")
    return c


def _create_item(client, ctx, headers=None, name="Cola", price="3500", stock=10):
    return client.post(
        f"/api/v1/hotels/{ctx['hotel_id']}/minibar/items",
        headers=headers or ctx["mgr"],
        json={"name": name, "price": price, "stock_quantity": stock},
    )


def _checked_in_stay(client, ctx, registry="MB00112233"):
    reg = client.post(
        f"/api/v1/hotels/{ctx['hotel_id']}/guest-registrations",
        headers=ctx["reception"],
        json={"registry_number": registry, "room_id": str(ctx["room_id"]), "source": "walk_in"},
    ).json()["id"]
    return client.post(f"/api/v1/guest-registrations/{reg}/check-in", headers=ctx["reception"]).json()["id"]


def test_manager_creates_item(client, ctx):
    res = _create_item(client, ctx)
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["name"] == "Cola"
    assert body["price"] == "3500.00"
    assert body["stock_quantity"] == 10


def test_reception_cannot_create_item(client, ctx):
    assert _create_item(client, ctx, headers=ctx["reception"]).status_code == 403


def test_reception_adds_consumption(client, ctx):
    item = _create_item(client, ctx).json()
    stay = _checked_in_stay(client, ctx)
    res = client.post(
        f"/api/v1/guest-stays/{stay}/minibar/consumptions",
        headers=ctx["reception"],
        json={"item_id": item["id"], "quantity": 2},
    )
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["quantity"] == 2
    assert body["unit_price"] == "3500.00"
    assert body["total_amount"] == "7000.00"


def test_consumption_feeds_checkout_invoice(client, ctx):
    item = _create_item(client, ctx).json()
    stay = _checked_in_stay(client, ctx)
    client.post(
        f"/api/v1/guest-stays/{stay}/minibar/consumptions",
        headers=ctx["reception"], json={"item_id": item["id"], "quantity": 2},
    )
    out = client.post(f"/api/v1/guest-stays/{stay}/check-out", headers=ctx["reception"], json={}).json()
    inv = out["invoice"]
    assert inv["minibar_charge"] == "7000.00"
    assert inv["total_amount"] == "107000.00"  # room 100000 + minibar 7000


def test_cleaner_reports_missing_item(client, ctx):
    item = _create_item(client, ctx).json()
    stay = _checked_in_stay(client, ctx)
    res = client.post(
        f"/api/v1/rooms/{ctx['room_id']}/minibar/check",
        headers=ctx["cleaner"],
        json={"result": "missing_items", "missing_items": [{"item_id": item["id"], "quantity": 1}]},
    )
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["minibar_status"] == "missing_items"
    assert len(body["missing_reports"]) == 1
    assert body["missing_reports"][0]["status"] == "pending"


def test_cleaner_marks_full(client, ctx):
    res = client.post(
        f"/api/v1/rooms/{ctx['room_id']}/minibar/check",
        headers=ctx["cleaner"],
        json={"result": "full"},
    )
    assert res.status_code == 201
    assert res.json()["minibar_status"] == "full"


def test_cleaner_cannot_charge_invoice(client, ctx):
    item = _create_item(client, ctx).json()
    stay = _checked_in_stay(client, ctx)
    # direct consumption
    res = client.post(
        f"/api/v1/guest-stays/{stay}/minibar/consumptions",
        headers=ctx["cleaner"],
        json={"item_id": item["id"], "quantity": 1},
    )
    assert res.status_code == 403


def test_confirmation_decreases_stock(client, db, ctx):
    item = _create_item(client, ctx, stock=10).json()
    stay = _checked_in_stay(client, ctx)
    report_id = client.post(
        f"/api/v1/rooms/{ctx['room_id']}/minibar/check",
        headers=ctx["cleaner"],
        json={"result": "missing_items", "missing_items": [{"item_id": item["id"], "quantity": 3}]},
    ).json()["missing_reports"][0]["id"]
    # reception confirms -> charge + stock decreases
    res = client.post(f"/api/v1/minibar/missing-reports/{report_id}/confirm", headers=ctx["reception"])
    assert res.status_code == 200, res.text
    assert res.json()["report"]["status"] == "confirmed"
    assert res.json()["consumption"]["quantity"] == 3
    stock = db.query(MinibarStock).filter(MinibarStock.item_id == __import__("uuid").UUID(item["id"])).one()
    db.refresh(stock)
    assert stock.quantity == 7  # 10 - 3


def test_cleaner_cannot_confirm(client, ctx):
    item = _create_item(client, ctx).json()
    _checked_in_stay(client, ctx)
    report_id = client.post(
        f"/api/v1/rooms/{ctx['room_id']}/minibar/check",
        headers=ctx["cleaner"],
        json={"result": "missing_items", "missing_items": [{"item_id": item["id"], "quantity": 1}]},
    ).json()["missing_reports"][0]["id"]
    res = client.post(f"/api/v1/minibar/missing-reports/{report_id}/confirm", headers=ctx["cleaner"])
    assert res.status_code == 403  # cleaner cannot charge


def test_audit_log_created_on_confirm(client, db, ctx):
    item = _create_item(client, ctx).json()
    _checked_in_stay(client, ctx)
    report_id = client.post(
        f"/api/v1/rooms/{ctx['room_id']}/minibar/check",
        headers=ctx["cleaner"],
        json={"result": "missing_items", "missing_items": [{"item_id": item["id"], "quantity": 1}]},
    ).json()["missing_reports"][0]["id"]
    client.post(f"/api/v1/minibar/missing-reports/{report_id}/confirm", headers=ctx["reception"])
    logs = db.query(AuditLog).filter(AuditLog.action == "minibar.missing_confirm").all()
    assert len(logs) == 1
    assert logs[0].entity_type == "minibar_missing_report"


def test_manager_stock_adjust_writes_audit(client, db, ctx):
    item = _create_item(client, ctx, stock=5).json()
    res = client.patch(
        f"/api/v1/minibar/items/{item['id']}", headers=ctx["mgr"], json={"stock_quantity": 20}
    )
    assert res.status_code == 200
    assert res.json()["stock_quantity"] == 20
    logs = db.query(AuditLog).filter(AuditLog.action == "minibar.item_update").all()
    assert len(logs) == 1


def test_police_cannot_access_minibar(client, make_user, ctx):
    make_user(Role.POLICE_OFFICER, "officer@example.com")
    ho = auth_headers(client, "officer@example.com")
    assert client.get(f"/api/v1/hotels/{ctx['hotel_id']}/minibar/items", headers=ho).status_code == 403


def test_tenant_isolation(client, db, make_user, ctx):
    other = _tenant_hotel_room(db, "tenant-b@example.com")
    make_user(Role.MANAGER, "mgr_b@example.com", tenant_id=other["tenant_id"])
    res = client.get(f"/api/v1/hotels/{ctx['hotel_id']}/minibar/items", headers=auth_headers(client, "mgr_b@example.com"))
    assert res.status_code == 404
