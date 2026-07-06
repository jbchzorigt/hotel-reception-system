"""Mock QPay provider.

Generates placeholder invoice identifiers and treats `check_payment` as paid so
the mock-pay callback flow can be exercised end to end. Uses no real
credentials and performs no network calls.
"""
from __future__ import annotations

import uuid

from app.integrations.qpay.base import (
    QPayInvoiceResult,
    QPayPaymentResult,
)


class MockQPayProvider:
    name = "qpay_mock"

    def create_invoice(
        self, *, invoice_ref: str, amount: float, description: str
    ) -> QPayInvoiceResult:
        pid = f"MOCK-INV-{uuid.uuid4().hex[:12]}"
        return QPayInvoiceResult(
            provider_invoice_id=pid,
            qr_text=f"MOCKQR:{pid}:{amount:.0f}",
            qr_image=None,
            deeplink=f"mockqpay://pay/{pid}",
        )

    def check_payment(self, provider_invoice_id: str) -> QPayPaymentResult:
        return QPayPaymentResult(
            provider_invoice_id=provider_invoice_id,
            paid=True,
            provider_payment_id=f"MOCK-PAY-{uuid.uuid4().hex[:10]}",
        )
