"""Guest registration & check-in tests — focus on the security properties."""
import json
import uuid

import pytest

from tests.conftest import auth_headers
from app.core import crypto
from app.models.user import UserHotelAccess
from app.modules.guests.models import Guest
from app.modules.guests.enums import StayStatus
from app.modules.hotels.models import Hotel
from app.modules.platform import service as platform_service
from app.modules.platform.schemas import OwnerCreate
from app.modules.police_match.models import PoliceMatchEvent
from app.modules.rooms.enums import OccupancyStatus
from app.modules.rooms.models import Room, RoomType
from app.rbac.roles import Role

# Fake test registry number (never a real one, per project rules).
FAKE_REGISTRY = "AA00112233"


def _tenant_hotel_room(db, email):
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
    rt = RoomType(hotel_id=hotel.id, name="Std", base_price=100000)
    db.add(rt)
    db.commit()
    db.refresh(rt)
    room = Room(hotel_id=hotel.id, room_type_id=rt.id, room_number="101", floor=1)
    db.add(room)
    db.commit()
    db.refresh(room)
    return {
        "tenant_id": owner.tenant_account.id,
        "hotel_id": hotel.id,
        "room_id": room.id,
    }


@pytest.fixture()
def ctx(db, make_user, client):
    c = _tenant_hotel_room(db, "tenant-a@example.com")
    recep = make_user(Role.RECEPTION, "recep@example.com", tenant_id=c["tenant_id"])
    db.add(UserHotelAccess(user_id=recep.id, hotel_id=c["hotel_id"]))
    db.commit()
    c["reception"] = auth_headers(client, "recep@example.com")
    return c


def _register(client, headers, ctx, registry=FAKE_REGISTRY, **kw):
    body = {
        "registry_number": registry,
        "room_id": str(ctx["room_id"]),
        "source": "walk_in",
        "first_name": "Test",
        "last_name": "Guest",
        "phone": "+97699998888",
        **kw,
    }
    return client.post(
        f"/api/v1/hotels/{ctx['hotel_id']}/guest-registrations", headers=headers, json=body
    )


def test_reception_can_register_guest(client, ctx):
    res = _register(client, ctx["reception"], ctx)
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["source"] == "walk_in"
    assert body["guest"]["registry_masked"].endswith("2233")
    assert body["guest"]["first_name"] == "Test"  # decrypted for authorized user


def test_cleaner_cannot_register_guest(client, db, make_user, ctx):
    cleaner = make_user(Role.CLEANER, "cleaner@example.com", tenant_id=ctx["tenant_id"])
    db.add(UserHotelAccess(user_id=cleaner.id, hotel_id=ctx["hotel_id"]))
    db.commit()
    res = _register(client, auth_headers(client, "cleaner@example.com"), ctx)
    assert res.status_code == 403


def test_registry_hash_is_created(client, db, ctx):
    guest_id = _register(client, ctx["reception"], ctx).json()["guest"]["id"]
    guest = db.get(Guest, uuid.UUID(guest_id))
    expected = crypto.registry_hash(crypto.normalize_registry(FAKE_REGISTRY))
    assert guest.registry_hash == expected
    # raw number is encrypted at rest, not stored in plain text
    assert guest.registry_number_encrypted != FAKE_REGISTRY
    assert crypto.decrypt(guest.registry_number_encrypted) == FAKE_REGISTRY


def test_response_does_not_contain_raw_registry(client, ctx):
    body = _register(client, ctx["reception"], ctx).json()
    text = json.dumps(body)
    assert FAKE_REGISTRY not in text
    # only the masked form is present
    assert body["guest"]["registry_masked"] != FAKE_REGISTRY


def test_response_does_not_contain_police_match(client, db, ctx):
    body = _register(client, ctx["reception"], ctx).json()
    text = json.dumps(body).lower()
    for forbidden in ["wanted", "criminal", "risk", "watchlist", "police", "match_result"]:
        assert forbidden not in text
    # but a matching event WAS enqueued in the background (transactional outbox)
    events = db.query(PoliceMatchEvent).all()
    assert len(events) == 1
    assert events[0].registry_hash == crypto.registry_hash(
        crypto.normalize_registry(FAKE_REGISTRY)
    )
    assert events[0].status == "queued"


def test_room_becomes_occupied_after_check_in(client, db, ctx):
    reg_id = _register(client, ctx["reception"], ctx).json()["id"]
    res = client.post(
        f"/api/v1/guest-registrations/{reg_id}/check-in", headers=ctx["reception"]
    )
    assert res.status_code == 201, res.text
    stay = res.json()
    assert stay["status"] == "checked_in"
    assert "police" not in json.dumps(stay).lower()
    room = db.get(Room, ctx["room_id"])
    db.refresh(room)
    assert room.occupancy_status == OccupancyStatus.OCCUPIED


def test_double_check_in_conflicts(client, ctx):
    reg_id = _register(client, ctx["reception"], ctx).json()["id"]
    assert client.post(
        f"/api/v1/guest-registrations/{reg_id}/check-in", headers=ctx["reception"]
    ).status_code == 201
    assert client.post(
        f"/api/v1/guest-registrations/{reg_id}/check-in", headers=ctx["reception"]
    ).status_code == 409


def test_manager_can_view_but_not_register(client, db, make_user, ctx):
    reg_id = _register(client, ctx["reception"], ctx).json()["id"]
    client.post(f"/api/v1/guest-registrations/{reg_id}/check-in", headers=ctx["reception"])
    mgr = make_user(Role.MANAGER, "mgr@example.com", tenant_id=ctx["tenant_id"])
    db.add(UserHotelAccess(user_id=mgr.id, hotel_id=ctx["hotel_id"]))
    db.commit()
    hm = auth_headers(client, "mgr@example.com")
    assert client.get(f"/api/v1/hotels/{ctx['hotel_id']}/guest-stays", headers=hm).status_code == 200
    assert _register(client, hm, ctx).status_code == 403  # manager can't register


def test_tenant_isolation_on_stays(client, db, make_user, ctx):
    other = _tenant_hotel_room(db, "tenant-b@example.com")
    make_user(Role.TENANT_SUPER_ADMIN, "tsa_b@example.com", tenant_id=other["tenant_id"])
    hb = auth_headers(client, "tsa_b@example.com")
    res = client.get(f"/api/v1/hotels/{ctx['hotel_id']}/guest-stays", headers=hb)
    assert res.status_code == 404


def test_police_officer_cannot_access(client, make_user, ctx):
    make_user(Role.POLICE_OFFICER, "officer@example.com")
    ho = auth_headers(client, "officer@example.com")
    assert _register(client, ho, ctx).status_code == 403
    assert client.get(f"/api/v1/hotels/{ctx['hotel_id']}/guest-stays", headers=ho).status_code == 403


def test_returning_guest_deduped_by_hash(client, db, ctx):
    g1 = _register(client, ctx["reception"], ctx).json()["guest"]["id"]
    g2 = _register(client, ctx["reception"], ctx).json()["guest"]["id"]
    assert g1 == g2  # same registry -> same guest row within tenant
    assert db.query(Guest).count() == 1
