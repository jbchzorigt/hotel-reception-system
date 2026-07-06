"""Reception shift business logic: open, close (with cash reconciliation),
handover, approve, and totals. Also exposes `record_transaction`, used by
check-out to attach payments/charges to the open shift."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.dependencies.auth import CurrentUser
from app.modules.audit import service as audit_service
from app.modules.billing.enums import GuestPaymentMethod
from app.modules.hotels.service import resolve_hotel
from app.modules.shifts import repository as repo
from app.modules.shifts.enums import (
    ChargeCategory,
    ShiftStatus,
    ShiftTransactionType,
)
from app.modules.shifts.models import ReceptionShift, ShiftHandoverNote, ShiftTransaction
from app.modules.shifts.schemas import (
    ShiftApproveRequest,
    ShiftCloseRequest,
    ShiftHandoverRequest,
    ShiftOut,
    ShiftTotals,
)
from app.models.user import User


def _require_tenant(user: CurrentUser) -> uuid.UUID:
    if user.tenant_id is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="No tenant context")
    return user.tenant_id


def _totals(db: Session, shift_id: uuid.UUID) -> ShiftTotals:
    txns = list(
        db.execute(
            select(ShiftTransaction).where(ShiftTransaction.shift_id == shift_id)
        ).scalars()
    )

    def pay(method: GuestPaymentMethod) -> Decimal:
        return sum(
            (Decimal(str(t.amount)) for t in txns
             if t.type == ShiftTransactionType.PAYMENT and t.method == method),
            Decimal("0"),
        )

    def charge(cat: ChargeCategory) -> Decimal:
        return sum(
            (Decimal(str(t.amount)) for t in txns
             if t.type == ShiftTransactionType.CHARGE and t.category == cat),
            Decimal("0"),
        )

    return ShiftTotals(
        cash_total=pay(GuestPaymentMethod.CASH),
        card_total=pay(GuestPaymentMethod.CARD),
        qpay_total=pay(GuestPaymentMethod.QPAY),
        room_charge_total=charge(ChargeCategory.ROOM),
        minibar_total=charge(ChargeCategory.MINIBAR),
    )


def _out(db: Session, shift: ReceptionShift) -> ShiftOut:
    return ShiftOut(
        id=shift.id,
        tenant_id=shift.tenant_id,
        hotel_id=shift.hotel_id,
        opened_by_user_id=shift.opened_by_user_id,
        closed_by_user_id=shift.closed_by_user_id,
        handover_to_user_id=shift.handover_to_user_id,
        status=shift.status,
        opened_at=shift.opened_at,
        closed_at=shift.closed_at,
        expected_cash_total=shift.expected_cash_total,
        actual_cash_total=shift.actual_cash_total,
        cash_difference=shift.cash_difference,
        notes=shift.notes,
        totals=_totals(db, shift.id),
    )


def _resolve(db: Session, user: CurrentUser, shift_id: uuid.UUID) -> ReceptionShift:
    shift = repo.get_shift(db, shift_id)
    if shift is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shift not found")
    resolve_hotel(db, user, shift.hotel_id)  # access + cross-tenant -> 404
    return shift


# ---- open ----
def open_shift(db: Session, user: CurrentUser, hotel_id: uuid.UUID) -> ShiftOut:
    resolve_hotel(db, user, hotel_id)
    tenant_id = _require_tenant(user)
    if repo.open_shift_for(db, hotel_id, user.id) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You already have an open shift at this hotel",
        )
    shift = ReceptionShift(
        tenant_id=tenant_id,
        hotel_id=hotel_id,
        opened_by_user_id=user.id,
        status=ShiftStatus.OPEN,
        opened_at=datetime.now(timezone.utc),
    )
    db.add(shift)
    db.commit()
    db.refresh(shift)
    return _out(db, shift)


# ---- close ----
def close_shift(
    db: Session, user: CurrentUser, shift_id: uuid.UUID, payload: ShiftCloseRequest
) -> ShiftOut:
    shift = _resolve(db, user, shift_id)
    if shift.opened_by_user_id != user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not your shift")
    if shift.status not in (ShiftStatus.OPEN, ShiftStatus.PENDING_HANDOVER):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Shift is not open")

    totals = _totals(db, shift.id)
    expected = totals.cash_total
    actual = Decimal(str(payload.actual_cash_total))
    difference = actual - expected

    if difference != 0 and not (payload.notes and payload.notes.strip()):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cash difference requires a note",
        )

    shift.expected_cash_total = expected
    shift.actual_cash_total = actual
    shift.cash_difference = difference
    shift.notes = payload.notes
    shift.status = ShiftStatus.CLOSED
    shift.closed_by_user_id = user.id
    shift.closed_at = datetime.now(timezone.utc)

    # Cash reconciliation is money handling — always audited.
    audit_service.record(
        db, action="shift.close", actor_user_id=user.id,
        tenant_id=shift.tenant_id, hotel_id=shift.hotel_id,
        entity_type="reception_shift", entity_id=shift.id, shift_id=shift.id,
        context={"expected_cash": float(expected), "actual_cash": float(actual),
                 "difference": float(difference)},
    )
    db.commit()
    db.refresh(shift)
    return _out(db, shift)


# ---- handover ----
def handover_shift(
    db: Session, user: CurrentUser, shift_id: uuid.UUID, payload: ShiftHandoverRequest
) -> ShiftOut:
    shift = _resolve(db, user, shift_id)
    if shift.opened_by_user_id != user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not your shift")

    target = db.get(User, payload.handover_to_user_id)
    if target is None or target.tenant_id != shift.tenant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Handover target must be in your tenant",
        )

    shift.handover_to_user_id = target.id
    shift.status = ShiftStatus.PENDING_HANDOVER
    db.add(
        ShiftHandoverNote(
            shift_id=shift.id,
            from_user_id=user.id,
            to_user_id=target.id,
            note=payload.note or "Shift handover",
        )
    )
    audit_service.record(
        db, action="shift.handover", actor_user_id=user.id,
        tenant_id=shift.tenant_id, hotel_id=shift.hotel_id,
        entity_type="reception_shift", entity_id=shift.id, shift_id=shift.id,
        context={"to_user_id": str(target.id)},
    )
    db.commit()
    db.refresh(shift)
    return _out(db, shift)


# ---- approve ----
def approve_shift(
    db: Session, user: CurrentUser, shift_id: uuid.UUID, payload: ShiftApproveRequest
) -> ShiftOut:
    shift = _resolve(db, user, shift_id)
    if shift.status not in (ShiftStatus.CLOSED, ShiftStatus.PENDING_HANDOVER):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Only a closed shift can be reviewed"
        )
    shift.status = ShiftStatus.DISPUTED if payload.dispute else ShiftStatus.APPROVED
    if payload.note:
        shift.notes = ((shift.notes + "\n") if shift.notes else "") + payload.note
    audit_service.record(
        db, action="shift.approve", actor_user_id=user.id,
        tenant_id=shift.tenant_id, hotel_id=shift.hotel_id,
        entity_type="reception_shift", entity_id=shift.id, shift_id=shift.id,
        context={"result": shift.status.value, "disputed": bool(payload.dispute)},
    )
    db.commit()
    db.refresh(shift)
    return _out(db, shift)


# ---- list ----
def list_shifts(db: Session, user: CurrentUser, hotel_id: uuid.UUID) -> list[ShiftOut]:
    resolve_hotel(db, user, hotel_id)
    return [_out(db, s) for s in repo.list_shifts(db, hotel_id)]


def _current_open_shift_id(
    db: Session, user: CurrentUser, hotel_id: uuid.UUID
) -> uuid.UUID | None:
    """The caller's own open shift at a hotel, if any (else None). Used to attach
    money movements to a shift when the client didn't pass an explicit shift_id."""
    shift = repo.open_shift_for(db, hotel_id, user.id)
    return shift.id if shift is not None else None


# ---- used by check-out to attach money movements to the open shift ----
def record_transaction(
    db: Session,
    *,
    shift_id: uuid.UUID,
    tenant_id: uuid.UUID,
    hotel_id: uuid.UUID,
    type: ShiftTransactionType,
    amount,
    method: GuestPaymentMethod | None = None,
    category: ChargeCategory | None = None,
    source_type: str | None = None,
    source_id: uuid.UUID | None = None,
) -> ShiftTransaction:
    txn = ShiftTransaction(
        shift_id=shift_id,
        tenant_id=tenant_id,
        hotel_id=hotel_id,
        type=type,
        amount=amount,
        method=method,
        category=category,
        source_type=source_type,
        source_id=source_id,
    )
    db.add(txn)
    return txn
