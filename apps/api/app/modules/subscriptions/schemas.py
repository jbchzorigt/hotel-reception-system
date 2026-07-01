"""Subscription schemas. Provider secrets are never included."""
from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.modules.subscriptions.enums import (
    InvoiceStatus,
    PaymentStatus,
    QPayInvoiceStatus,
    SubscriptionStatus,
)

PlanMonths = Literal[3, 6, 9, 12]


class CreateSubscriptionRequest(BaseModel):
    plan_months: PlanMonths


class PlanOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    duration_months: int
    price_amount: Decimal
    currency: str


class QPayInvoiceOut(BaseModel):
    """Safe view of the provider invoice — no secrets."""

    model_config = ConfigDict(from_attributes=True)

    provider: str
    provider_invoice_id: str
    qr_text: str | None
    deeplink: str | None
    status: QPayInvoiceStatus


class InvoiceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    subscription_id: uuid.UUID
    amount: Decimal
    currency: str
    status: InvoiceStatus
    paid_at: datetime | None
    qpay_invoice: QPayInvoiceOut | None = None


class PaymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    provider: str
    provider_payment_id: str | None
    amount: Decimal
    currency: str
    status: PaymentStatus
    paid_at: datetime | None


class SubscriptionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tenant_id: uuid.UUID
    status: SubscriptionStatus
    starts_at: datetime | None
    ends_at: datetime | None
    plan: PlanOut


class CreateSubscriptionResponse(BaseModel):
    subscription: SubscriptionOut
    invoice: InvoiceOut


class SubscriptionStatusResponse(BaseModel):
    tenant_id: uuid.UUID
    has_subscription: bool
    status: SubscriptionStatus | None
    is_active: bool
    starts_at: datetime | None
    ends_at: datetime | None
    plan: PlanOut | None
