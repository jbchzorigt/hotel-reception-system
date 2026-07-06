"""Invoice + payment schemas (hotel guest-payment domain)."""
from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from app.core.limits import MAX_MONEY_AMOUNT
from app.modules.billing.enums import (
    GuestPaymentMethod,
    InvoicePaymentStatus,
    PaymentStatus,
)


class PaymentCreate(BaseModel):
    method: GuestPaymentMethod
    amount: Decimal = Field(gt=0, le=MAX_MONEY_AMOUNT)
    shift_id: uuid.UUID | None = None
    provider_reference: str | None = Field(default=None, max_length=128)


class PaymentCorrect(BaseModel):
    amount: Decimal | None = Field(default=None, ge=0, le=MAX_MONEY_AMOUNT)
    status: PaymentStatus | None = None
    note: str = Field(min_length=1, max_length=2000)


class PaymentOut(BaseModel):
    id: uuid.UUID
    invoice_id: uuid.UUID
    shift_id: uuid.UUID | None
    method: GuestPaymentMethod
    amount: Decimal
    status: PaymentStatus
    provider_reference: str | None
    received_by_user_id: uuid.UUID | None
    paid_at: datetime | None
    created_at: datetime


class InvoiceDetail(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    hotel_id: uuid.UUID
    guest_stay_id: uuid.UUID
    guest_id: uuid.UUID
    nights: int
    room_charge: Decimal
    minibar_charge: Decimal
    other_charge: Decimal
    discount_amount: Decimal
    total_amount: Decimal
    currency: str
    payment_status: InvoicePaymentStatus
    payments: list[PaymentOut]


class PaymentListResponse(BaseModel):
    items: list[PaymentOut]
    total: int


class InvoiceListResponse(BaseModel):
    items: list[InvoiceDetail]
    total: int
