"""Reception shift tests."""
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
def ctx(db, make_user, client):
    c = _tenant_hotel_room(db, "tenant-a@example.com")
    recep = make_user(Role.RECEPTION, "recep@example.com", tenant_id=c["tenant_id"])
    db.add(UserHotelAccess(user_id=recep.id, hotel_id=c["hotel_id"])); db.commit()
    c["reception"] = auth_headers(client, "recep@example.com")
    return c


def _open(client, ctx, headers=None):
    return client.post(f"/api/v1/hotels/{ctx['hotel_id']}/shifts/open", headers=headers or ctx["reception"])


def test_open_shift(client, ctx):
    res = _open(client, ctx)
    assert res.status_code == 201, res.text
    assert res.json()["status"] == "open"
    assert res.json()["opened_at"]


def test_prevent_duplicate_open_shift(client, ctx):
    assert _open(client, ctx).status_code == 201
    assert _open(client, ctx).status_code == 409  # already open


def test_cleaner_cannot_access_shift(client, db, make_user, ctx):
    cl = make_user(Role.CLEANER, "cleaner@example.com", tenant_id=ctx["tenant_id"])
    db.add(UserHotelAccess(user_id=cl.id, hotel_id=ctx["hotel_id"])); db.commit()
    hc = auth_headers(client, "cleaner@example.com")
    assert _open(client, ctx, headers=hc).status_code == 403
    assert client.get(f"/api/v1/hotels/{ctx['hotel_id']}/shifts", headers=hc).status_code == 403


def test_police_cannot_access_shift(client, make_user, ctx):
    make_user(Role.POLICE_OFFICER, "officer@example.com")
    assert _open(client, ctx, headers=auth_headers(client, "officer@example.com")).status_code == 403


def _register_checkin_checkout(client, ctx, registry, method, amount):
    reg = client.post(
        f"/api/v1/hotels/{ctx['hotel_id']}/guest-registrations",
        headers=ctx["reception"],
        json={"registry_number": registry, "room_id": str(ctx["room_id"]), "source": "walk_in"},
    ).json()["id"]
    stay = client.post(f"/api/v1/guest-registrations/{reg}/check-in", headers=ctx["reception"]).json()["id"]
    client.post(
        f"/api/v1/guest-stays/{stay}/check-out",
        headers=ctx["reception"],
        json={"payment": {"method": method, "amount": amount}},
    )


def test_close_shift_calculates_totals(client, ctx):
    shift_id = _open(client, ctx).json()["id"]
    # two checkouts during the shift (checkout leaves the room vacant for reuse):
    # one paid in cash, one by card — each a 100000 room charge.
    _register_checkin_checkout(client, ctx, "AA00000001", "cash", "100000")
    _register_checkin_checkout(client, ctx, "BB00000002", "card", "100000")

    res = client.post(
        f"/api/v1/shifts/{shift_id}/close",
        headers=ctx["reception"],
        json={"actual_cash_total": "100000"},
    )
    assert res.status_code == 200, res.text
    body = res.json()
    t = body["totals"]
    assert t["cash_total"] == "100000.00"
    assert t["card_total"] == "100000.00"
    assert t["room_charge_total"] == "200000.00"  # two room charges
    assert body["expected_cash_total"] == "100000.00"
    assert body["cash_difference"] == "0.00"
    assert body["status"] == "closed"


def test_cash_difference_requires_note(client, ctx):
    shift_id = _open(client, ctx).json()["id"]
    _register_checkin_checkout(client, ctx, "CC00000003", "cash", "100000")
    # actual (90000) != expected (100000) with no note -> 400
    res = client.post(
        f"/api/v1/shifts/{shift_id}/close",
        headers=ctx["reception"],
        json={"actual_cash_total": "90000"},
    )
    assert res.status_code == 400
    # with a note it succeeds and records the difference
    res2 = client.post(
        f"/api/v1/shifts/{shift_id}/close",
        headers=ctx["reception"],
        json={"actual_cash_total": "90000", "notes": "Drawer short, investigating"},
    )
    assert res2.status_code == 200
    assert res2.json()["cash_difference"] == "-10000.00"


def test_admin_can_approve_shift(client, db, make_user, ctx):
    shift_id = _open(client, ctx).json()["id"]
    client.post(
        f"/api/v1/shifts/{shift_id}/close",
        headers=ctx["reception"],
        json={"actual_cash_total": "0"},
    )
    make_user(Role.ADMIN, "admin@example.com", tenant_id=ctx["tenant_id"])  # tenant-wide
    res = client.post(f"/api/v1/shifts/{shift_id}/approve", headers=auth_headers(client, "admin@example.com"), json={})
    assert res.status_code == 200
    assert res.json()["status"] == "approved"


def test_reception_cannot_approve(client, ctx):
    shift_id = _open(client, ctx).json()["id"]
    client.post(f"/api/v1/shifts/{shift_id}/close", headers=ctx["reception"], json={"actual_cash_total": "0"})
    res = client.post(f"/api/v1/shifts/{shift_id}/approve", headers=ctx["reception"], json={})
    assert res.status_code == 403  # reception lacks SHIFT_APPROVE


def test_handover_sets_pending(client, db, make_user, ctx):
    shift_id = _open(client, ctx).json()["id"]
    other = make_user(Role.RECEPTION, "recep2@example.com", tenant_id=ctx["tenant_id"])
    db.add(UserHotelAccess(user_id=other.id, hotel_id=ctx["hotel_id"])); db.commit()
    res = client.post(
        f"/api/v1/shifts/{shift_id}/handover",
        headers=ctx["reception"],
        json={"handover_to_user_id": str(other.id), "note": "See you"},
    )
    assert res.status_code == 200
    assert res.json()["status"] == "pending_handover"
    assert res.json()["handover_to_user_id"] == str(other.id)


def test_tenant_isolation(client, db, make_user, ctx):
    other = _tenant_hotel_room(db, "tenant-b@example.com")
    make_user(Role.TENANT_SUPER_ADMIN, "tsa_b@example.com", tenant_id=other["tenant_id"])
    res = client.get(
        f"/api/v1/hotels/{ctx['hotel_id']}/shifts",
        headers=auth_headers(client, "tsa_b@example.com"),
    )
    assert res.status_code == 404
