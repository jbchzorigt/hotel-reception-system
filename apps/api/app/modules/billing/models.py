"""Hotel guest-payment domain: Invoice + Payment ledger.

Kept strictly separate from platform subscription payments. An invoice holds the
charge breakdown for a stay; payments are individual tenders (QPay / card / cash)
against it. Invoice.payment_status is derived from the sum of PAID payments.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Numeric, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseModel
from app.models.enums import enum_column
from app.modules.billing.enums import (
    GuestPaymentMethod,
    InvoicePaymentStatus,
    PaymentStatus,
)


class Invoice(BaseModel):
    __tablename__ = "invoices"

    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    hotel_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    guest_stay_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("guest_stays.id"), nullable=False, index=True
    )
    guest_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)

    nights: Mapped[int] = mapped_column(nullable=False, default=1)
    room_charge: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False, default=0)
    minibar_charge: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False, default=0)
    other_charge: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False, default=0)
    discount_amount: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False, default=0)
    total_amount: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False, default=0)
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="MNT")

    payment_status: Mapped[InvoicePaymentStatus] = enum_column(
        InvoicePaymentStatus, default=InvoicePaymentStatus.UNPAID, nullable=False, length=16
    )

    payments: Mapped[list["Payment"]] = relationship(
        back_populates="invoice", cascade="all, delete-orphan", passive_deletes=True
    )


class Payment(BaseModel):
    __tablename__ = "payments"

    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    hotel_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    invoice_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("invoices.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # Cash payments must carry a shift; QPay/card may too when in a shift.
    shift_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True, index=True)
    method: Mapped[GuestPaymentMethod] = enum_column(GuestPaymentMethod, nullable=False, length=8)
    amount: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    status: Mapped[PaymentStatus] = enum_column(
        PaymentStatus, default=PaymentStatus.PENDING, nullable=False, length=12
    )
    provider_reference: Mapped[str | None] = mapped_column(String(128), nullable=True)
    received_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    invoice: Mapped["Invoice"] = relationship(back_populates="payments")
