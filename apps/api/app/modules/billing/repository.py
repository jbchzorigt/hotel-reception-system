"""Data access for invoices and payments."""
from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.modules.billing.models import Invoice, Payment


def get_invoice(db: Session, invoice_id: uuid.UUID) -> Invoice | None:
    stmt = (
        select(Invoice)
        .where(Invoice.id == invoice_id)
        .options(selectinload(Invoice.payments))
    )
    return db.execute(stmt).scalar_one_or_none()


def get_payment(db: Session, payment_id: uuid.UUID) -> Payment | None:
    return db.get(Payment, payment_id)


def list_hotel_payments(db: Session, hotel_id: uuid.UUID) -> list[Payment]:
    stmt = (
        select(Payment)
        .where(Payment.hotel_id == hotel_id)
        .order_by(Payment.created_at.desc())
    )
    return list(db.execute(stmt).scalars().all())


def get_invoice_by_stay(db: Session, guest_stay_id: uuid.UUID) -> Invoice | None:
    stmt = (
        select(Invoice)
        .where(Invoice.guest_stay_id == guest_stay_id)
        .options(selectinload(Invoice.payments))
    )
    return db.execute(stmt).scalar_one_or_none()


def list_hotel_invoices(db: Session, hotel_id: uuid.UUID) -> list[Invoice]:
    stmt = (
        select(Invoice)
        .where(Invoice.hotel_id == hotel_id)
        .options(selectinload(Invoice.payments))
        .order_by(Invoice.created_at.desc())
    )
    return list(db.execute(stmt).scalars().all())
