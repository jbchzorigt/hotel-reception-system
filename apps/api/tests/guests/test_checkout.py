"""Check-out flow tests."""
import json
import uuid

import pytest

from tests.conftest import auth_headers
from app.models.user import UserHotelAccess
from app.modules.audit.models import AuditLog
from app.modules.billing.models import Invoice, Payment
from app.modules.housekeeping.models import CleaningTask
from app.modules.hotels.models import Hotel
from app.modules.platform import service as platform_service
from app.modules.platform.schemas import OwnerCreate
from app.modules.rooms.enums import CleaningStatus, MinibarStatus, OccupancyStatus
from app.modules.rooms.models import Room, RoomType
from app.rbac.roles import Role

FAKE_REGISTRY = "BB22334455"


def _tenant_hotel_room(db, email):
    owner = platform_service.create_owner(
        db,
        OwnerCreate(owner_type="organization", organization_name=email, phone="+97600000000", email=email),
    )
    hotel = Hotel(tenant_id=owner.tenant_account.id, owner_id=owner.id, name="Hotel")
    db.add(hotel); db.commit(); db.refresh(hotel)
    rt = RoomType(hotel_id=hotel.id, name="Std", base_price=120000)
    db.add(rt); db.commit(); db.refresh(rt)
    room = Room(hotel_id=hotel.id, room_type_id=rt.id, room_number="101", floor=1)
    db.add(room); db.commit(); db.refresh(room)
    return {"tenant_id": owner.tenant_account.id, "hotel_id": hotel.id, "room_id": room.id}


@pytest.fixture()
def stay(db, make_user, client):
    """A checked-in guest, returning ctx + the stay id + reception headers."""
    c = _tenant_hotel_room(db, "tenant-a@example.com")
    recep = make_user(Role.RECEPTION, "recep@example.com", tenant_id=c["tenant_id"])
    db.add(UserHotelAccess(user_id=recep.id, hotel_id=c["hotel_id"])); db.commit()
    c["reception"] = auth_headers(client, "recep@example.com")
    reg = client.post(
        f"/api/v1/hotels/{c['hotel_id']}/guest-registrations",
        headers=c["reception"],
        json={"registry_number": FAKE_REGISTRY, "room_id": str(c["room_id"]), "source": "walk_in", "first_name": "A", "last_name": "B"},
    ).json()
    chk = client.post(f"/api/v1/guest-registrations/{reg['id']}/check-in", headers=c["reception"]).json()
    c["stay_id"] = chk["id"]
    return c


def _checkout(client, c, headers=None, payment=None):
    body = {"payment": payment} if payment else {}
    return client.post(
        f"/api/v1/guest-stays/{c['stay_id']}/check-out",
        headers=headers or c["reception"],
        json=body,
    )


def test_checkout_sets_room_vacant(client, db, stay):
    res = _checkout(client, stay)
    assert res.status_code == 200, res.text
    assert res.json()["stay"]["status"] == "checked_out"
    room = db.get(Room, stay["room_id"]); db.refresh(room)
    assert room.occupancy_status == OccupancyStatus.VACANT


def test_checkout_sets_cleaning_dirty(client, db, stay):
    _checkout(client, stay)
    room = db.get(Room, stay["room_id"]); db.refresh(room)
    assert room.cleaning_status == CleaningStatus.DIRTY
    assert room.is_ready is False  # not ready until cleaned + minibar full


def test_checkout_sets_minibar_unchecked(client, db, stay):
    _checkout(client, stay)
    room = db.get(Room, stay["room_id"]); db.refresh(room)
    assert room.minibar_status == MinibarStatus.UNCHECKED


def test_checkout_creates_housekeeping_task(client, db, stay):
    res = _checkout(client, stay)
    task_id = res.json()["housekeeping_task"]["id"]
    task = db.get(CleaningTask, uuid.UUID(task_id))
    assert task is not None
    assert task.status == "pending"
    assert task.source == "checkout"
    assert str(task.room_id) == str(stay["room_id"])


def test_checkout_writes_audit_log(client, db, stay):
    _checkout(client, stay)
    logs = db.query(AuditLog).filter(AuditLog.action == "guest.check_out").all()
    assert len(logs) == 1
    assert logs[0].entity_type == "guest_stay"
    assert str(logs[0].entity_id) == str(stay["stay_id"])
    assert logs[0].hotel_id == stay["hotel_id"]


def test_checkout_calculates_invoice_and_payment(client, db, stay):
    res = _checkout(client, stay, payment={"method": "cash", "amount": "120000"})
    inv = res.json()["invoice"]
    assert inv["nights"] == 1
    assert inv["room_charge"] == "120000.00"
    assert inv["total_amount"] == "120000.00"
    assert inv["payment_status"] == "paid"
    # persisted invoice + payment ledger
    assert db.query(Invoice).count() == 1
    assert db.query(Payment).count() == 1


def test_checkout_unpaid_when_no_payment(client, stay):
    res = _checkout(client, stay)
    assert res.json()["invoice"]["payment_status"] == "unpaid"


def test_checkout_response_has_no_police_data(client, stay):
    res = _checkout(client, stay, payment={"method": "qpay", "amount": "120000"})
    text = json.dumps(res.json()).lower()
    for forbidden in ["wanted", "criminal", "risk", "watchlist", "police", "match_result"]:
        assert forbidden not in text
    # raw registry not leaked either
    assert FAKE_REGISTRY not in json.dumps(res.json())


def test_manager_can_checkout(client, db, make_user, stay):
    mgr = make_user(Role.MANAGER, "mgr@example.com", tenant_id=stay["tenant_id"])
    db.add(UserHotelAccess(user_id=mgr.id, hotel_id=stay["hotel_id"])); db.commit()
    res = _checkout(client, stay, headers=auth_headers(client, "mgr@example.com"))
    assert res.status_code == 200


def test_cleaner_cannot_checkout(client, db, make_user, stay):
    cl = make_user(Role.CLEANER, "cleaner@example.com", tenant_id=stay["tenant_id"])
    db.add(UserHotelAccess(user_id=cl.id, hotel_id=stay["hotel_id"])); db.commit()
    res = _checkout(client, stay, headers=auth_headers(client, "cleaner@example.com"))
    assert res.status_code == 403


def test_police_cannot_checkout(client, make_user, stay):
    make_user(Role.POLICE_OFFICER, "officer@example.com")
    res = _checkout(client, stay, headers=auth_headers(client, "officer@example.com"))
    assert res.status_code == 403


def test_double_checkout_conflicts(client, stay):
    assert _checkout(client, stay).status_code == 200
    assert _checkout(client, stay).status_code == 409
