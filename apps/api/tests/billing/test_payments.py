"""Hotel guest payment tests."""
import pytest

from tests.conftest import auth_headers
from app.models.user import UserHotelAccess
from app.modules.audit.models import AuditLog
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
def inv(db, make_user, client):
    """An unpaid invoice from a checkout, plus an open shift + reception headers."""
    c = _tenant_hotel_room(db, "tenant-a@example.com")
    recep = make_user(Role.RECEPTION, "recep@example.com", tenant_id=c["tenant_id"])
    db.add(UserHotelAccess(user_id=recep.id, hotel_id=c["hotel_id"])); db.commit()
    c["reception"] = auth_headers(client, "recep@example.com")
    c["shift_id"] = client.post(f"/api/v1/hotels/{c['hotel_id']}/shifts/open", headers=c["reception"]).json()["id"]
    reg = client.post(
        f"/api/v1/hotels/{c['hotel_id']}/guest-registrations",
        headers=c["reception"],
        json={"registry_number": "PP00110022", "room_id": str(c["room_id"]), "source": "walk_in"},
    ).json()["id"]
    stay = client.post(f"/api/v1/guest-registrations/{reg}/check-in", headers=c["reception"]).json()["id"]
    # check out with NO payment -> unpaid invoice
    out = client.post(f"/api/v1/guest-stays/{stay}/check-out", headers=c["reception"], json={}).json()
    c["invoice_id"] = out["invoice"]["id"]
    return c


def _pay(client, inv, headers=None, **body):
    return client.post(
        f"/api/v1/invoices/{inv['invoice_id']}/payments", headers=headers or inv["reception"], json=body
    )


def test_cash_payment_links_to_shift(client, inv):
    res = _pay(client, inv, method="cash", amount="100000", shift_id=inv["shift_id"])
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["method"] == "cash"
    assert body["status"] == "paid"
    assert body["shift_id"] == inv["shift_id"]


def test_cash_payment_requires_shift(client, inv):
    res = _pay(client, inv, method="cash", amount="100000")  # no shift
    assert res.status_code == 400


def test_qpay_payment_can_be_mocked(client, inv):
    res = _pay(client, inv, method="qpay", amount="100000")
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["method"] == "qpay"
    assert body["status"] == "paid"  # mock provider reports paid
    assert body["provider_reference"] and body["provider_reference"].startswith("MOCK-INV")


def test_card_payment_recorded(client, inv):
    res = _pay(client, inv, method="card", amount="100000", provider_reference="TERM-4821")
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["method"] == "card"
    assert body["status"] == "paid"
    assert body["provider_reference"] == "TERM-4821"


def test_card_payment_autolinks_to_open_shift(client, inv):
    # No shift_id passed, but the reception has an open shift -> M3 auto-links it.
    res = _pay(client, inv, method="card", amount="100000")
    assert res.status_code == 201, res.text
    assert res.json()["shift_id"] == inv["shift_id"]
    # And it shows up in that shift's card_total for reconciliation.
    shifts = client.get(
        f"/api/v1/hotels/{inv['hotel_id']}/shifts", headers=inv["reception"]
    ).json()["items"]
    this_shift = next(s for s in shifts if s["id"] == inv["shift_id"])
    assert this_shift["totals"]["card_total"] == "100000.00"


def test_noncash_payment_without_open_shift_is_unlinked(client, db, make_user, inv):
    # A second reception with no open shift takes a card payment with no shift_id:
    # still allowed, just unlinked — reconciliation only applies while a shift is open.
    r2 = make_user(Role.RECEPTION, "recep2-noshift@example.com", tenant_id=inv["tenant_id"])
    db.add(UserHotelAccess(user_id=r2.id, hotel_id=inv["hotel_id"])); db.commit()
    h2 = auth_headers(client, "recep2-noshift@example.com")
    res = _pay(client, inv, headers=h2, method="card", amount="100000")
    assert res.status_code == 201, res.text
    assert res.json()["shift_id"] is None


def test_invoice_status_becomes_paid(client, inv):
    _pay(client, inv, method="card", amount="100000")
    detail = client.get(f"/api/v1/invoices/{inv['invoice_id']}", headers=inv["reception"]).json()
    assert detail["payment_status"] == "paid"
    assert len(detail["payments"]) == 1
    assert detail["total_amount"] == "100000.00"


def test_partial_payment_marks_partially_paid(client, inv):
    _pay(client, inv, method="cash", amount="40000", shift_id=inv["shift_id"])
    detail = client.get(f"/api/v1/invoices/{inv['invoice_id']}", headers=inv["reception"]).json()
    assert detail["payment_status"] == "partially_paid"


def test_cleaner_cannot_access_invoice(client, db, make_user, inv):
    cl = make_user(Role.CLEANER, "cleaner@example.com", tenant_id=inv["tenant_id"])
    db.add(UserHotelAccess(user_id=cl.id, hotel_id=inv["hotel_id"])); db.commit()
    hc = auth_headers(client, "cleaner@example.com")
    assert client.get(f"/api/v1/invoices/{inv['invoice_id']}", headers=hc).status_code == 403
    assert _pay(client, inv, headers=hc, method="cash", amount="1", shift_id=inv["shift_id"]).status_code == 403


def test_police_cannot_access_invoice(client, make_user, inv):
    make_user(Role.POLICE_OFFICER, "officer@example.com")
    ho = auth_headers(client, "officer@example.com")
    assert client.get(f"/api/v1/invoices/{inv['invoice_id']}", headers=ho).status_code == 403


def test_admin_can_view_payment_reports(client, db, make_user, inv):
    _pay(client, inv, method="card", amount="100000")
    make_user(Role.ADMIN, "admin@example.com", tenant_id=inv["tenant_id"])  # tenant-wide
    res = client.get(f"/api/v1/hotels/{inv['hotel_id']}/payments", headers=auth_headers(client, "admin@example.com"))
    assert res.status_code == 200
    assert res.json()["total"] == 1


def test_manager_can_correct_payment_with_audit(client, db, make_user, inv):
    pid = _pay(client, inv, method="cash", amount="100000", shift_id=inv["shift_id"]).json()["id"]
    mgr = make_user(Role.MANAGER, "mgr@example.com", tenant_id=inv["tenant_id"])
    db.add(UserHotelAccess(user_id=mgr.id, hotel_id=inv["hotel_id"])); db.commit()
    hm = auth_headers(client, "mgr@example.com")
    res = client.patch(
        f"/api/v1/payments/{pid}/correct",
        headers=hm,
        json={"amount": "90000", "note": "Overcharged by 10000"},
    )
    assert res.status_code == 200, res.text
    assert res.json()["amount"] == "90000.00"
    logs = db.query(AuditLog).filter(AuditLog.action == "payment.correct").all()
    assert len(logs) == 1


def test_reception_cannot_correct_payment(client, inv):
    pid = _pay(client, inv, method="cash", amount="100000", shift_id=inv["shift_id"]).json()["id"]
    res = client.patch(f"/api/v1/payments/{pid}/correct", headers=inv["reception"], json={"amount": "1", "note": "x"})
    assert res.status_code == 403  # reception lacks PAYMENT_CORRECT


def test_tenant_isolation_on_invoice(client, db, make_user, inv):
    other = _tenant_hotel_room(db, "tenant-b@example.com")
    make_user(Role.TENANT_SUPER_ADMIN, "tsa_b@example.com", tenant_id=other["tenant_id"])
    res = client.get(f"/api/v1/invoices/{inv['invoice_id']}", headers=auth_headers(client, "tsa_b@example.com"))
    assert res.status_code == 404
