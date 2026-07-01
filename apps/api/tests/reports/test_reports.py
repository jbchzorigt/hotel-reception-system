"""Admin/manager report tests."""
import pytest

from tests.conftest import auth_headers
from app.models.user import UserHotelAccess
from app.modules.hotels.models import Hotel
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
def seeded(db, make_user, client):
    c = _tenant_hotel_room(db, "tenant-a@example.com")
    for em, role in [("admin@example.com", Role.ADMIN), ("mgr@example.com", Role.MANAGER),
                     ("recep@example.com", Role.RECEPTION), ("cleaner@example.com", Role.CLEANER)]:
        u = make_user(role, em, tenant_id=c["tenant_id"])
        db.add(UserHotelAccess(user_id=u.id, hotel_id=c["hotel_id"]))
    db.commit()
    c["admin"] = auth_headers(client, "admin@example.com")
    c["mgr"] = auth_headers(client, "mgr@example.com")
    c["reception"] = auth_headers(client, "recep@example.com")
    c["cleaner"] = auth_headers(client, "cleaner@example.com")

    hid = c["hotel_id"]
    # activity: shift -> minibar item + consumption -> checkout w/ cash payment -> close
    c["shift_id"] = client.post(f"/api/v1/hotels/{hid}/shifts/open", headers=c["reception"]).json()["id"]
    item = client.post(f"/api/v1/hotels/{hid}/minibar/items", headers=c["mgr"],
                       json={"name": "Cola", "price": "5000", "stock_quantity": 10}).json()
    c["item_id"] = item["id"]
    reg = client.post(f"/api/v1/hotels/{hid}/guest-registrations", headers=c["reception"],
                      json={"registry_number": "RPT0011", "room_id": str(c["room_id"]), "source": "walk_in"}).json()["id"]
    stay = client.post(f"/api/v1/guest-registrations/{reg}/check-in", headers=c["reception"]).json()["id"]
    client.post(f"/api/v1/guest-stays/{stay}/minibar/consumptions", headers=c["reception"],
                json={"item_id": item["id"], "quantity": 2})  # 10000
    client.post(f"/api/v1/guest-stays/{stay}/check-out", headers=c["reception"],
                json={"payment": {"method": "cash", "amount": "110000"}})  # room 100000 + minibar 10000
    client.post(f"/api/v1/shifts/{c['shift_id']}/close", headers=c["reception"], json={"actual_cash_total": "110000"})
    return c


R = "/api/v1/hotels/{hid}/reports"


# ---- access control (required) ----
def test_admin_sees_reports(client, seeded):
    hid = seeded["hotel_id"]
    for path in ["daily-summary", "revenue", "popular-rooms", "minibar-sales", "shifts", "housekeeping"]:
        res = client.get(f"{R.format(hid=hid)}/{path}", headers=seeded["admin"])
        assert res.status_code == 200, f"{path}: {res.text}"


def test_reception_sees_only_own_shift(client, seeded):
    hid = seeded["hotel_id"]
    res = client.get(f"{R.format(hid=hid)}/shifts", headers=seeded["reception"])
    assert res.status_code == 200
    body = res.json()
    assert body["scope"] == "own"
    # every shift shown was opened by this reception
    # (admin sees scope "all")
    admin_view = client.get(f"{R.format(hid=hid)}/shifts", headers=seeded["admin"]).json()
    assert admin_view["scope"] == "all"
    # reception blocked from financial + operational reports
    for path in ["daily-summary", "revenue", "popular-rooms", "minibar-sales", "housekeeping"]:
        assert client.get(f"{R.format(hid=hid)}/{path}", headers=seeded["reception"]).status_code == 403


def test_cleaner_blocked(client, seeded):
    hid = seeded["hotel_id"]
    for path in ["daily-summary", "revenue", "popular-rooms", "minibar-sales", "shifts", "housekeeping"]:
        assert client.get(f"{R.format(hid=hid)}/{path}", headers=seeded["cleaner"]).status_code == 403


def test_another_tenant_blocked(client, db, make_user, seeded):
    other = _tenant_hotel_room(db, "tenant-b@example.com")
    make_user(Role.ADMIN, "admin_b@example.com", tenant_id=other["tenant_id"])
    hb = auth_headers(client, "admin_b@example.com")
    hid = seeded["hotel_id"]
    for path in ["daily-summary", "revenue", "popular-rooms", "minibar-sales", "shifts", "housekeeping"]:
        assert client.get(f"{R.format(hid=hid)}/{path}", headers=hb).status_code == 404


def test_manager_operational_not_financial(client, seeded):
    hid = seeded["hotel_id"]
    # operational allowed
    for path in ["popular-rooms", "minibar-sales", "housekeeping", "shifts"]:
        assert client.get(f"{R.format(hid=hid)}/{path}", headers=seeded["mgr"]).status_code == 200
    # financial forbidden
    for path in ["daily-summary", "revenue"]:
        assert client.get(f"{R.format(hid=hid)}/{path}", headers=seeded["mgr"]).status_code == 403


def test_police_blocked(client, make_user, seeded):
    make_user(Role.POLICE_OFFICER, "officer@example.com")
    ho = auth_headers(client, "officer@example.com")
    hid = seeded["hotel_id"]
    assert client.get(f"{R.format(hid=hid)}/daily-summary", headers=ho).status_code == 403


# ---- correctness ----
def test_daily_summary_numbers(client, seeded):
    hid = seeded["hotel_id"]
    body = client.get(f"{R.format(hid=hid)}/daily-summary", headers=seeded["admin"]).json()
    assert body["check_ins"] == 1
    assert body["check_outs"] == 1
    assert body["payments"]["cash_total"] == "110000.00"
    assert body["payments"]["revenue_total"] == "110000.00"


def test_revenue_report(client, seeded):
    hid = seeded["hotel_id"]
    body = client.get(f"{R.format(hid=hid)}/revenue", headers=seeded["admin"]).json()
    assert body["totals"]["cash_total"] == "110000.00"
    assert len(body["days"]) == 1


def test_minibar_sales_report(client, seeded):
    hid = seeded["hotel_id"]
    body = client.get(f"{R.format(hid=hid)}/minibar-sales", headers=seeded["admin"]).json()
    top = body["top_products"][0]
    assert top["quantity_sold"] == 2
    assert top["amount_sold"] == "10000.00"
    mv = next(m for m in body["stock_movement"] if m["item_id"] == seeded["item_id"])
    assert mv["current_stock"] == 8  # 10 - 2


def test_popular_rooms_report(client, seeded):
    hid = seeded["hotel_id"]
    body = client.get(f"{R.format(hid=hid)}/popular-rooms", headers=seeded["admin"]).json()
    assert body["most_occupied_rooms"][0]["stay_count"] == 1
    assert body["most_demanded_room_types"][0]["stay_count"] == 1


def test_shift_report_totals(client, seeded):
    hid = seeded["hotel_id"]
    body = client.get(f"{R.format(hid=hid)}/shifts", headers=seeded["admin"]).json()
    sh = body["shifts"][0]
    assert sh["status"] == "closed"
    assert sh["cash_total"] == "110000.00"
    assert sh["room_charge_total"] == "100000.00"
    assert sh["minibar_total"] == "10000.00"


def test_housekeeping_report(client, seeded):
    hid = seeded["hotel_id"]
    body = client.get(f"{R.format(hid=hid)}/housekeeping", headers=seeded["admin"]).json()
    # checkout created a pending cleaning task; room is dirty -> not ready
    assert body["task_completion"]["pending"] == 1
    assert body["room_readiness"]["ready"] == 0
    assert body["room_readiness"]["dirty"] == 1
