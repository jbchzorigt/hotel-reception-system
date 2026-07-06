"""Reception shift, its transactions, and handover notes.

A shift groups the reception actions (check-ins, check-outs, payments) that
happen between opening and closing. Payments and charges are recorded as
`ShiftTransaction` rows so closing can total cash/card/QPay tenders and
room/minibar charges. Cash reconciliation lives on the shift itself.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Numeric, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseModel
from app.models.enums import enum_column
from app.modules.billing.enums import GuestPaymentMethod
from app.modules.shifts.enums import ChargeCategory, ShiftStatus, ShiftTransactionType


class ReceptionShift(BaseModel):
    __tablename__ = "reception_shifts"

    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    hotel_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("hotels.id", ondelete="CASCADE"), nullable=False, index=True
    )
    opened_by_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    closed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    handover_to_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[ShiftStatus] = enum_column(
        ShiftStatus, default=ShiftStatus.OPEN, nullable=False, length=20, index=True
    )
    opened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    expected_cash_total: Mapped[float] = mapped_column(
        Numeric(12, 2), nullable=False, default=0, server_default="0"
    )
    actual_cash_total: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    cash_difference: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    notes: Mapped[str | None] = mapped_column(String(2000), nullable=True)

    transactions: Mapped[list["ShiftTransaction"]] = relationship(
        back_populates="shift", cascade="all, delete-orphan", passive_deletes=True
    )
    handover_notes: Mapped[list["ShiftHandoverNote"]] = relationship(
        back_populates="shift", cascade="all, delete-orphan", passive_deletes=True
    )


class ShiftTransaction(BaseModel):
    __tablename__ = "shift_transactions"

    shift_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("reception_shifts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    hotel_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    type: Mapped[ShiftTransactionType] = enum_column(
        ShiftTransactionType, nullable=False, length=12
    )
    method: Mapped[GuestPaymentMethod | None] = enum_column(
        GuestPaymentMethod, nullable=True, length=8
    )
    category: Mapped[ChargeCategory | None] = enum_column(
        ChargeCategory, nullable=True, length=12
    )
    amount: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    # Optional provenance (e.g. the invoice / stay this came from).
    source_type: Mapped[str | None] = mapped_column(String(40), nullable=True)
    source_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)

    shift: Mapped["ReceptionShift"] = relationship(back_populates="transactions")


class ShiftHandoverNote(BaseModel):
    __tablename__ = "shift_handover_notes"

    shift_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("reception_shifts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    from_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    to_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    note: Mapped[str] = mapped_column(String(2000), nullable=False)

    shift: Mapped["ReceptionShift"] = relationship(back_populates="handover_notes")
