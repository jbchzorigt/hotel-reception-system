"""Housekeeping cleaning-task tests: queue, start/complete, RBAC, room status."""
import pytest

from tests.conftest import auth_headers
from app.models.user import UserHotelAccess
from app.modules.audit.models import AuditLog
from app.modules.hotels.models import Hotel
from app.modules.housekeeping.models import CleaningTask
from app.modules.platform import service as platform_service
from app.modules.platform.schemas import OwnerCreate
from app.modules.rooms.models import Room, RoomType
from app.rbac.roles import Role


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
    return {"tenant_id": owner.tenant_account.id, "hotel_id": hotel.id, "room_id": room.id}


@pytest.fixture()
def ctx(db, make_user, client):
    """A checked-out stay (which creates a cleaning task) + reception & cleaner."""
    c = _tenant_hotel_room(db, "tenant-a@example.com")
    recep = make_user(Role.RECEPTION, "recep@example.com", tenant_id=c["tenant_id"])
    cleaner = make_user(Role.CLEANER, "cleaner@example.com", tenant_id=c["tenant_id"])
    db.add(UserHotelAccess(user_id=recep.id, hotel_id=c["hotel_id"]))
    db.add(UserHotelAccess(user_id=cleaner.id, hotel_id=c["hotel_id"]))
    db.commit()
    c["reception"] = auth_headers(client, "recep@example.com")
    c["cleaner"] = auth_headers(client, "cleaner@example.com")

    reg = client.post(
        f"/api/v1/hotels/{c['hotel_id']}/guest-registrations", headers=c["reception"],
        json={"registry_number": "PP00110022", "room_id": str(c["room_id"]), "source": "walk_in"},
    ).json()["id"]
    stay = client.post(f"/api/v1/guest-registrations/{reg}/check-in", headers=c["reception"]).json()["id"]
    client.post(f"/api/v1/guest-stays/{stay}/check-out", headers=c["reception"], json={})
    return c


def _tasks(client, ctx, who="cleaner"):
    return client.get(f"/api/v1/hotels/{ctx['hotel_id']}/cleaning-tasks", headers=ctx[who])


def test_checkout_creates_a_pending_task(client, ctx):
    res = _tasks(client, ctx)
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["total"] == 1
    task = body["items"][0]
    assert task["status"] == "pending"
    assert task["source"] == "checkout"
    assert task["room_number"] == "101"


def test_cleaner_start_and_complete(client, db, ctx):
    task_id = _tasks(client, ctx).json()["items"][0]["id"]

    started = client.post(f"/api/v1/cleaning-tasks/{task_id}/start", headers=ctx["cleaner"])
    assert started.status_code == 200, started.text
    assert started.json()["status"] == "in_progress"
    # Room flips to cleaning_in_progress.
    board = client.get(f"/api/v1/hotels/{ctx['hotel_id']}/room-board", headers=ctx["cleaner"]).json()
    assert board["rooms"][0]["cleaning_status"] == "cleaning_in_progress"

    done = client.post(
        f"/api/v1/cleaning-tasks/{task_id}/complete", headers=ctx["cleaner"],
        json={"notes": "Cleaned and restocked"},
    )
    assert done.status_code == 200, done.text
    assert done.json()["status"] == "completed"
    assert done.json()["completed_at"] is not None
    board = client.get(f"/api/v1/hotels/{ctx['hotel_id']}/room-board", headers=ctx["cleaner"]).json()
    assert board["rooms"][0]["cleaning_status"] == "clean"

    actions = [r.action for r in db.query(AuditLog).all()]
    assert "cleaning.start" in actions
    assert "cleaning.complete" in actions


def test_reception_cannot_perform(client, ctx):
    task_id = _tasks(client, ctx, who="reception").json()["items"][0]["id"]
    res = client.post(f"/api/v1/cleaning-tasks/{task_id}/start", headers=ctx["reception"])
    assert res.status_code == 403  # reception lacks CLEANING_PERFORM


def test_complete_twice_conflicts(client, ctx):
    task_id = _tasks(client, ctx).json()["items"][0]["id"]
    client.post(f"/api/v1/cleaning-tasks/{task_id}/complete", headers=ctx["cleaner"])
    again = client.post(f"/api/v1/cleaning-tasks/{task_id}/complete", headers=ctx["cleaner"])
    assert again.status_code == 409


def test_cross_tenant_task_not_found(client, db, make_user, ctx):
    other = _tenant_hotel_room(db, "tenant-b@example.com")
    cl_b = make_user(Role.CLEANER, "cleaner-b@example.com", tenant_id=other["tenant_id"])
    db.add(UserHotelAccess(user_id=cl_b.id, hotel_id=other["hotel_id"])); db.commit()
    hb = auth_headers(client, "cleaner-b@example.com")
    task_id = _tasks(client, ctx).json()["items"][0]["id"]
    res = client.post(f"/api/v1/cleaning-tasks/{task_id}/start", headers=hb)
    assert res.status_code == 404  # cross-tenant -> 404
