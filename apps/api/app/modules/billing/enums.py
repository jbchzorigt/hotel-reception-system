from __future__ import annotations

from app.core.enums import BaseEnum


class InvoicePaymentStatus(BaseEnum):
    UNPAID = "unpaid"
    PARTIALLY_PAID = "partially_paid"
    PAID = "paid"
    REFUNDED = "refunded"


class GuestPaymentMethod(BaseEnum):
    QPAY = "qpay"
    CARD = "card"
    CASH = "cash"


class PaymentStatus(BaseEnum):
    PENDING = "pending"
    PAID = "paid"
    FAILED = "failed"
    REFUNDED = "refunded"
