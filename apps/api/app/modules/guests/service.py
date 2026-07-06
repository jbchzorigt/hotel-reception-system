"""Guest registration and check-in business logic.

Security properties enforced here:
- The raw registry number is normalized, HMAC-hashed, masked, and encrypted; the
  plaintext is never persisted and never returned (hotel users see the mask only).
- A police-matching event is enqueued in the SAME transaction as registration
  (transactional outbox). No match result is ever read or returned to the caller.
- Check-in flips the room to `occupied` and links the stay to the open reception
  shift when one exists.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core import crypto
from app.dependencies.auth import CurrentUser
from app.modules.guests import repository as repo
from app.modules.guests.models import Guest, GuestRegistration, GuestStay
from app.modules.guests.schemas import (
    GuestOut,
    GuestRegistrationCreate,
    GuestRegistrationOut,
    GuestStayOut,
)
from app.modules.guests.enums import StayStatus
from app.modules.hotels.service import resolve_hotel
from app.modules.police_match.service import enqueue_match
from app.modules.rooms.enums import OccupancyStatus
from app.modules.rooms.repository import get_room


# ---- serialization (decrypts PII for authorized hotel users; masks registry) ----
def _guest_out(guest: Guest) -> GuestOut:
    return GuestOut(
        id=guest.id,
        registry_masked=guest.registry_masked,
        first_name=crypto.decrypt_optional(guest.first_name_encrypted),
        last_name=crypto.decrypt_optional(guest.last_name_encrypted),
        phone=crypto.decrypt_optional(guest.phone_encrypted),
    )


def _registration_out(reg: GuestRegistration) -> GuestRegistrationOut:
    return GuestRegistrationOut(
        id=reg.id,
        hotel_id=reg.hotel_id,
        room_id=reg.room_id,
        guest_id=reg.guest_id,
        registered_by_user_id=reg.registered_by_user_id,
        source=reg.source,
        verification_status=reg.verification_status,
        created_at=reg.created_at,
        guest=_guest_out(reg.guest),
    )


def _stay_out(stay: GuestStay) -> GuestStayOut:
    return GuestStayOut(
        id=stay.id,
        hotel_id=stay.hotel_id,
        room_id=stay.room_id,
        guest_id=stay.guest_id,
        registration_id=stay.registration_id,
        check_in_at=stay.check_in_at,
        check_out_at=stay.check_out_at,
        status=stay.status,
        shift_id=stay.shift_id,
        created_at=stay.created_at,
        guest=_guest_out(stay.guest),
    )


def _require_tenant(user: CurrentUser) -> uuid.UUID:
    if user.tenant_id is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="No tenant context")
    return user.tenant_id


def _current_open_shift_id(db: Session, hotel_id: uuid.UUID, user: CurrentUser):
    # The reception's own open shift at this hotel, if any. Actions performed by a
    # user without an open shift (e.g. a manager) are simply left unlinked.
    from app.modules.shifts import repository as shift_repo

    shift = shift_repo.open_shift_for(db, hotel_id, user.id)
    return shift.id if shift is not None else None


# ---- registration ----
def register_guest(
    db: Session, user: CurrentUser, hotel_id: uuid.UUID, payload: GuestRegistrationCreate
) -> GuestRegistrationOut:
    resolve_hotel(db, user, hotel_id)  # enforce hotel access
    tenant_id = _require_tenant(user)

    room = get_room(db, payload.room_id)
    if room is None or room.hotel_id != hotel_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Room is not in this hotel"
        )

    normalized = crypto.normalize_registry(payload.registry_number)
    if not normalized:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid registry number"
        )
    reg_hash = crypto.registry_hash(normalized)

    guest = repo.get_guest_by_hash(db, tenant_id, reg_hash)
    if guest is None:
        guest = Guest(
            tenant_id=tenant_id,
            registry_number_encrypted=crypto.encrypt(normalized),
            registry_hash=reg_hash,
            registry_masked=crypto.mask_registry(normalized),
            phone_encrypted=crypto.encrypt_optional(payload.phone),
            first_name_encrypted=crypto.encrypt_optional(payload.first_name),
            last_name_encrypted=crypto.encrypt_optional(payload.last_name),
        )
        db.add(guest)
        db.flush()  # assign guest.id
    else:
        # Returning guest: refresh contact details if newly provided.
        if payload.phone is not None:
            guest.phone_encrypted = crypto.encrypt(payload.phone)
        if payload.first_name is not None:
            guest.first_name_encrypted = crypto.encrypt(payload.first_name)
        if payload.last_name is not None:
            guest.last_name_encrypted = crypto.encrypt(payload.last_name)

    registration = GuestRegistration(
        tenant_id=tenant_id,
        hotel_id=hotel_id,
        room_id=payload.room_id,
        guest_id=guest.id,
        registered_by_user_id=user.id,
        source=payload.source,
    )
    db.add(registration)

    # Transactional outbox: police-matching event committed atomically with the
    # registration. The worker (police side) consumes it; no result comes back.
    enqueue_match(
        db,
        registry_hash=reg_hash,
        guest_id=guest.id,
        tenant_id=tenant_id,
        hotel_id=hotel_id,
    )

    db.flush()  # assign registration.id for the audit entry
    # Registration is the police-matching trigger — audit who registered what/when.
    # Context carries only the masked registry, never raw PII or police data.
    audit_service.record(
        db, action="guest.register", actor_user_id=user.id,
        tenant_id=tenant_id, hotel_id=hotel_id,
        entity_type="guest_registration", entity_id=registration.id,
        context={"registry_masked": guest.registry_masked, "room_id": str(payload.room_id)},
    )

    db.commit()
    reg = repo.get_registration(db, registration.id)
    assert reg is not None
    return _registration_out(reg)


# ---- check-in ----
def check_in(
    db: Session, user: CurrentUser, registration_id: uuid.UUID
) -> GuestStayOut:
    reg = repo.get_registration(db, registration_id)
    if reg is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Registration not found")
    resolve_hotel(db, user, reg.hotel_id)  # enforce access (also cross-tenant -> 404)

    if repo.open_stay_for_registration(db, reg.id) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Guest already checked in"
        )

    room = get_room(db, reg.room_id)
    if room is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Room not found")

    stay = GuestStay(
        tenant_id=reg.tenant_id,
        hotel_id=reg.hotel_id,
        room_id=reg.room_id,
        guest_id=reg.guest_id,
        registration_id=reg.id,
        check_in_at=datetime.now(timezone.utc),
        status=StayStatus.CHECKED_IN,
        shift_id=_current_open_shift_id(db, reg.hotel_id, user),
    )
    db.add(stay)
    room.occupancy_status = OccupancyStatus.OCCUPIED  # check-in occupies the room
    db.flush()  # assign stay.id for the audit entry

    # Check-in changes room occupancy — audit it (no PII in context).
    audit_service.record(
        db, action="guest.check_in", actor_user_id=user.id,
        tenant_id=reg.tenant_id, hotel_id=reg.hotel_id,
        entity_type="guest_stay", entity_id=stay.id, shift_id=stay.shift_id,
        context={"room_id": str(reg.room_id), "registration_id": str(reg.id)},
    )
    db.commit()

    loaded = repo.get_stay(db, stay.id)
    assert loaded is not None
    return _stay_out(loaded)


# ---- reads ----
def list_stays(db: Session, user: CurrentUser, hotel_id: uuid.UUID) -> list[GuestStayOut]:
    resolve_hotel(db, user, hotel_id)
    return [_stay_out(s) for s in repo.list_stays(db, hotel_id)]


def get_stay(db: Session, user: CurrentUser, stay_id: uuid.UUID) -> GuestStayOut:
    stay = repo.get_stay(db, stay_id)
    if stay is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Stay not found")
    resolve_hotel(db, user, stay.hotel_id)
    return _stay_out(stay)



# ---- check-out ----
import math  # noqa: E402
from decimal import Decimal  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.modules.audit import service as audit_service  # noqa: E402
from app.modules.billing import service as billing_service  # noqa: E402
from app.modules.billing.models import Invoice  # noqa: E402
from app.modules.housekeeping.enums import (  # noqa: E402
    CleaningTaskSource,
    CleaningTaskStatus,
)
from app.modules.housekeeping.models import CleaningTask  # noqa: E402
from app.modules.rooms.enums import CleaningStatus, MinibarStatus  # noqa: E402


def _nights_between(check_in: datetime, check_out: datetime) -> int:
    # SQLite returns naive datetimes; treat any naive value as UTC.
    if check_in.tzinfo is None:
        check_in = check_in.replace(tzinfo=timezone.utc)
    if check_out.tzinfo is None:
        check_out = check_out.replace(tzinfo=timezone.utc)
    seconds = (check_out - check_in).total_seconds()
    return max(1, math.ceil(seconds / 86400))


def _invoice_out(inv: Invoice):
    from app.modules.guests.schemas import InvoiceOut

    return InvoiceOut(
        id=inv.id,
        guest_stay_id=inv.guest_stay_id,
        nights=inv.nights,
        room_charge=inv.room_charge,
        minibar_charge=inv.minibar_charge,
        other_charge=inv.other_charge,
        discount_amount=inv.discount_amount,
        total_amount=inv.total_amount,
        currency=inv.currency,
        payment_status=inv.payment_status,
    )


def _task_out(task: CleaningTask):
    from app.modules.guests.schemas import CleaningTaskOut

    return CleaningTaskOut(
        id=task.id,
        room_id=task.room_id,
        stay_id=task.stay_id,
        status=task.status,
        source=task.source,
        created_at=task.created_at,
    )


def check_out(db: Session, user: CurrentUser, stay_id: uuid.UUID, payload):
    """Check out a guest: invoice, payment, stay + room updates, housekeeping
    task, shift link, and audit log — all in one transaction."""
    from app.modules.guests.schemas import CheckOutResponse

    stay = repo.get_stay(db, stay_id)
    if stay is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Stay not found")
    resolve_hotel(db, user, stay.hotel_id)  # access + cross-tenant -> 404

    if stay.status != StayStatus.CHECKED_IN:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Stay is not checked in")

    room = get_room(db, stay.room_id)
    if room is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Room not found")

    now = datetime.now(timezone.utc)
    shift_id = _current_open_shift_id(db, stay.hotel_id, user)

    # 1) calculate invoice
    nights = _nights_between(stay.check_in_at, now)
    base_price = Decimal(str(room.room_type.base_price)) if room.room_type else Decimal("0")
    room_charge = base_price * nights
    from app.modules.minibar import repository as minibar_repo
    minibar_charge = minibar_repo.sum_consumptions_for_stay(db, stay.id)
    other_charge = Decimal("0")
    discount = Decimal("0")
    total = room_charge + minibar_charge + other_charge - discount

    invoice = Invoice(
        tenant_id=stay.tenant_id,
        hotel_id=stay.hotel_id,
        guest_stay_id=stay.id,
        guest_id=stay.guest_id,
        nights=nights,
        room_charge=room_charge,
        minibar_charge=minibar_charge,
        other_charge=other_charge,
        discount_amount=discount,
        total_amount=total,
        currency=settings.QPAY_CURRENCY,
    )
    db.add(invoice)

    # 3) mark stay checked out
    stay.status = StayStatus.CHECKED_OUT
    stay.check_out_at = now

    # 4-6) reset room: vacant, dirty, minibar unchecked (not ready until cleaned)
    room.occupancy_status = OccupancyStatus.VACANT
    room.cleaning_status = CleaningStatus.DIRTY
    room.minibar_status = MinibarStatus.UNCHECKED

    # 7) create housekeeping task
    task = CleaningTask(
        tenant_id=stay.tenant_id,
        hotel_id=stay.hotel_id,
        room_id=stay.room_id,
        stay_id=stay.id,
        source=CleaningTaskSource.CHECKOUT,
        status=CleaningTaskStatus.PENDING,
    )
    db.add(task)
    db.flush()  # assign invoice.id / task.id

    # Record the charge lines against the open shift (payments are recorded below).
    if shift_id is not None:
        from app.modules.shifts import service as shift_service
        from app.modules.shifts.enums import ChargeCategory, ShiftTransactionType

        shift_service.record_transaction(
            db, shift_id=shift_id, tenant_id=stay.tenant_id, hotel_id=stay.hotel_id,
            type=ShiftTransactionType.CHARGE, category=ChargeCategory.ROOM,
            amount=room_charge, source_type="invoice", source_id=invoice.id,
        )
        if minibar_charge > 0:
            shift_service.record_transaction(
                db, shift_id=shift_id, tenant_id=stay.tenant_id, hotel_id=stay.hotel_id,
                type=ShiftTransactionType.CHARGE, category=ChargeCategory.MINIBAR,
                amount=minibar_charge, source_type="invoice", source_id=invoice.id,
            )

    # 2) confirm payment status — record the captured tender via the payment path,
    # which sets invoice.payment_status and mirrors the tender onto the shift.
    if payload is not None and payload.payment is not None and payload.payment.amount > 0:
        billing_service.apply_payment(
            db,
            invoice=invoice,
            method=payload.payment.method,
            amount=payload.payment.amount,
            shift_id=shift_id,
            received_by=user.id,
        )

    # 8-9) link to shift + write audit log (no PII / no police data in context)
    audit_service.record(
        db,
        action="guest.check_out",
        actor_user_id=user.id,
        tenant_id=stay.tenant_id,
        hotel_id=stay.hotel_id,
        entity_type="guest_stay",
        entity_id=stay.id,
        shift_id=shift_id,
        context={
            "invoice_id": str(invoice.id),
            "cleaning_task_id": str(task.id),
            "nights": nights,
            "total_amount": float(total),
            "payment_status": invoice.payment_status.value,
        },
    )

    db.commit()

    loaded = repo.get_stay(db, stay.id)
    assert loaded is not None
    db.refresh(invoice)
    return CheckOutResponse(
        stay=_stay_out(loaded), invoice=_invoice_out(invoice), housekeeping_task=_task_out(task)
    )


# ---- ХУР citizen lookup (auto-fill names at registration) ----
def lookup_citizen(db: Session, user: CurrentUser, registry_number: str):
    """Look the citizen up in ХУР by registry number. Every lookup of state
    citizen data is audited (masked registry only)."""
    from app.integrations.hur import get_hur_provider
    from app.modules.guests.schemas import CitizenLookupResponse

    normalized = crypto.normalize_registry(registry_number)
    if not normalized:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid registry number"
        )

    info = get_hur_provider().lookup(normalized)
    audit_service.record(
        db, action="citizen.lookup", actor_user_id=user.id,
        tenant_id=user.tenant_id,
        context={"registry_masked": crypto.mask_registry(normalized),
                 "found": info is not None},
    )
    db.commit()

    if info is None:
        return CitizenLookupResponse(found=False, registry_number=normalized)
    return CitizenLookupResponse(
        found=True, registry_number=normalized,
        last_name=info.last_name, first_name=info.first_name,
    )
