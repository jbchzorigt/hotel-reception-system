"""Invoice + payment business logic.

- `apply_payment` is the shared mechanism (used by the payments endpoint and by
  check-out): it records a Payment, recomputes the invoice status from PAID
  payments, and mirrors the tender onto the open reception shift.
- QPay goes through the provider abstraction (mock provider for now).
- Cash requires a shift; card is recorded manually for MVP.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.dependencies.auth import CurrentUser
from app.integrations.qpay import get_qpay_provider
from app.modules.audit import service as audit_service
from app.modules.billing import repository as repo
from app.modules.billing.enums import (
    GuestPaymentMethod,
    InvoicePaymentStatus,
    PaymentStatus,
)
from app.modules.billing.models import Invoice, Payment
from app.modules.billing.schemas import (
    InvoiceDetail,
    PaymentCorrect,
    PaymentCreate,
    PaymentOut,
)
from app.modules.hotels.service import resolve_hotel


# ---- serialization ----
def _payment_out(p: Payment) -> PaymentOut:
    return PaymentOut(
        id=p.id, invoice_id=p.invoice_id, shift_id=p.shift_id, method=p.method,
        amount=p.amount, status=p.status, provider_reference=p.provider_reference,
        received_by_user_id=p.received_by_user_id, paid_at=p.paid_at, created_at=p.created_at,
    )


def _invoice_detail(inv: Invoice) -> InvoiceDetail:
    return InvoiceDetail(
        id=inv.id, tenant_id=inv.tenant_id, hotel_id=inv.hotel_id,
        guest_stay_id=inv.guest_stay_id, guest_id=inv.guest_id, nights=inv.nights,
        room_charge=inv.room_charge, minibar_charge=inv.minibar_charge,
        other_charge=inv.other_charge, discount_amount=inv.discount_amount,
        total_amount=inv.total_amount, currency=inv.currency,
        payment_status=inv.payment_status,
        payments=[_payment_out(p) for p in inv.payments],
    )


def _recompute_invoice_status(db: Session, invoice: Invoice) -> None:
    paid = sum(
        (Decimal(str(p.amount)) for p in invoice.payments if p.status == PaymentStatus.PAID),
        Decimal("0"),
    )
    total = Decimal(str(invoice.total_amount))
    if paid <= 0:
        invoice.payment_status = InvoicePaymentStatus.UNPAID
    elif paid >= total:
        invoice.payment_status = InvoicePaymentStatus.PAID
    else:
        invoice.payment_status = InvoicePaymentStatus.PARTIALLY_PAID


def apply_payment(
    db: Session,
    *,
    invoice: Invoice,
    method: GuestPaymentMethod,
    amount,
    shift_id: uuid.UUID | None,
    received_by: uuid.UUID | None,
    status: PaymentStatus = PaymentStatus.PAID,
    provider_reference: str | None = None,
) -> Payment:
    """Record a tender and update invoice + shift. No commit (caller commits)."""
    payment = Payment(
        tenant_id=invoice.tenant_id,
        hotel_id=invoice.hotel_id,
        invoice_id=invoice.id,
        shift_id=shift_id,
        method=method,
        amount=amount,
        status=status,
        provider_reference=provider_reference,
        received_by_user_id=received_by,
        paid_at=datetime.now(timezone.utc) if status == PaymentStatus.PAID else None,
    )
    db.add(payment)
    if payment not in invoice.payments:
        invoice.payments.append(payment)
    _recompute_invoice_status(db, invoice)

    # Mirror the tender onto the open shift so shift close can total it.
    if shift_id is not None and status == PaymentStatus.PAID:
        from app.modules.shifts import service as shift_service
        from app.modules.shifts.enums import ShiftTransactionType

        shift_service.record_transaction(
            db, shift_id=shift_id, tenant_id=invoice.tenant_id, hotel_id=invoice.hotel_id,
            type=ShiftTransactionType.PAYMENT, method=method, amount=amount,
            source_type="payment", source_id=payment.id,
        )
    return payment


# ---- endpoint operations ----
def create_payment(
    db: Session, user: CurrentUser, invoice_id: uuid.UUID, payload: PaymentCreate
) -> PaymentOut:
    invoice = repo.get_invoice(db, invoice_id)
    if invoice is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found")
    resolve_hotel(db, user, invoice.hotel_id)  # access + cross-tenant -> 404

    method = payload.method
    if method == GuestPaymentMethod.CASH and payload.shift_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Cash payment requires a shift"
        )

    # Payments taken during a shift must link to it so close-out reconciliation
    # totals them. Cash already carries an explicit shift_id (checked above); for
    # card/QPay, fall back to the reception's current open shift when the client
    # omitted it. If there's no open shift, the payment stays unlinked (allowed).
    from app.modules.shifts import service as shifts_service

    if payload.shift_id is None:
        shift_id = shifts_service._current_open_shift_id(db, user, invoice.hotel_id)
    else:
        shift_id = payload.shift_id

    pay_status = PaymentStatus.PAID
    provider_reference = payload.provider_reference

    if method == GuestPaymentMethod.QPAY:
        # Interface with the QPay provider (mock for now).
        provider = get_qpay_provider()
        created = provider.create_invoice(
            invoice_ref=str(invoice.id), amount=float(payload.amount), description="Guest stay"
        )
        result = provider.check_payment(created.provider_invoice_id)
        pay_status = PaymentStatus.PAID if result.paid else PaymentStatus.PENDING
        provider_reference = created.provider_invoice_id

    db.flush()  # ensure invoice payments are loaded/attached
    payment = apply_payment(
        db, invoice=invoice, method=method, amount=payload.amount,
        shift_id=shift_id, received_by=user.id,
        status=pay_status, provider_reference=provider_reference,
    )
    db.commit()
    db.refresh(payment)
    return _payment_out(payment)


def correct_payment(
    db: Session, user: CurrentUser, payment_id: uuid.UUID, payload: PaymentCorrect
) -> PaymentOut:
    payment = repo.get_payment(db, payment_id)
    if payment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Payment not found")
    resolve_hotel(db, user, payment.hotel_id)

    before = {"amount": float(payment.amount), "status": payment.status.value}
    if payload.amount is not None:
        payment.amount = payload.amount
    if payload.status is not None:
        payment.status = payload.status
        payment.paid_at = (
            datetime.now(timezone.utc) if payload.status == PaymentStatus.PAID else None
        )

    invoice = repo.get_invoice(db, payment.invoice_id)
    if invoice is not None:
        _recompute_invoice_status(db, invoice)

    # Manager corrections are always audited.
    audit_service.record(
        db, action="payment.correct", actor_user_id=user.id,
        tenant_id=payment.tenant_id, hotel_id=payment.hotel_id,
        entity_type="payment", entity_id=payment.id, shift_id=payment.shift_id,
        context={"before": before,
                 "after": {"amount": float(payment.amount), "status": payment.status.value},
                 "note": payload.note},
    )
    db.commit()
    db.refresh(payment)
    return _payment_out(payment)


def get_invoice(db: Session, user: CurrentUser, invoice_id: uuid.UUID) -> InvoiceDetail:
    invoice = repo.get_invoice(db, invoice_id)
    if invoice is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found")
    resolve_hotel(db, user, invoice.hotel_id)
    return _invoice_detail(invoice)


def list_hotel_payments(db: Session, user: CurrentUser, hotel_id: uuid.UUID) -> list[PaymentOut]:
    resolve_hotel(db, user, hotel_id)
    return [_payment_out(p) for p in repo.list_hotel_payments(db, hotel_id)]


def set_invoice_minibar(db: Session, guest_stay_id, minibar_amount) -> None:
    """Set an existing invoice's minibar charge, then recompute its total and
    payment status. No-op if the stay has no invoice yet (pre-checkout); in that
    case check-out will total the consumptions."""
    from decimal import Decimal as _D

    invoice = repo.get_invoice_by_stay(db, guest_stay_id)
    if invoice is None:
        return
    invoice.minibar_charge = minibar_amount
    invoice.total_amount = (
        _D(str(invoice.room_charge))
        + _D(str(minibar_amount))
        + _D(str(invoice.other_charge))
        - _D(str(invoice.discount_amount))
    )
    _recompute_invoice_status(db, invoice)


def list_hotel_invoices(db: Session, user: CurrentUser, hotel_id: uuid.UUID) -> list[InvoiceDetail]:
    resolve_hotel(db, user, hotel_id)
    return [_invoice_detail(inv) for inv in repo.list_hotel_invoices(db, hotel_id)]
