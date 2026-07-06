"""Police realm: watchlist, matching, alerts, isolation, and audit."""
import pytest

from tests.conftest import auth_headers
from app.models.user import UserHotelAccess
from app.modules.audit.models import AuditLog
from app.modules.hotels.models import Hotel
from app.modules.platform import service as platform_service
from app.modules.platform.schemas import OwnerCreate
from app.modules.police.models import PoliceWatchlistEntry
from app.modules.rooms.models import Room, RoomType
from app.rbac.roles import Role

# Fake test registry number (never a real one, per project rules).
WANTED = "ZZ11223344"
INNOCENT = "AA55667788"


def _tenant_hotel_room(db, email):
    owner = platform_service.create_owner(
        db,
        OwnerCreate(owner_type="organization", organization_name=email,
                    phone="+97600000000", email=email),
    )
    hotel = Hotel(tenant_id=owner.tenant_account.id, owner_id=owner.id,
                  name="Hotel A", city="Ulaanbaatar")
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
    make_user(Role.POLICE_OFFICER, "officer@example.com")
    make_user(Role.POLICE_ADMIN, "padmin@police.example")
    db.add(UserHotelAccess(user_id=recep.id, hotel_id=c["hotel_id"])); db.commit()
    c["reception"] = auth_headers(client, "recep@example.com")
    c["police"] = auth_headers(client, "officer@example.com")
    c["police_admin"] = auth_headers(client, "padmin@police.example")
    return c


def _register(client, ctx, registry):
    return client.post(
        f"/api/v1/hotels/{ctx['hotel_id']}/guest-registrations",
        headers=ctx["reception"],
        json={"registry_number": registry, "room_id": str(ctx["room_id"]),
              "source": "walk_in", "first_name": "Bat", "last_name": "Dorj"},
    )


def _watch(client, ctx, registry=WANTED, reason="Wanted for questioning"):
    return client.post(
        "/api/v1/police/watchlist", headers=ctx["police"],
        json={"registry_number": registry, "reason": reason},
    )


def test_watchlist_shows_full_number_but_stores_encrypted(client, db, ctx):
    res = _watch(client, ctx)
    assert res.status_code == 201, res.text
    body = res.json()
    # Police screens show the full number plainly…
    assert body["registry_number"] == WANTED
    # …but STORAGE stays hash + masked + ciphertext (never plaintext).
    entry = db.query(PoliceWatchlistEntry).one()
    assert entry.registry_hash != WANTED
    assert WANTED not in entry.registry_masked
    assert entry.registry_number_encrypted.startswith("gAAAA")  # Fernet ciphertext


def test_registration_then_watchlist_processing_creates_alert(client, ctx):
    _watch(client, ctx)
    _register(client, ctx, WANTED)   # enqueues a match event
    _register(client, ctx, INNOCENT)  # non-matching event

    res = client.get("/api/v1/police/alerts", headers=ctx["police"])
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["total"] == 1
    alert = body["items"][0]
    assert alert["status"] == "open"
    assert alert["hotel_name"] == "Hotel A"
    assert alert["registry_number"] == WANTED  # full number on police screens
    assert alert["room_number"] == "101"  # which room the guest went into
    assert alert["guest_name"] == "Bat Dorj"

    # The queue drained: both events processed.
    summary = client.get("/api/v1/police/summary", headers=ctx["police"]).json()
    assert summary["events_queued"] == 0
    assert summary["events_processed"] == 2
    assert summary["alerts_open"] == 1


def test_no_alert_for_registrations_before_watchlisting(client, ctx):
    # The guest registered BEFORE being put on the watchlist: adding the entry
    # must NOT create an alert (alerts mean "found after watchlisting").
    _register(client, ctx, WANTED)
    res = _watch(client, ctx)
    assert res.status_code == 201
    assert res.json()["open_alert_count"] == 0
    alerts = client.get("/api/v1/police/alerts", headers=ctx["police"]).json()
    assert alerts["total"] == 0

    # But a NEW registration after watchlisting does alert.
    _register(client, ctx, WANTED)
    alerts = client.get("/api/v1/police/alerts", headers=ctx["police"]).json()
    assert alerts["total"] == 1


def test_alert_detail_and_resolve(client, db, ctx):
    _watch(client, ctx)
    _register(client, ctx, WANTED)
    alert_id = client.get("/api/v1/police/alerts", headers=ctx["police"]).json()["items"][0]["id"]

    detail = client.get(f"/api/v1/police/alerts/{alert_id}", headers=ctx["police"])
    assert detail.status_code == 200, detail.text
    d = detail.json()
    assert d["registry_number"] == WANTED  # police's own watchlist input, decrypted
    assert d["guest_name"] == "Bat Dorj"
    assert d["hotel_name"] == "Hotel A"
    assert d["room_number"] == "101"
    # Viewing the detail is audited.
    assert db.query(AuditLog).filter(AuditLog.action == "police.alert.view").count() == 1

    resolved = client.post(
        f"/api/v1/police/alerts/{alert_id}/resolve", headers=ctx["police"],
        json={"note": "Checked, no action needed"},
    )
    assert resolved.status_code == 200
    assert resolved.json()["status"] == "resolved"
    # Resolving twice conflicts.
    again = client.post(
        f"/api/v1/police/alerts/{alert_id}/resolve", headers=ctx["police"], json={"note": "x"}
    )
    assert again.status_code == 409
    assert db.query(AuditLog).filter(AuditLog.action == "police.alert.resolve").count() == 1


def test_deactivated_entry_stops_matching(client, ctx):
    entry_id = _watch(client, ctx).json()["id"]
    client.post(f"/api/v1/police/watchlist/{entry_id}/deactivate", headers=ctx["police"])
    _register(client, ctx, WANTED)
    alerts = client.get("/api/v1/police/alerts", headers=ctx["police"]).json()
    assert alerts["total"] == 0  # inactive entries never match


def test_hotel_realm_blocked_from_police_apis(client, ctx):
    for method, path, body in [
        ("get", "/api/v1/police/alerts", None),
        ("get", "/api/v1/police/watchlist", None),
        ("post", "/api/v1/police/watchlist", {"registry_number": WANTED, "reason": "x"}),
        ("get", "/api/v1/police/summary", None),
        ("get", "/api/v1/police/audit", None),
    ]:
        res = getattr(client, method)(path, headers=ctx["reception"], **({"json": body} if body else {}))
        assert res.status_code == 403, f"{path} -> {res.status_code}"


def test_hotel_registration_response_carries_no_police_data(client, ctx):
    _watch(client, ctx)
    res = _register(client, ctx, WANTED)  # this guest IS on the watchlist
    assert res.status_code == 201
    text = res.text.lower()
    for needle in ("watchlist", "alert", "police", "match", "wanted"):
        assert needle not in text, f"hotel response leaked '{needle}'"


def test_police_audit_lists_police_actions_with_full_registry(client, db, ctx):
    _watch(client, ctx)
    _register(client, ctx, WANTED)
    client.get("/api/v1/police/alerts", headers=ctx["police"])
    res = client.get("/api/v1/police/audit", headers=ctx["police"])
    assert res.status_code == 200
    items = res.json()["items"]
    actions = {e["action"] for e in items}
    assert "police.watchlist.add" in actions
    assert all(a.startswith("police.") for a in actions)
    # Display resolves the FULL registry number (and the officer's name)…
    add_row = next(e for e in items if e["action"] == "police.watchlist.add")
    assert add_row["registry_number"] == WANTED
    assert add_row["actor_name"] == "officer@example.com"
    # …but the STORED audit context stays masked (no raw PII at rest).
    stored = db.query(AuditLog).filter(AuditLog.action == "police.watchlist.add").one()
    assert WANTED not in str(stored.context)


def test_registrations_feed_admin_only_with_full_data(client, db, ctx):
    _watch(client, ctx)
    _register(client, ctx, WANTED)
    _register(client, ctx, INNOCENT)
    client.get("/api/v1/police/alerts", headers=ctx["police"])  # drain queue → alert

    # Officer lacks POLICE_REGISTRATION_VIEW.
    assert client.get("/api/v1/police/registrations", headers=ctx["police"]).status_code == 403
    # Hotel realm blocked too.
    assert client.get("/api/v1/police/registrations", headers=ctx["reception"]).status_code == 403

    res = client.get("/api/v1/police/registrations", headers=ctx["police_admin"])
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["total"] == 2
    by_reg = {r["registry_number"]: r for r in body["items"]}
    assert by_reg[WANTED]["matched"] is True
    assert by_reg[INNOCENT]["matched"] is False
    assert by_reg[WANTED]["guest_name"] == "Bat Dorj"
    assert by_reg[WANTED]["room_number"] == "101"
    assert by_reg[WANTED]["hotel_name"] == "Hotel A"
    # Mass-PII view is audited.
    assert db.query(AuditLog).filter(AuditLog.action == "police.registrations.view").count() == 1


def test_registrations_and_matches_excel_exports(client, db, ctx):
    from io import BytesIO
    from openpyxl import load_workbook

    _watch(client, ctx)
    _register(client, ctx, WANTED)

    # Registrations export: admin only.
    assert client.get("/api/v1/police/registrations/export", headers=ctx["police"]).status_code == 403
    res = client.get("/api/v1/police/registrations/export", headers=ctx["police_admin"])
    assert res.status_code == 200
    assert res.content[:2] == b"PK"
    rows = list(load_workbook(BytesIO(res.content)).active.iter_rows(values_only=True))
    assert rows[0][1] == "Registry number"
    assert any(r[1] == WANTED and r[7] == "MATCHED" for r in rows[1:])

    # Matches export: any police role.
    res = client.get("/api/v1/police/matches/export", headers=ctx["police"])
    assert res.status_code == 200
    rows = list(load_workbook(BytesIO(res.content)).active.iter_rows(values_only=True))
    assert rows[0] == (
        "Matched at", "Registry number", "Guest name", "Phone",
        "Hotel", "City", "Room", "Status", "Resolved at",
    )
    assert any(r[1] == WANTED and r[6] == "101" for r in rows[1:])
    # Hotel realm blocked.
    assert client.get("/api/v1/police/matches/export", headers=ctx["reception"]).status_code == 403
    # Both exports audited.
    actions = {a.action for a in db.query(AuditLog).all()}
    assert "police.registrations.export" in actions
    assert "police.matches.export" in actions


def test_police_audit_excel_export(client, db, ctx):
    _watch(client, ctx)
    res = client.get("/api/v1/police/audit/export", headers=ctx["police"])
    assert res.status_code == 200
    assert res.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    assert "police-audit-" in res.headers["content-disposition"]
    assert res.content[:2] == b"PK"  # xlsx = zip container

    # The workbook contains the full registry number.
    from io import BytesIO
    from openpyxl import load_workbook

    ws = load_workbook(BytesIO(res.content)).active
    rows = list(ws.iter_rows(values_only=True))
    assert rows[0] == ("Timestamp", "Action", "Registry number", "Officer", "Details")
    assert any(r[2] == WANTED for r in rows[1:])

    # Exporting is itself audited.
    assert db.query(AuditLog).filter(AuditLog.action == "police.audit.export").count() == 1
    # Hotel realm cannot export.
    assert client.get("/api/v1/police/audit/export", headers=ctx["reception"]).status_code == 403
