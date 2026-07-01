"""Subscription-domain enums."""
from __future__ import annotations

from app.core.enums import BaseEnum


class SubscriptionStatus(BaseEnum):
    PENDING_PAYMENT = "pending_payment"
    ACTIVE = "active"
    PAST_DUE = "past_due"
    SUSPENDED = "suspended"
    EXPIRED = "expired"
    CANCELLED = "cancelled"


class InvoiceStatus(BaseEnum):
    PENDING = "pending"
    PAID = "paid"
    EXPIRED = "expired"
    VOID = "void"


class PaymentStatus(BaseEnum):
    PENDING = "pending"
    PAID = "paid"
    FAILED = "failed"
    EXPIRED = "expired"
    REFUNDED = "refunded"


class QPayInvoiceStatus(BaseEnum):
    CREATED = "created"
    PAID = "paid"
    EXPIRED = "expired"
    CANCELLED = "cancelled"
