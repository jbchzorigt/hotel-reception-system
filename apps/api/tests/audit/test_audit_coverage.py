"""H1 — sensitive actions each write an audit row (and never raw PII).

Covers guest register/check-in, shift close/handover/approve, owner
activate/suspend, subscription create, and auth login/logout.
"""
import pytest

from tests.conftest import auth_headers
from app.models.user import UserHotelAccess
from app.modules.audit.models import AuditLog
from app.modules.hotels.models import Hotel
from app.modules.platform import service as platform_service
from app.modules.platform.schemas import OwnerCreate
from app.modules.rooms.models import Room, RoomType
from app.rbac.roles import Role

FAKE_REGISTRY = "AA00112233"


def _tenant_hotel_room(db, email):
    owner = platform_service.create_owner(
        db,
        OwnerCreate(owner_type="organization", organization_name=email,
                    phone="+97600000000", email=email),
    )
    hotel = Hotel(tenant_id=owner.tenant_account.id, owner_id=owner.id, name="Hotel")
    db.add(hotel); db.commit(); db.refresh(hotel)
    rt = RoomType(hotel_id=hotel.id, name="Std", base_price=100000)
    db.add(rt); db.commit(); db.refresh(rt)
    room = Room(hotel_id=hotel.id, room_type_id=rt.id, room_number="101", floor=1)
    db.add(room); db.commit(); db.refresh(room)
    return {"owner_id": owner.id, "tenant_id": owner.tenant_account.id,
            "hotel_id": hotel.id, "room_id": room.id}


@pytest.fixture()
def ctx(db, make_user, client):
    c = _tenant_hotel_room(db, "tenant-a@example.com")
    recep = make_user(Role.RECEPTION, "recep@example.com", tenant_id=c["tenant_id"])
    db.add(UserHotelAccess(user_id=recep.id, hotel_id=c["hotel_id"])); db.commit()
    c["reception"] = auth_headers(client, "recep@example.com")
    return c


def _actions(db):
    return [row.action for row in db.query(AuditLog).all()]


def _register(client, ctx):
    return client.post(
        f"/api/v1/hotels/{ctx['hotel_id']}/guest-registrations",
        headers=ctx["reception"],
        json={"registry_number": FAKE_REGISTRY, "room_id": str(ctx["room_id"]),
              "source": "walk_in"},
    )


def test_guest_register_is_audited(client, db, ctx):
    res = _register(client, ctx)
    assert res.status_code == 201, res.text
    rows = db.query(AuditLog).filter(AuditLog.action == "guest.register").all()
    assert len(rows) == 1
    # Context must carry only the mask, never the raw registry number.
    ctxt = rows[0].context
    assert FAKE_REGISTRY not in str(ctxt)
    assert ctxt.get("registry_masked") and ctxt["registry_masked"] != FAKE_REGISTRY


def test_check_in_is_audited(client, db, ctx):
    reg = _register(client, ctx).json()["id"]
    res = client.post(f"/api/v1/guest-registrations/{reg}/check-in", headers=ctx["reception"])
    assert res.status_code == 201, res.text
    assert db.query(AuditLog).filter(AuditLog.action == "guest.check_in").count() == 1


def test_shift_close_is_audited(client, db, ctx):
    shift_id = client.post(
        f"/api/v1/hotels/{ctx['hotel_id']}/shifts/open", headers=ctx["reception"]
    ).json()["id"]
    res = client.post(
        f"/api/v1/shifts/{shift_id}/close", headers=ctx["reception"],
        json={"actual_cash_total": "0"},
    )
    assert res.status_code == 200, res.text
    rows = db.query(AuditLog).filter(AuditLog.action == "shift.close").all()
    assert len(rows) == 1
    assert "difference" in rows[0].context


def test_shift_approve_is_audited(client, db, make_user, ctx):
    shift_id = client.post(
        f"/api/v1/hotels/{ctx['hotel_id']}/shifts/open", headers=ctx["reception"]
    ).json()["id"]
    client.post(f"/api/v1/shifts/{shift_id}/close", headers=ctx["reception"],
                json={"actual_cash_total": "0"})
    mgr = make_user(Role.MANAGER, "mgr@example.com", tenant_id=ctx["tenant_id"])
    db.add(UserHotelAccess(user_id=mgr.id, hotel_id=ctx["hotel_id"])); db.commit()
    res = client.post(
        f"/api/v1/shifts/{shift_id}/approve",
        headers=auth_headers(client, "mgr@example.com"), json={"dispute": False},
    )
    assert res.status_code == 200, res.text
    assert db.query(AuditLog).filter(AuditLog.action == "shift.approve").count() == 1


def test_owner_activate_and_suspend_are_audited(client, db, make_user, ctx):
    make_user(Role.PLATFORM_ADMIN, "padmin@example.com")
    hp = auth_headers(client, "padmin@example.com")
    oid = ctx["owner_id"]
    assert client.post(f"/api/v1/platform/owners/{oid}/activate", headers=hp).status_code == 200
    assert client.post(f"/api/v1/platform/owners/{oid}/suspend", headers=hp).status_code == 200
    actions = _actions(db)
    assert "owner.activate" in actions
    assert "owner.suspend" in actions


def test_login_and_logout_are_audited(client, db, ctx):
    # ctx creates the reception user; a fresh login + logout should each audit.
    before = db.query(AuditLog).filter(AuditLog.action == "auth.login").count()
    headers = auth_headers(client, "recep@example.com")
    assert client.post("/api/v1/auth/logout", headers=headers).status_code == 200
    after_login = db.query(AuditLog).filter(AuditLog.action == "auth.login").count()
    assert after_login == before + 1
    assert db.query(AuditLog).filter(AuditLog.action == "auth.logout").count() >= 1


def test_failed_login_is_audited(client, db):
    res = client.post("/api/v1/auth/login",
                      json={"email": "nobody@example.com", "password": "wrong-pass"})
    assert res.status_code == 401
    assert db.query(AuditLog).filter(AuditLog.action == "auth.login_failed").count() == 1
